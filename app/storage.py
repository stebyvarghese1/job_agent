import os
from app.config import SUPABASE_URL, SUPABASE_KEY

class StorageManager:
    def __init__(self):
        self.use_supabase = True
        try:
            from supabase import create_client
            self.supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
        except Exception as e:
            raise RuntimeError(f"Failed to initialize Supabase storage client: {e}")

    def upload_file(self, bucket_name: str, file_content_bytes: bytes, destination_filename: str) -> str:
        """
        Uploads file content to the specified bucket/folder and returns the storage path or URL.
        """
        # Ensure bucket exists
        try:
            self.supabase_client.storage.create_bucket(bucket_name)
        except Exception:
            pass  # Bucket might already exist

        # Upload to Supabase
        self.supabase_client.storage.from_(bucket_name).upload(
            path=destination_filename,
            file=file_content_bytes,
            file_options={"upsert": "true"}
        )
        return f"supabase://{bucket_name}/{destination_filename}"

    def download_file(self, bucket_name: str, destination_filename: str) -> bytes:
        """
        Downloads a file from storage and returns its bytes.
        """
        return self.supabase_client.storage.from_(bucket_name).download(destination_filename)

storage = StorageManager()
