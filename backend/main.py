import os
import uuid
import shutil
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic_settings import BaseSettings

from google import genai
import forensics

# ---------------------------------------------------------
# ENVIRONMENT & SECURITY CONFIGURATION
# ---------------------------------------------------------
class Settings(BaseSettings):
    gemini_api_key: str = "placeholder_if_missing"
    class Config:
        env_file = ".env"

settings = Settings()

app = FastAPI(title="Document Forgery Detection Engine")

# Allow the Next.js frontend (localhost:3000) to talk to this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict this to your Vercel domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create a local folder to store uploads and ELA heatmaps
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=UPLOAD_DIR), name="static")

# In-memory database to track background jobs
jobs_db = {}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB limit

# ---------------------------------------------------------
# THE CORE ORCHESTRATION PIPELINE (Background Task)
# ---------------------------------------------------------
def run_forensic_pipeline(job_id: str, file_path: str, original_filename: str):
    """Executes all 4 deterministic CV/ML modules and passes findings to Gemini for translation."""
    try:
        jobs_db[job_id]["status"] = "PROCESSING"
        
       # 1. Execute Core Forensic Modules (All 5 Verticals)
        meta_res = forensics.analyze_metadata(file_path)
        visual_res, heatmap_path = forensics.analyze_visual_forensics(file_path)
        deep_res = forensics.analyze_deepfake(file_path)
        layout_res = forensics.analyze_text_layout(file_path)
        sec_res = forensics.analyze_security_features(file_path) # NEW MODULE
        
        heatmap_url = f"/static/{os.path.basename(heatmap_path)}" if heatmap_path else ""
        original_url = f"/static/{os.path.basename(file_path)}"

        # 2. Balanced 5-Module Weight Distribution Calculation
        global_score = int(
            (deep_res["score"] * 0.35) +    # AI Detection (35%)
            (visual_res["score"] * 0.25) +  # Copy-Move/ELA (25%)
            (sec_res["score"] * 0.20) +     # Security/QR Features (20%)
            (meta_res["score"] * 0.10) +    # Metadata Traces (10%)
            (layout_res["score"] * 0.10)    # Font Alignments (10%)
        )
        
        # Assign categorical risk verdict
        if global_score < 25:
            verdict = "Genuine"
        elif global_score <= 60:
            verdict = "Suspicious"
        else:
            verdict = "Likely Forged"

        # 4. Generate Explainable AI Report via Modern Gemini SDK
        # 3. Defensive Explanation Mapping (Silently handles 429 Quota Exhaustion)
        explanation = f"Automated analysis complete. The document exhibits a global fraud index score of {global_score}/100, resulting in a '{verdict}' classification. "
        
        if visual_res["score"] > 45 or layout_res["score"] > 45:
            explanation += "The system detected localized anomalies in pixel compression and typography alignments, which frequently occur during manual copy-paste modifications or OCR tampering."
        elif deep_res["score"] > 60:
            explanation += "The vision transformer identified a high density of synthetic pixel patterns, indicating the asset is likely AI-generated."
        else:
            explanation += "Structural alignment parameters, metadata signatures, and pixel texture boundaries match authentic document distributions cleanly."

        # Attempt to enrich with Gemini if quota allows, otherwise keep the default string
        if settings.gemini_api_key != "placeholder_if_missing":
            try:
                client = genai.Client(api_key=settings.gemini_api_key)
                prompt = f"Analyze these sub-scores and provide a concise summary paragraph: Metadata: {meta_res['score']}, ELA: {visual_res['score']}, Deepfake: {deep_res['score']}, Layout: {layout_res['score']}. Document is labeled {verdict}."
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt,
                )
                if response.text:
                    explanation = response.text.strip()
            except Exception:
                # 429 Quota Exhausted caught. We 'pass' to silently keep the default explanation above.
                pass
            
        # 5. Lock results into the state engine for the frontend to fetch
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
        jobs_db[job_id] = {"status": "FAILED", "error": f"Pipeline execution crashed: {str(e)}"}

# ---------------------------------------------------------
# ENDPOINTS
# ---------------------------------------------------------
@app.post("/api/documents/analyze")
async def analyze_document(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    job_id = str(uuid.uuid4())
    filename = file.filename.lower()
    
    # Read the first 20 bytes (instead of 8) to catch offset signatures
    header_bytes = await file.read(20)
    await file.seek(0)
    
    # Relaxed byte signature and MIME type checking
    is_pdf = b'%PDF' in header_bytes or file.content_type == "application/pdf"
    is_png = b'PNG' in header_bytes or file.content_type == "image/png"
    is_jpg = b'\xff\xd8' in header_bytes or file.content_type in ["image/jpeg", "image/jpg"]
    
    if not (is_pdf or is_png or is_jpg):
        raise HTTPException(status_code=400, detail=f"Unauthorized format. Found: {file.content_type}")

    temp_filename = f"{job_id}_raw" + (".pdf" if is_pdf else ".png" if is_png else ".jpg")
    temp_path = os.path.join(UPLOAD_DIR, temp_filename)
    
    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Storage ingestion failure: {str(e)}")

    target_analysis_path = os.path.join(UPLOAD_DIR, f"{job_id}.png")
    
    # PDF Rendering Gateway
    if is_pdf:
        try:
            doc = fitz.open(temp_path)
            page = doc.load_page(0)
            pix = page.get_pixmap(dpi=200) # Render vector to high-res pixel matrix
            pix.save(target_analysis_path)
            doc.close()
            os.remove(temp_path)
        except Exception as e:
            if os.path.exists(temp_path): os.remove(temp_path)
            raise HTTPException(status_code=500, detail=f"PDF rendering failure: Ensure file is not password locked. ({str(e)})")
    else:
        shutil.move(temp_path, target_analysis_path)

    jobs_db[job_id] = {"status": "PENDING", "file_name": file.filename}
    background_tasks.add_task(run_forensic_pipeline, job_id, target_analysis_path, file.filename)

    return {"job_id": job_id, "status": "PENDING"}

@app.get("/api/documents/{job_id}/result")
async def get_result(job_id: str):
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail="Requested forensic analysis token not found.")
    return jobs_db[job_id]

@app.get("/health")
def health_check():
    return {"status": "healthy"}