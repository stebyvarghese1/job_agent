import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from absolute path
BASE_DIR = Path(__file__).resolve().parent.parent
env_path = BASE_DIR / ".env"
load_dotenv(dotenv_path=env_path)

# App Settings
PORT = int(os.getenv("PORT", 8000))
HOST = os.getenv("HOST", "127.0.0.1")

# Supabase Configurations
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")
SUPABASE_DB_URL = os.getenv("SUPABASE_DB_URL", "")

if not SUPABASE_URL or not SUPABASE_KEY or not SUPABASE_DB_URL:
    raise ValueError("Supabase Configurations (SUPABASE_URL, SUPABASE_KEY, SUPABASE_DB_URL) are mandatory.")



