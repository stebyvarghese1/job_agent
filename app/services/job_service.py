import re
import httpx
from app.llm import llm
from app.database import db

class JobService:
    def clean_html(self, html_text: str) -> str:
        """
        Strips tags and script/style elements from HTML to extract readable text.
        """
        # Remove style and script tags
        clean = re.sub(r'<(script|style).*?>.*?</\1>', '', html_text, flags=re.DOTALL | re.IGNORECASE)
        # Remove comments
        clean = re.sub(r'<!--.*?-->', '', clean, flags=re.DOTALL)
        # Replace block tags with newlines
        clean = re.sub(r'</?(div|p|li|h[1-6]|tr|br).*?>', '\n', clean, flags=re.IGNORECASE)
        # Strip all remaining HTML tags
        clean = re.sub(r'<.*?>', '', clean)
        # Normalize whitespace
        clean = re.sub(r'\n\s*\n', '\n', clean)
        return clean.strip()

    async def fetch_job_url(self, url: str) -> str:
        """
        Fetches the HTML of a job page and returns clean plain text.
        """
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            return self.clean_html(response.text)

    async def analyze_job_text(self, description_text: str, source: str = "manual", job_url: str = "") -> dict:
        """
        Calls LLM to extract structured information from raw job text.
        """
        prompt = f"""
        You are an AI Job Recruiter. Your task is to analyze the following job description and extract key structural requirements.

        Job Description text:
        ---
        {description_text}
        ---

        Format your response as a JSON object matching the following structure:
        {{
            "title": "Official Position/Job Title",
            "company": "Company Name",
            "location": "Job Location (e.g. Remote, Hybrid, New York, NY)",
            "salary": "Salary range or 'Not Specified'",
            "requirements": ["Required skill 1", "Required degree", "Required experience duration", ...],
            "preferred_requirements": ["Preferred/Plus skill 1", "Preferred certification", ...],
            "description": "A brief, 2-3 sentence summary of the role."
        }}

        Do NOT invent requirements. Group requirements based on what is stated as mandatory/minimum vs. preferred/plus in the text.
        
        Keyword: analyze_job
        """
        
        job_data = await llm.generate_json(prompt)
        return job_data

    async def process_and_save_job(self, url: str = None, manual_text: str = None) -> int:
        """
        Main workflow:
        1. Fetch URL content if url provided, otherwise use manual_text.
        2. Analyze text using LLM.
        3. Save job object in database and return job_id.
        """
        if url:
            try:
                raw_text = await self.fetch_job_url(url)
                source_type = "url"
            except Exception as e:
                print(f"Scraping failed: {e}. If this is a local fallback, we will try to use the URL itself as the job description content or raise error.")
                raise ValueError(f"Failed to retrieve job details from URL: {str(e)}")
        else:
            raw_text = manual_text
            source_type = "manual"

        if not raw_text or len(raw_text.strip()) < 20:
            raise ValueError("Job description is too short or empty. Please enter a valid description.")

        # Call LLM
        job_details = await self.analyze_job_text(raw_text, source=source_type, job_url=url or "")

        # Save to database
        job_id = db.create_job(
            source=source_type,
            external_id=None,
            company_name=job_details.get("company", "Unknown Company"),
            position_name=job_details.get("title", "Job Position"),
            location=job_details.get("location", "Not Specified"),
            job_url=url or "",
            description=job_details.get("description", raw_text[:200]),
            requirements_dict=job_details.get("requirements", []),
            preferred_requirements_dict=job_details.get("preferred_requirements", []),
            salary=job_details.get("salary", "Not Specified")
        )

        return job_id

job_service = JobService()
