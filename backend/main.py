import os
import uuid
import shutil
import logging
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic_settings import BaseSettings

# Replace: import google.generativeai as genai
from google import genai
import forensics

# Configure safe environment variable parsing
class Settings(BaseSettings):
    gemini_api_key: str

    class Config:
        env_file = ".env"

try:
    settings = Settings()
    genai.configure(api_key=settings.gemini_api_key)
except Exception:
    print("WARNING: GEMINI_API_KEY not found or misconfigured in .env file.")

app = FastAPI(title="Document Forgery Detection API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Establish local storage paths for handling uploads and heatmaps
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Mount the uploads directory so images/heatmaps are securely served over HTTP
app.mount("/static", StaticFiles(directory=UPLOAD_DIR), name="static")

jobs_db = {}
MAX_FILE_SIZE = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"} # Focus on core image types for matrix analysis

def run_forensic_pipeline(job_id: str, file_path: str, original_filename: str):
    """Executes all 4 deterministic CV/ML modules and passes findings to Gemini for translation."""
    try:
        jobs_db[job_id]["status"] = "PROCESSING"
        
        # 1. Run Core Forensic Sub-Modules
        meta_res = forensics.analyze_metadata(file_path)
        visual_res, heatmap_path = forensics.analyze_visual_forensics(file_path)
        deep_res = forensics.analyze_deepfake(file_path)
        layout_res = forensics.analyze_text_layout(file_path)
        
        # 2. Derive relative paths for frontend image serving
        heatmap_url = f"/static/{os.path.basename(heatmap_path)}" if heatmap_path else ""
        original_url = f"/static/{os.path.basename(file_path)}"

        # 3. Calculate Weighted Global Fraud Confidence Score
        # Deepfake (Weight 0.4), Visual ELA (0.3), Metadata (0.2), Layout (0.1)
        global_score = int(
            (deep_res["score"] * 0.4) + 
            (visual_res["score"] * 0.3) + 
            (meta_res["score"] * 0.2) + 
            (layout_res["score"] * 0.1)
        )
        
        # Determine global categorical verdict
        if global_score < 25:
            verdict = "Genuine"
        elif global_score < 60:
            verdict = "Suspicious"
        else:
            verdict = "Likely Forged"

        # 4. Generate Human-Readable Forensics Report via Gemini
        
        # Replace the entire try/except block for Gemini inside run_forensic_pipeline with this:
        explanation = "Gemini compilation failed or was bypassed."
        try:
            # Initialize the modern 2026 client directly with the key
            client = genai.Client(api_key=settings.gemini_api_key)

            prompt = f"""
            You are an expert digital document forensic analyst reviewing automated system logs.
            Analyze these raw metric sub-scores to generate an official verification executive summary.

            Document Name: {original_filename}
            Global Fraud Score: {global_score}/100
            Final System Verdict: {verdict}

            Sub-Module Metrics:
            - Metadata Software Check: Score {meta_res['score']} | Findings: {meta_res['reason']}
            - Error Level Analysis (ELA): Score {visual_res['score']} | Findings: {visual_res['reason']}
            - Vision Transformer Deepfake Core: Score {deep_res['score']} | Findings: {deep_res['reason']}
            - Text Layout Contours Alignment: Score {layout_res['score']} | Findings: {layout_res['reason']}

            Instructions: Create a crisp, clear, authoritative 2-3 paragraph breakdown explaining *why* the document received this verdict and what specific signals (e.g., pixel noise, metadata fields, or alignment) tipped the scales. Focus on helping non-technical verifiers understand the risks.
            """

            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
            )
            explanation = response.text.strip()
        except Exception as gem_err:
            explanation = f"AI Explanation engine unavailable. Technical trace: {str(gem_err)}"
        
        
        # 5. Commit structured payload to state engine
        jobs_db[job_id] = {
            "status": "SUCCESS",
            "file_name": original_filename,
            "global_score": global_score,
            "verdict": verdict,
            "original_file_url": original_url,
            "heatmap_file_url": heatmap_url,
            "details": {
                "metadata": meta_res,
                "visual_forensics": visual_res,
                "deepfake_detection": deep_res,
                "text_layout": layout_res
            },
            "explanation": explanation
        }
    except Exception as e:
        jobs_db[job_id] = {
            "status": "FAILED",
            "error": f"Pipeline dropped during execution loop: {str(e)}"
        }

@app.post("/api/documents/analyze")
async def analyze_document(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    extension = file.filename.split(".")[-1].lower() if "." in file.filename else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"File format extension .{extension} is not supported.")

    # Generate isolated unique storage filenames to prevent overwrites
    job_id = str(uuid.uuid4())
    secure_filename = f"{job_id}.{extension}"
    file_path = os.path.join(UPLOAD_DIR, secure_filename)

    # Stream multipart file blocks onto local disk storage cleanly
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Secure file write sequence failed: {str(e)}")

    # Double check file size boundary limits post-write
    if os.path.getsize(file_path) > MAX_FILE_SIZE:
        os.remove(file_path)
        raise HTTPException(status_code=400, detail="File dimensions exceed secure 5MB boundary limit.")

    jobs_db[job_id] = {"status": "PENDING", "file_name": file.filename}
    
    # Spin up background task execution context
    background_tasks.add_task(run_forensic_pipeline, job_id, file_path, file.filename)

    return {"job_id": job_id, "status": "PENDING"}

@app.get("/api/documents/{job_id}/result")
async def get_result(job_id: str):
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail="Requested forensic analysis token not found.")
    return jobs_db[job_id]

@app.get("/health")
def health_check():
    return {"status": "healthy"}