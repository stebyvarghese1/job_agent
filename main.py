import os
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel
from typing import Optional
from contextlib import asynccontextmanager

from app.config import PORT, HOST, SUPABASE_URL
from app.database import db
from app.storage import storage
from app.worker import worker
from app.services.candidate_service import candidate_service

# Lifespan manager to handle worker start/stop
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Setup default user if not exists
    try:
        db.create_user("candidate@example.com", "Job Seeker")
    except Exception as e:
        print(f"Warning during default user setup: {e}")
    
    worker.start()
    yield
    await worker.stop()

app = FastAPI(
    title="AI Job Application Agent API",
    description="Backend services for parsing profiles, matching jobs, and tailoring applications.",
    lifespan=lifespan
)

# CORS configurations
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Default user ID for MVP Single-User
DEFAULT_USER_ID = 1

# Pydantic schemas
class UserRegister(BaseModel):
    email: str
    name: str

class ApplyRequest(BaseModel):
    job_url: Optional[str] = None
    manual_text: Optional[str] = None

class FactUpdate(BaseModel):
    verified: bool

class FactCreate(BaseModel):
    category: str
    fact: str
    source: str

# API Routes
@app.get("/api/config")
def get_system_config():
    """
    Returns the current backend configuration.
    """
    return {
        "llm_provider": "local",
        "db_mode": "supabase",
        "storage_mode": "supabase",
    }

@app.post("/api/register")
def register_user(req: UserRegister):
    try:
        user_id = db.create_user(req.email, req.name)
        return {"user_id": user_id, "email": req.email, "name": req.name}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/profile/upload-resume")
async def upload_resume(file: UploadFile = File(...)):
    """
    Uploads a resume PDF, extracts texts, parses into candidate profile and facts.
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported for MVP.")
        
    try:
        contents = await file.read()
        result = await candidate_service.process_and_save_resume(
            user_id=DEFAULT_USER_ID,
            file_name=file.filename,
            file_bytes=contents
        )
        return {
            "message": "Resume uploaded and processed successfully",
            "profile_id": result["profile_id"],
            "version": result["version"]
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to process resume: {str(e)}")

@app.get("/api/profile")
def get_profile():
    """
    Returns candidate profile and verified facts list.
    """
    try:
        profile_row = db.get_candidate_profile(DEFAULT_USER_ID)
        if not profile_row:
            return {"profile": None, "facts": []}
            
        facts = db.get_candidate_facts(profile_row["id"])
        return {
            "profile": profile_row["profile_data"],
            "facts": facts,
            "profile_id": profile_row["id"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/profile/facts")
def add_profile_fact(req: FactCreate):
    try:
        profile_row = db.get_candidate_profile(DEFAULT_USER_ID)
        if not profile_row:
            raise HTTPException(status_code=400, detail="Profile must be created (upload resume) before adding facts.")
        
        fact_id = db.add_candidate_fact(
            profile_id=profile_row["id"],
            category=req.category,
            fact=req.fact,
            source=req.source,
            verified=True
        )
        return {"fact_id": fact_id, "message": "Fact added to Candidate Truth Layer."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/profile/facts/{fact_id}/verify")
def update_fact_verification(fact_id: int, req: FactUpdate):
    try:
        db.verify_candidate_fact(fact_id, req.verified)
        return {"success": True, "message": f"Fact verification set to {req.verified}."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/profile/facts/{fact_id}")
def delete_fact(fact_id: int):
    try:
        ph = "%s" if db.use_postgres else "?"
        db.execute_write(f"DELETE FROM candidate_facts WHERE id = {ph}", (fact_id,))
        return {"success": True, "message": "Fact deleted from Candidate Truth Layer."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/apply")
async def apply_job(req: ApplyRequest):
    """
    Enqueues a job application task.
    """
    if not req.job_url and not req.manual_text:
        raise HTTPException(status_code=400, detail="Either job_url or manual_text must be provided.")
        
    try:
        # Verify candidate profile exists first
        profile_row = db.get_candidate_profile(DEFAULT_USER_ID)
        if not profile_row:
            raise HTTPException(status_code=400, detail="Please upload your resume to build your profile before applying.")

        app_id = await worker.enqueue_application(
            user_id=DEFAULT_USER_ID,
            job_url=req.job_url,
            manual_text=req.manual_text
        )
        return {"app_id": app_id, "status": "QUEUED", "message": "Job enqueued for processing."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/worker/status")
def get_worker_status():
    return worker.get_status()

@app.get("/api/applications")
def get_all_applications():
    try:
        apps = db.get_applications(DEFAULT_USER_ID)
        return apps
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/applications/{app_id}")
def get_application_details(app_id: int):
    try:
        app_row = db.get_application(app_id)
        if not app_row:
            raise HTTPException(status_code=404, detail="Application not found.")
            
        match_details = db.get_job_match(DEFAULT_USER_ID, app_row["job_id"]) if app_row["job_id"] else None
        documents = db.get_application_documents(app_id)
        events = db.get_application_events(app_id)
        answers = db.get_application_answers(app_id)
        
        return {
            "application": app_row,
            "match": match_details,
            "documents": documents,
            "events": events,
            "answers": answers
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/applications/{app_id}/submit")
def submit_application(app_id: int):
    """
    Submits the application (Updates status to SUBMITTED).
    """
    try:
        app_row = db.get_application(app_id)
        if not app_row:
            raise HTTPException(status_code=404, detail="Application not found.")
            
        now_str = datetime.now().isoformat()
        db.update_application_status(app_id, "SUBMITTED", applied_at=now_str)
        db.add_application_event(app_id, "APPLICATION_SUBMITTED", "User manually approved and marked application as submitted.")
        
        return {"success": True, "message": "Application marked as submitted successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/applications/{app_id}/documents/{doc_type}")
def get_document_content(app_id: int, doc_type: str):
    """
    Returns the raw file content of a tailored application document.
    """
    try:
        docs = db.get_application_documents(app_id)
        target_doc = next((d for d in docs if d["document_type"] == doc_type), None)
        if not target_doc:
            raise HTTPException(status_code=404, detail=f"Tailored {doc_type} not found for this application.")

        # Download from storage (Supabase URI)
        path = target_doc["storage_path"]
        
        if not path.startswith("supabase://"):
            raise HTTPException(status_code=400, detail="Invalid storage path format. Only Supabase storage is supported.")
            
        parts = path.replace("supabase://", "").split("/", 1)
        bucket = parts[0]
        filename = parts[1]
        content = storage.download_file(bucket, filename)

        return PlainTextResponse(content.decode("utf-8"))
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Document file not found in storage.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Mount static files folder for the SPA
os.makedirs("app/static", exist_ok=True)
app.mount("/", StaticFiles(directory="app/static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=HOST, port=PORT, reload=True)
