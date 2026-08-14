import json
from app.llm import llm
from app.database import db

class MatchService:
    async def match_candidate_to_job(self, user_id: int, job_id: int) -> dict:
        """
        Retrieves candidate profile + facts and matches them against the job description using LLM.
        """
        # Fetch candidate profile and verified facts
        profile_row = db.get_candidate_profile(user_id)
        if not profile_row:
            raise ValueError("Candidate profile not found. Please upload a resume first.")

        profile_id = profile_row["id"]
        facts = db.get_candidate_facts(profile_id)
        
        # Format candidate facts text
        facts_list = [f"- [{f['category']}] {f['fact']}" for f in facts]
        facts_str = "\n".join(facts_list)

        # Fetch job requirements
        job = db.get_job(job_id)
        if not job:
            raise ValueError("Job not found in database.")

        job_reqs = job.get("requirements", [])
        job_pref = job.get("preferred_requirements", [])
        
        job_str = f"""
        Position: {job['position_name']}
        Company: {job['company_name']}
        Required Qualifications: {', '.join(job_reqs)}
        Preferred Qualifications: {', '.join(job_pref)}
        Job Description: {job['description']}
        """

        prompt = f"""
        You are an AI Hiring Match Engine. Compare the candidate's verified facts and profile against the job requirements.
        Determine the match percentage and identify matching vs. missing requirements.

        Candidate Profile & Verified Facts:
        ---
        {facts_str}
        ---

        Job Details:
        ---
        {job_str}
        ---

        CRITICAL RULE:
        Only list skills or qualifications under "matched_skills" if they are directly mentioned in the Candidate Facts.
        Do NOT assume the candidate has a skill unless it is listed in their facts. If they don't have it, list it in "missing_skills".

        Format your response as a JSON object matching the following structure:
        {{
            "match_score": 85, // Integer score between 0 and 100
            "matched_skills": ["Skill 1", "Skill 2", ...], // List of skills/requirements candidate satisfies
            "missing_skills": ["Missing Skill 1", ...], // List of skills/requirements stated in job but missing from candidate profile
            "analysis": "Provide a 3-4 sentence detailed comparison of strengths, gaps, and recommendations."
        }}

        Keyword: match_score
        """

        match_result = await llm.generate_json(prompt)
        
        # Save matching result to database
        db.upsert_job_match(
            user_id=user_id,
            job_id=job_id,
            match_score=match_result.get("match_score", 0),
            matched_skills_list=match_result.get("matched_skills", []),
            missing_skills_list=match_result.get("missing_skills", []),
            analysis=match_result.get("analysis", "")
        )

        return match_result

match_service = MatchService()
