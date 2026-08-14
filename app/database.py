import os
import json
import psycopg2
from datetime import datetime
from app.config import SUPABASE_DB_URL

class DatabaseManager:
    def __init__(self):
        self.use_postgres = True
        self.connection_string = SUPABASE_DB_URL
        self.init_db()

    def get_connection(self):
        return psycopg2.connect(self.connection_string)

    def init_db(self):
        conn = self.get_connection()
        cursor = conn.cursor()

        # PostgreSQL initializations
        # users
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                email VARCHAR(255) UNIQUE NOT NULL,
                name VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # candidate_profiles
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS candidate_profiles (
                id SERIAL PRIMARY KEY,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                profile_data TEXT, -- JSON structure stored as text for cross-db compatibility
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # candidate_facts
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS candidate_facts (
                id SERIAL PRIMARY KEY,
                profile_id INTEGER REFERENCES candidate_profiles(id) ON DELETE CASCADE,
                category VARCHAR(100),
                fact TEXT,
                source VARCHAR(255),
                verified BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # documents
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id SERIAL PRIMARY KEY,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                document_type VARCHAR(50),
                file_name VARCHAR(255),
                storage_path VARCHAR(500),
                version INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # jobs
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id SERIAL PRIMARY KEY,
                source VARCHAR(100),
                external_id VARCHAR(255),
                company_name VARCHAR(255),
                position_name VARCHAR(255),
                location VARCHAR(255),
                job_url TEXT,
                description TEXT,
                requirements TEXT, -- JSON structure as text
                preferred_requirements TEXT, -- JSON structure as text
                salary VARCHAR(100),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # job_matches
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS job_matches (
                id SERIAL PRIMARY KEY,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                job_id INTEGER REFERENCES jobs(id) ON DELETE CASCADE,
                match_score INTEGER,
                matched_skills TEXT, -- JSON structure as text
                missing_skills TEXT, -- JSON structure as text
                analysis TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # applications
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                id SERIAL PRIMARY KEY,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                job_id INTEGER REFERENCES jobs(id) ON DELETE CASCADE,
                position_name VARCHAR(255),
                company_name VARCHAR(255),
                job_url TEXT,
                match_score INTEGER,
                status VARCHAR(50) DEFAULT 'DISCOVERED',
                applied_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # application_documents
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS application_documents (
                id SERIAL PRIMARY KEY,
                application_id INTEGER REFERENCES applications(id) ON DELETE CASCADE,
                document_type VARCHAR(50),
                file_name VARCHAR(255),
                storage_path VARCHAR(500),
                document_version INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # application_answers
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS application_answers (
                id SERIAL PRIMARY KEY,
                application_id INTEGER REFERENCES applications(id) ON DELETE CASCADE,
                question TEXT,
                answer TEXT,
                verified BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # application_events
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS application_events (
                id SERIAL PRIMARY KEY,
                application_id INTEGER REFERENCES applications(id) ON DELETE CASCADE,
                event_type VARCHAR(50),
                message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        conn.commit()
        conn.close()

    def execute_write(self, query, params=None):
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(query, params or ())
            last_id = None
            try:
                last_id = cursor.fetchone()[0]
            except Exception:
                pass
            conn.commit()
            return last_id
        finally:
            conn.close()

    def execute_read_one(self, query, params=None):
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(query, params or ())
            row = cursor.fetchone()
            if row is None:
                return None
            colnames = [desc[0] for desc in cursor.description]
            return dict(zip(colnames, row))
        finally:
            conn.close()

    def execute_read_all(self, query, params=None):
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(query, params or ())
            rows = cursor.fetchall()
            colnames = [desc[0] for desc in cursor.description]
            return [dict(zip(colnames, row)) for row in rows]
        finally:
            conn.close()

    # User operations
    def create_user(self, email, name):
        if self.use_postgres:
            return self.execute_write(
                "INSERT INTO users (email, name) VALUES (%s, %s) ON CONFLICT (email) DO UPDATE SET name = EXCLUDED.name RETURNING id",
                (email, name)
            )
        else:
            # SQLite does not support ON CONFLICT ... DO UPDATE easily with RETURNING, so check manually
            existing = self.execute_read_one("SELECT id FROM users WHERE email = ?", (email,))
            if existing:
                self.execute_write("UPDATE users SET name = ? WHERE id = ?", (name, existing['id']))
                return existing['id']
            return self.execute_write("INSERT INTO users (email, name) VALUES (?, ?)", (email, name))

    def get_user_by_email(self, email):
        ph = "%s" if self.use_postgres else "?"
        return self.execute_read_one(f"SELECT * FROM users WHERE email = {ph}", (email,))

    def get_user(self, user_id):
        ph = "%s" if self.use_postgres else "?"
        return self.execute_read_one(f"SELECT * FROM users WHERE id = {ph}", (user_id,))

    # Candidate profile operations
    def upsert_candidate_profile(self, user_id, profile_data_dict):
        profile_data_json = json.dumps(profile_data_dict)
        ph = "%s" if self.use_postgres else "?"
        
        # Check if profile exists
        existing = self.execute_read_one(f"SELECT id FROM candidate_profiles WHERE user_id = {ph}", (user_id,))
        
        if existing:
            profile_id = existing['id']
            self.execute_write(
                f"UPDATE candidate_profiles SET profile_data = {ph}, updated_at = CURRENT_TIMESTAMP WHERE id = {ph}",
                (profile_data_json, profile_id)
            )
            return profile_id
        else:
            if self.use_postgres:
                return self.execute_write(
                    "INSERT INTO candidate_profiles (user_id, profile_data) VALUES (%s, %s) RETURNING id",
                    (user_id, profile_data_json)
                )
            else:
                return self.execute_write(
                    "INSERT INTO candidate_profiles (user_id, profile_data) VALUES (?, ?)",
                    (user_id, profile_data_json)
                )

    def get_candidate_profile(self, user_id):
        ph = "%s" if self.use_postgres else "?"
        row = self.execute_read_one(f"SELECT * FROM candidate_profiles WHERE user_id = {ph}", (user_id,))
        if row and row['profile_data']:
            row['profile_data'] = json.loads(row['profile_data'])
        return row

    # Facts operations
    def add_candidate_fact(self, profile_id, category, fact, source, verified=False):
        verified_val = verified if self.use_postgres else (1 if verified else 0)
        if self.use_postgres:
            return self.execute_write(
                "INSERT INTO candidate_facts (profile_id, category, fact, source, verified) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                (profile_id, category, fact, source, verified_val)
            )
        else:
            return self.execute_write(
                "INSERT INTO candidate_facts (profile_id, category, fact, source, verified) VALUES (?, ?, ?, ?, ?)",
                (profile_id, category, fact, source, verified_val)
            )

    def get_candidate_facts(self, profile_id):
        ph = "%s" if self.use_postgres else "?"
        rows = self.execute_read_all(f"SELECT * FROM candidate_facts WHERE profile_id = {ph}", (profile_id,))
        for r in rows:
            r['verified'] = bool(r['verified'])
        return rows

    def clear_candidate_facts(self, profile_id):
        ph = "%s" if self.use_postgres else "?"
        self.execute_write(f"DELETE FROM candidate_facts WHERE profile_id = {ph}", (profile_id,))

    def verify_candidate_fact(self, fact_id, verified):
        verified_val = verified if self.use_postgres else (1 if verified else 0)
        ph = "%s" if self.use_postgres else "?"
        self.execute_write(
            f"UPDATE candidate_facts SET verified = {ph} WHERE id = {ph}",
            (verified_val, fact_id)
        )

    # Documents operations
    def add_document(self, user_id, document_type, file_name, storage_path, version):
        if self.use_postgres:
            return self.execute_write(
                "INSERT INTO documents (user_id, document_type, file_name, storage_path, version) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                (user_id, document_type, file_name, storage_path, version)
            )
        else:
            return self.execute_write(
                "INSERT INTO documents (user_id, document_type, file_name, storage_path, version) VALUES (?, ?, ?, ?, ?)",
                (user_id, document_type, file_name, storage_path, version)
            )

    def get_documents(self, user_id):
        ph = "%s" if self.use_postgres else "?"
        return self.execute_read_all(f"SELECT * FROM documents WHERE user_id = {ph} ORDER BY version DESC", (user_id,))

    def get_latest_document(self, user_id, document_type):
        ph = "%s" if self.use_postgres else "?"
        if self.use_postgres:
            return self.execute_read_one(
                f"SELECT * FROM documents WHERE user_id = %s AND document_type = %s ORDER BY version DESC LIMIT 1",
                (user_id, document_type)
            )
        else:
            return self.execute_read_one(
                f"SELECT * FROM documents WHERE user_id = ? AND document_type = ? ORDER BY version DESC LIMIT 1",
                (user_id, document_type)
            )

    # Jobs operations
    def create_job(self, source, external_id, company_name, position_name, location, job_url, description, requirements_dict, preferred_requirements_dict, salary):
        reqs = json.dumps(requirements_dict)
        pref_reqs = json.dumps(preferred_requirements_dict)
        if self.use_postgres:
            return self.execute_write(
                "INSERT INTO jobs (source, external_id, company_name, position_name, location, job_url, description, requirements, preferred_requirements, salary) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (source, external_id, company_name, position_name, location, job_url, description, reqs, pref_reqs, salary)
            )
        else:
            return self.execute_write(
                "INSERT INTO jobs (source, external_id, company_name, position_name, location, job_url, description, requirements, preferred_requirements, salary) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (source, external_id, company_name, position_name, location, job_url, description, reqs, pref_reqs, salary)
            )

    def get_job(self, job_id):
        ph = "%s" if self.use_postgres else "?"
        row = self.execute_read_one(f"SELECT * FROM jobs WHERE id = {ph}", (job_id,))
        if row:
            row['requirements'] = json.loads(row['requirements']) if row['requirements'] else []
            row['preferred_requirements'] = json.loads(row['preferred_requirements']) if row['preferred_requirements'] else []
        return row

    def get_all_jobs(self):
        rows = self.execute_read_all("SELECT * FROM jobs ORDER BY id DESC")
        for r in rows:
            r['requirements'] = json.loads(r['requirements']) if r['requirements'] else []
            r['preferred_requirements'] = json.loads(r['preferred_requirements']) if r['preferred_requirements'] else []
        return rows

    # Match operations
    def upsert_job_match(self, user_id, job_id, match_score, matched_skills_list, missing_skills_list, analysis):
        matched = json.dumps(matched_skills_list)
        missing = json.dumps(missing_skills_list)
        ph = "%s" if self.use_postgres else "?"
        
        existing = self.execute_read_one(
            f"SELECT id FROM job_matches WHERE user_id = {ph} AND job_id = {ph}",
            (user_id, job_id)
        )
        
        if existing:
            self.execute_write(
                f"UPDATE job_matches SET match_score = {ph}, matched_skills = {ph}, missing_skills = {ph}, analysis = {ph} WHERE id = {ph}",
                (match_score, matched, missing, analysis, existing['id'])
            )
            return existing['id']
        else:
            if self.use_postgres:
                return self.execute_write(
                    "INSERT INTO job_matches (user_id, job_id, match_score, matched_skills, missing_skills, analysis) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                    (user_id, job_id, match_score, matched, missing, analysis)
                )
            else:
                return self.execute_write(
                    "INSERT INTO job_matches (user_id, job_id, match_score, matched_skills, missing_skills, analysis) VALUES (?, ?, ?, ?, ?, ?)",
                    (user_id, job_id, match_score, matched, missing, analysis)
                )

    def get_job_match(self, user_id, job_id):
        ph = "%s" if self.use_postgres else "?"
        if self.use_postgres:
            row = self.execute_read_one(
                "SELECT * FROM job_matches WHERE user_id = %s AND job_id = %s",
                (user_id, job_id)
            )
        else:
            row = self.execute_read_one(
                "SELECT * FROM job_matches WHERE user_id = ? AND job_id = ?",
                (user_id, job_id)
            )
        if row:
            row['matched_skills'] = json.loads(row['matched_skills']) if row['matched_skills'] else []
            row['missing_skills'] = json.loads(row['missing_skills']) if row['missing_skills'] else []
        return row

    # Applications operations
    def create_application(self, user_id, job_id, position_name, company_name, job_url, match_score, status='DISCOVERED'):
        if self.use_postgres:
            return self.execute_write(
                "INSERT INTO applications (user_id, job_id, position_name, company_name, job_url, match_score, status) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (user_id, job_id, position_name, company_name, job_url, match_score, status)
            )
        else:
            return self.execute_write(
                "INSERT INTO applications (user_id, job_id, position_name, company_name, job_url, match_score, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (user_id, job_id, position_name, company_name, job_url, match_score, status)
            )

    def update_application_status(self, app_id, status, applied_at=None):
        ph = "%s" if self.use_postgres else "?"
        if applied_at:
            self.execute_write(
                f"UPDATE applications SET status = {ph}, applied_at = {ph}, updated_at = CURRENT_TIMESTAMP WHERE id = {ph}",
                (status, applied_at, app_id)
            )
        else:
            self.execute_write(
                f"UPDATE applications SET status = {ph}, updated_at = CURRENT_TIMESTAMP WHERE id = {ph}",
                (status, app_id)
            )

    def get_applications(self, user_id):
        ph = "%s" if self.use_postgres else "?"
        return self.execute_read_all(f"SELECT * FROM applications WHERE user_id = {ph} ORDER BY id DESC", (user_id,))

    def get_application(self, app_id):
        ph = "%s" if self.use_postgres else "?"
        return self.execute_read_one(f"SELECT * FROM applications WHERE id = {ph}", (app_id,))

    # Application documents operations
    def add_application_document(self, application_id, document_type, file_name, storage_path, document_version):
        if self.use_postgres:
            return self.execute_write(
                "INSERT INTO application_documents (application_id, document_type, file_name, storage_path, document_version) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                (application_id, document_type, file_name, storage_path, document_version)
            )
        else:
            return self.execute_write(
                "INSERT INTO application_documents (application_id, document_type, file_name, storage_path, document_version) VALUES (?, ?, ?, ?, ?)",
                (application_id, document_type, file_name, storage_path, document_version)
            )

    def get_application_documents(self, application_id):
        ph = "%s" if self.use_postgres else "?"
        return self.execute_read_all(f"SELECT * FROM application_documents WHERE application_id = {ph}", (application_id,))

    # Application answers operations
    def add_application_answer(self, application_id, question, answer, verified=False):
        verified_val = verified if self.use_postgres else (1 if verified else 0)
        if self.use_postgres:
            return self.execute_write(
                "INSERT INTO application_answers (application_id, question, answer, verified) VALUES (%s, %s, %s, %s) RETURNING id",
                (application_id, question, answer, verified_val)
            )
        else:
            return self.execute_write(
                "INSERT INTO application_answers (application_id, question, answer, verified) VALUES (?, ?, ?, ?)",
                (application_id, question, answer, verified_val)
            )

    def get_application_answers(self, application_id):
        ph = "%s" if self.use_postgres else "?"
        rows = self.execute_read_all(f"SELECT * FROM application_answers WHERE application_id = {ph}", (application_id,))
        for r in rows:
            r['verified'] = bool(r['verified'])
        return rows

    # Application events operations
    def add_application_event(self, application_id, event_type, message):
        if self.use_postgres:
            return self.execute_write(
                "INSERT INTO application_events (application_id, event_type, message) VALUES (%s, %s, %s) RETURNING id",
                (application_id, event_type, message)
            )
        else:
            return self.execute_write(
                "INSERT INTO application_events (application_id, event_type, message) VALUES (?, ?, ?)",
                (application_id, event_type, message)
            )

    def get_application_events(self, application_id):
        ph = "%s" if self.use_postgres else "?"
        return self.execute_read_all(f"SELECT * FROM application_events WHERE application_id = {ph} ORDER BY id ASC", (application_id,))

db = DatabaseManager()
