import io
import json
from pypdf import PdfReader
from app.llm import llm
from app.database import db

class CandidateService:
    def extract_text_from_pdf(self, pdf_bytes: bytes) -> str:
        """
        Extracts plain text from PDF bytes.
        """
        try:
            reader = PdfReader(io.BytesIO(pdf_bytes))
            text = ""
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
            return text.strip()
        except Exception as e:
            print(f"Error reading PDF: {e}")
            raise ValueError(f"Failed to read PDF file: {str(e)}")

    async def parse_candidate_profile(self, text: str) -> dict:
        """
        Calls the LLM to extract a structured profile and facts from the raw resume text.
        """
        prompt = f"""
        You are an AI Candidate Profiler. Your job is to analyze the following raw resume text and extract a structured profile.
        
        CRITICAL RULE:
        1. Extract ONLY facts explicitly mentioned in the resume. Do NOT assume, extrapolate, or invent any certifications, skills, degrees, or experience.
        2. Everything must be grounded.
        
        Resume text:
        ---
        {text}
        ---

        Format your response as a JSON object matching the following structure:
        {{
            "name": "Candidate's Full Name",
            "email": "Candidate's Email Address",
            "skills": ["Skill 1", "Skill 2", ...],
            "education": [
                {{
                    "degree": "Degree Name",
                    "institution": "University / Institution Name",
                    "year": "Graduation Year (or 'Present' / 'Ongoing')"
                }}
            ],
            "experience": [
                {{
                    "company": "Company Name",
                    "position": "Job Title",
                    "duration": "e.g., June 2021 - Present",
                    "description": "Short summary of responsibilities/achievements"
                }}
            ],
            "projects": [
                {{
                    "name": "Project Title",
                    "description": "Short description of the project"
                }}
            ],
            "facts": [
                {{
                    "category": "Skills / Experience / Education / Projects",
                    "fact": "A short, atomic, truthful statement about the candidate, e.g., 'Graduated with BS in CS in 2022' or '2 years experience using Python.'",
                    "source": "Resume"
                }}
            ]
        }}

        Identify and list all core factual statements under "facts". Make sure they are atomic, distinct, and directly verifiable from the text.
        
        Keyword: extract_profile
        """
        
        profile = await llm.generate_json(prompt)
        return profile

    async def process_and_save_resume(self, user_id: int, file_name: str, file_bytes: bytes) -> dict:
        """
        Full workflow:
        1. Extract text from PDF
        2. Parse using LLM
        3. Save to database (profile, facts, and document version)
        """
        # Extract text
        try:
            text = self.extract_text_from_pdf(file_bytes)
        except Exception:
            # Fallback: attempt to decode as plain text
            try:
                text = file_bytes.decode('utf-8')
            except Exception:
                raise ValueError("Uploaded file is not a valid PDF and cannot be parsed as plain text.")
        
        if not text:
            try:
                text = file_bytes.decode('utf-8')
            except Exception:
                raise ValueError("Uploaded file is empty or cannot be parsed as text.")

        # Parse profile
        profile = await self.parse_candidate_profile(text)
        
        # Save to database
        # 1. Profile
        profile_id = db.upsert_candidate_profile(user_id, profile)
        
        # 2. Facts
        db.clear_candidate_facts(profile_id)
        for fact_item in profile.get("facts", []):
            db.add_candidate_fact(
                profile_id=profile_id,
                category=fact_item.get("category", "General"),
                fact=fact_item.get("fact", ""),
                source=fact_item.get("source", "Resume"),
                verified=True  # Auto-verified from resume initially
            )

        # 3. Save resume document
        # Get next version number
        latest_doc = db.get_latest_document(user_id, "resume")
        next_version = (latest_doc["version"] + 1) if latest_doc else 1

        # Upload file contents (use local path or Supabase URL)
        from app.storage import storage
        storage_path = storage.upload_file("resumes", file_bytes, f"user_{user_id}_v{next_version}.pdf")
        
        db.add_document(
            user_id=user_id,
            document_type="resume",
            file_name=file_name,
            storage_path=storage_path,
            version=next_version
        )

        return {
            "profile_id": profile_id,
            "profile": profile,
            "version": next_version,
            "storage_path": storage_path
        }

candidate_service = CandidateService()
