import uuid
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Document Forgery Detection API")

# Enable CORS for Next.js frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory database mock to store background job states
jobs_db = {}

# Allowed constraints
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB limit
ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}

def fake_processing_pipeline(job_id: str, file_name: str):
    """Simulates our multi-module background analytics execution loop."""
    jobs_db[job_id]["status"] = "PROCESSING"
    # Placeholder for Day 1 analytical functions...
    import time
    time.sleep(5)  # Simulate weight loading and processing time
    
    jobs_db[job_id] = {
        "status": "SUCCESS",
        "file_name": file_name,
        "global_score": 12,
        "verdict": "Genuine",
        "details": {
            "metadata": "No anomalies found. Document software signatures consistent.",
            "visual_forensics": "Error Level Analysis shows uniform compression grids.",
            "deepfake_detection": "Deep learning model flags normal real-pixel topology.",
            "text_layout": "Font baselines are completely uniform across all text blocks."
        },
        "explanation": "The submitted file shows clear structural integrity with zero trace markers of image manipulation."
    }

@app.post("/api/documents/analyze")
async def analyze_document(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    # 1. Perform early security sanitization and validation checks
    extension = file.filename.split(".")[-1].lower() if "." in file.filename else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"File extension .{extension} is unauthorized.")

    # Validate file size implicitly by reading contents
    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File dimensions exceed the secure 5MB boundary limit.")
    await file.seek(0) # Reset pointer position after measurement

    # 2. Assign unique tracking ID and create state entry
    job_id = str(uuid.uuid4())
    jobs_db[job_id] = {"status": "PENDING", "file_name": file.filename}

    # 3. Hand processing routine off to background execution context
    background_tasks.add_task(fake_processing_pipeline, job_id, file.filename)

    return {"job_id": job_id, "status": "PENDING"}

@app.get("/api/documents/{job_id}/result")
async def get_result(job_id: str):
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail="Requested forensic analysis job token not found.")
    return jobs_db[job_id]

@app.get("/health")
def health_check():
    return {"status": "healthy"}