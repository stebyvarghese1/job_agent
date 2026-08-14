import asyncio
import json
import sys
import os

# Adjust path to find app package
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from app.database import db
from app.services.candidate_service import candidate_service
from app.services.job_service import job_service
from app.services.match_service import match_service
from app.services.document_service import document_service
from app.storage import storage

async def run_verification():
    print("=== STARTING AI JOB APPLICATION AGENT VERIFICATION ===")

    # 1. Database Init Check
    print("\n[Step 1] Initializing Supabase PostgreSQL database...")
    try:
        db.init_db()
        print("Success: Supabase DB initialized and connected.")
    except Exception as e:
        print(f"Failure: Supabase DB initialization failed: {e}")
        return False

    # 2. User Setup
    print("\n[Step 2] Setting up mock user...")
    user_id = db.create_user("test-seeker@example.com", "Test Job Seeker")
    print(f"Success: User created with ID: {user_id}")

    # 3. Candidate Resume Upload Simulation
    print("\n[Step 3] Simulating Resume Upload & Facts Extraction...")
    mock_pdf_content = b"PDF MOCK CONTENT - JANE DOE - PYTHON DEVELOPER - State University BS CS"
    result = await candidate_service.process_and_save_resume(
        user_id=user_id,
        file_name="Jane_Doe_Resume.pdf",
        file_bytes=mock_pdf_content
    )
    print("Success: Resume uploaded & parsed.")
    print(f"Parsed Name: {result['profile'].get('name')}")
    print(f"Parsed Skills: {result['profile'].get('skills')}")
    print(f"Extracted Facts: {len(result['profile'].get('facts', []))} items")
    
    # 4. Job Search & Scrape Simulation
    print("\n[Step 4] Simulating Job Extraction...")
    mock_job_description = """
    Job Title: Backend Python Developer
    Company: Innovative Software LLC
    Location: Remote
    Salary: $95,000
    
    Requirements:
    - Python (mandatory)
    - SQL (mandatory)
    - Git (mandatory)
    - REST APIs (mandatory)
    
    Preferred:
    - FastAPI
    - Docker
    """
    job_id = await job_service.process_and_save_job(manual_text=mock_job_description)
    job_data = db.get_job(job_id)
    print(f"Success: Job created with ID: {job_id}")
    print(f"Parsed Job Position: {job_data['position_name']}")
    print(f"Parsed Job Company: {job_data['company_name']}")

    # 5. Matching Engine Scoring
    print("\n[Step 5] Simulating Match Scoring Engine...")
    match_result = await match_service.match_candidate_to_job(user_id=user_id, job_id=job_id)
    print("Success: Match result generated.")
    print(f"Match Score: {match_result.get('match_score')}%")
    print(f"Matched Skills: {match_result.get('matched_skills')}")
    print(f"Missing Skills: {match_result.get('missing_skills')}")

    # 6. Document Tailoring
    print("\n[Step 6] Simulating tailored resume and cover letter generation...")
    # Create application skeleton
    app_id = db.create_application(
        user_id=user_id,
        job_id=job_id,
        position_name=job_data["position_name"],
        company_name=job_data["company_name"],
        job_url="Manual Input",
        match_score=match_result["match_score"],
        status="MATCHED"
    )
    
    doc_result = await document_service.generate_and_save_application_documents(
        application_id=app_id,
        user_id=user_id,
        job_id=job_id
    )
    print("Success: Tailored documents saved.")
    print(f"Resume storage path: {doc_result['resume_storage_path']}")
    print(f"Cover letter storage path: {doc_result['cover_letter_storage_path']}")

    # Verify files generated in Supabase storage
    try:
        res_path = doc_result['resume_storage_path']
        cl_path = doc_result['cover_letter_storage_path']
        if not res_path.startswith("supabase://") or not cl_path.startswith("supabase://"):
            raise ValueError(f"Invalid storage path schemas: resume={res_path}, cover_letter={cl_path}")

        # Download resume
        res_parts = res_path.replace("supabase://", "").split("/", 1)
        res_content = storage.download_file(res_parts[0], res_parts[1])
        
        # Download cover letter
        cl_parts = cl_path.replace("supabase://", "").split("/", 1)
        cl_content = storage.download_file(cl_parts[0], cl_parts[1])

        if len(res_content) > 0 and len(cl_content) > 0:
            print("Success: Tailored documents generated and verified in Supabase storage.")
        else:
            raise ValueError("Downloaded documents are empty.")
    except Exception as e:
        print(f"Failure: Document verification in storage failed: {e}")
        return False

    print("\n=== VERIFICATION COMPLETE: ALL PIPELINE TESTS PASSED ===")
    return True

if __name__ == "__main__":
    success = asyncio.run(run_verification())
    if not success:
        sys.exit(1)
