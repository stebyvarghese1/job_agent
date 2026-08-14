import asyncio
import traceback
from datetime import datetime
from app.database import db
from app.services.job_service import job_service
from app.services.match_service import match_service
from app.services.document_service import document_service

class ApplicationWorker:
    def __init__(self):
        self.queue = asyncio.Queue()
        self.active_task = None
        self.running = False
        self._loop_task = None

    def start(self):
        if not self.running:
            self.running = True
            self._loop_task = asyncio.create_task(self._worker_loop())
            print("Background worker task queue started.")

    async def stop(self):
        self.running = False
        if self._loop_task:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
            print("Background worker task queue stopped.")

    async def enqueue_application(self, user_id: int, job_url: str = None, manual_text: str = None) -> int:
        """
        Creates a skeleton application record in the DB and enqueues a processing task.
        """
        # Step 1: Create a temporary application record (state: DISCOVERED)
        # Note: company and position are filled as 'Pending...' until job analysis is done
        job_id = None
        app_id = db.create_application(
            user_id=user_id,
            job_id=None,
            position_name="Analyzing Job Details...",
            company_name="Pending...",
            job_url=job_url or "Manual Input",
            match_score=0,
            status="DISCOVERED"
        )

        db.add_application_event(app_id, "JOB_FOUND", "Job application process initiated and added to queue.")

        # Put the task arguments in the queue
        await self.queue.put({
            "app_id": app_id,
            "user_id": user_id,
            "job_url": job_url,
            "manual_text": manual_text
        })

        return app_id

    async def _worker_loop(self):
        while self.running:
            try:
                # Wait for a task
                task = await self.queue.get()
                self.active_task = task
                
                app_id = task["app_id"]
                user_id = task["user_id"]
                job_url = task["job_url"]
                manual_text = task["manual_text"]

                # Process the application
                await self._process_task(app_id, user_id, job_url, manual_text)

            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"Error in worker loop: {e}")
                traceback.print_exc()
            finally:
                if self.active_task:
                    self.queue.task_done()
                self.active_task = None
                await asyncio.sleep(1) # Small rest between tasks

    async def _process_task(self, app_id: int, user_id: int, job_url: str, manual_text: str):
        try:
            # 1. Job Analysis
            self.active_task["progress"] = 10
            self.active_task["step"] = "ANALYZING"
            self.active_task["message"] = "Fetching and analyzing job description..."
            db.update_application_status(app_id, "ANALYZING")
            db.add_application_event(app_id, "JOB_ANALYZED", "Starting job text extraction and requirements analysis.")

            job_id = await job_service.process_and_save_job(url=job_url, manual_text=manual_text)
            
            # Update application with job details
            job_data = db.get_job(job_id)
            # Update application table with the job ID and details
            db.execute_write(
                "UPDATE applications SET job_id = ?, position_name = ?, company_name = ? WHERE id = ?",
                (job_id, job_data["position_name"], job_data["company_name"], app_id)
            )

            # 2. Matching Engine
            self.active_task["progress"] = 40
            self.active_task["step"] = "MATCHING"
            self.active_task["message"] = "Correlating candidate profile vs job requirements..."
            db.update_application_status(app_id, "MATCHED")
            db.add_application_event(app_id, "MATCHED", "Job parsed. Calculating candidate match score.")

            match_result = await match_service.match_candidate_to_job(user_id, job_id)
            match_score = match_result.get("match_score", 0)

            # Update match score in application
            db.execute_write(
                "UPDATE applications SET match_score = ? WHERE id = ?",
                (match_score, app_id)
            )

            # 3. Document Tailoring
            self.active_task["progress"] = 70
            self.active_task["step"] = "TAILORING"
            self.active_task["message"] = "Tailoring resume and drafting cover letter..."
            db.update_application_status(app_id, "TAILORING")
            db.add_application_event(app_id, "DOCUMENT_GENERATED", "Match score computed. Generating custom resume and cover letter.")

            await document_service.generate_and_save_application_documents(app_id, user_id, job_id)

            # 4. Finalize
            self.active_task["progress"] = 100
            self.active_task["step"] = "READY"
            self.active_task["message"] = "Application packages generated successfully!"
            db.update_application_status(app_id, "READY")
            db.add_application_event(app_id, "READY", "Documents generated and stored. Application ready for user review.")

        except Exception as e:
            print(f"Error processing application {app_id}: {e}")
            traceback.print_exc()
            
            # Record failure state
            error_msg = str(e)
            self.active_task["progress"] = 100
            self.active_task["step"] = "FAILED"
            self.active_task["message"] = f"Failed: {error_msg}"
            
            db.update_application_status(app_id, "FAILED")
            db.add_application_event(app_id, "APPLICATION_FAILED", f"Error: {error_msg}")

    def get_status(self) -> dict:
        status_data = {
            "running": self.running,
            "queue_size": self.queue.qsize(),
            "active_task": None
        }
        if self.active_task:
            status_data["active_task"] = {
                "app_id": self.active_task["app_id"],
                "step": self.active_task.get("step", "QUEUED"),
                "progress": self.active_task.get("progress", 0),
                "message": self.active_task.get("message", "Waiting in queue..."),
            }
        return status_data

worker = ApplicationWorker()
