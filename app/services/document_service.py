import os
from app.llm import llm
from app.database import db
from app.storage import storage

class DocumentService:
    async def tailor_resume(self, user_id: int, job_id: int) -> str:
        """
        Generates a tailored resume text highlighting the candidate's experiences that match the job requirements,
        strictly keeping all facts truthful.
        """
        profile_row = db.get_candidate_profile(user_id)
        if not profile_row:
            raise ValueError("Candidate profile not found.")
            
        profile_id = profile_row["id"]
        facts = db.get_candidate_facts(profile_id)
        facts_str = "\n".join([f"- [{f['category']}] {f['fact']}" for f in facts])

        job = db.get_job(job_id)
        if not job:
            raise ValueError("Job not found.")

        prompt = f"""
        You are an ATS Expert and Resume Writer. Your task is to rewrite/format a tailored Resume summary and highlight sections.
        
        CRITICAL RULES:
        1. All details MUST be 100% grounded in the candidate's verified facts. Do NOT invent new job titles, dates, certifications, degrees, or experiences.
        2. Optimize formatting and descriptions of EXISTING experience to use terminology matching the job description where appropriate.
        3. Make it ATS-friendly and focused.

        Candidate Verified Facts:
        ---
        {facts_str}
        ---

        Target Job Description:
        ---
        Position: {job['position_name']}
        Company: {job['company_name']}
        Description: {job['description']}
        ---

        Provide a beautifully formatted Markdown resume. Include Contact details, a tailored Professional Summary, a Tech Stack section highlighting matching tools, Work Experience highlights matching job keywords (but truthful to description), and Education.
        
        Keyword: tailor_resume
        """

        tailored_resume = await llm.generate_text(prompt)
        return tailored_resume

    async def generate_cover_letter(self, user_id: int, job_id: int) -> str:
        """
        Generates a tailored cover letter explaining why the candidate is a match, grounded in truthful candidate details.
        """
        profile_row = db.get_candidate_profile(user_id)
        if not profile_row:
            raise ValueError("Candidate profile not found.")
            
        profile_id = profile_row["id"]
        facts = db.get_candidate_facts(profile_id)
        facts_str = "\n".join([f"- [{f['category']}] {f['fact']}" for f in facts])

        job = db.get_job(job_id)
        if not job:
            raise ValueError("Job not found.")

        prompt = f"""
        You are an AI Career Consultant. Write a compelling, highly professional cover letter matching the candidate's background to the job requirements.
        
        CRITICAL RULES:
        1. All claims about the candidate's experience, certifications, and skills MUST be grounded in the verified candidate facts. Do NOT hallucinate skills or qualifications.
        2. Emphasize why the candidate's background fits the company and the position.
        3. Keep the tone professional, persuasive, and engaging.

        Candidate Verified Facts:
        ---
        {facts_str}
        ---

        Target Job Details:
        ---
        Position: {job['position_name']}
        Company: {job['company_name']}
        Description: {job['description']}
        ---

        Provide a complete cover letter (Recipient info, Salutation, 3-4 body paragraphs, Sign-off).
        
        Keyword: cover_letter
        """

        cover_letter = await llm.generate_text(prompt)
        return cover_letter

    async def generate_and_save_application_documents(self, application_id: int, user_id: int, job_id: int) -> dict:
        """
        Generates tailored resume and cover letter, uploads them to storage, and registers them in the application_documents DB.
        """
        # Tailor Resume
        tailored_resume_text = await self.tailor_resume(user_id, job_id)
        # Tailor Cover Letter
        cover_letter_text = await self.generate_cover_letter(user_id, job_id)

        # Storage bucket is "applications" under path "applications/{application_id}/..."
        # Upload Tailored Resume as .md or .txt
        resume_bytes = tailored_resume_text.encode("utf-8")
        resume_path = storage.upload_file(
            bucket_name="applications",
            file_content_bytes=resume_bytes,
            destination_filename=f"{application_id}/tailored_resume.md"
        )

        # Upload Cover Letter
        cl_bytes = cover_letter_text.encode("utf-8")
        cl_path = storage.upload_file(
            bucket_name="applications",
            file_content_bytes=cl_bytes,
            destination_filename=f"{application_id}/cover_letter.md"
        )

        # Register in database
        # 1. Tailored Resume
        db.add_application_document(
            application_id=application_id,
            document_type="resume",
            file_name="tailored_resume.md",
            storage_path=resume_path,
            document_version=1
        )

        # 2. Cover Letter
        db.add_application_document(
            application_id=application_id,
            document_type="cover_letter",
            file_name="cover_letter.md",
            storage_path=cl_path,
            document_version=1
        )

        return {
            "tailored_resume_text": tailored_resume_text,
            "cover_letter_text": cover_letter_text,
            "resume_storage_path": resume_path,
            "cover_letter_storage_path": cl_path
        }

document_service = DocumentService()
