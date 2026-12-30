"""Configure ignored local environment files without displaying any secrets.

Run with backend/.venv/Scripts/python.exe from the project root.
"""
from pathlib import Path
import secrets

from dotenv import dotenv_values, set_key

root = Path(__file__).resolve().parents[1]
backend_env = root / ".env"
frontend_env = root / "frontend" / ".env.local"
backend = dotenv_values(backend_env)
frontend = dotenv_values(frontend_env)
backend_key = backend.get("ADMISSIONS_GATEWAY_KEY")
frontend_key = frontend.get("ADMISSIONS_GATEWAY_KEY")
if backend_key and backend_key.startswith("GENERATE_LOCALLY"):
    backend_key = None
if frontend_key and frontend_key.startswith("GENERATE_LOCALLY"):
    frontend_key = None
if backend_key and frontend_key and backend_key != frontend_key:
    raise SystemExit("Local gateway keys differ. Align them locally; do not paste them into chat.")
key = backend_key or frontend_key or secrets.token_urlsafe(48)
if len(key) < 32:
    raise SystemExit("The configured local gateway key must contain at least 32 characters.")
if not backend_env.exists():
    raise SystemExit("Configure the root .env database settings first, using .env.example.")
frontend_env.touch(exist_ok=True)
if not backend_key:
    set_key(backend_env, "ADMISSIONS_GATEWAY_KEY", key)
if not frontend_key:
    set_key(frontend_env, "ADMISSIONS_GATEWAY_KEY", key)
if not frontend.get("BACKEND_URL"):
    set_key(frontend_env, "BACKEND_URL", "http://127.0.0.1:8000")
print("Local enquiry gateway configured. No secret values were printed. Restart both applications.")
