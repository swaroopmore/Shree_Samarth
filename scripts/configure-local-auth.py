"""Create local signing and staff gateway secrets in ignored environment files."""
import secrets
from pathlib import Path

from dotenv import dotenv_values, set_key

root = Path(__file__).resolve().parents[1]
backend_path = root / ".env"
frontend_path = root / "frontend" / ".env.local"
if not backend_path.exists() or not frontend_path.exists():
    raise SystemExit("Configure the database and run configure-local-enquiries.py first.")
backend = dotenv_values(backend_path)
frontend = dotenv_values(frontend_path)
signing_key = backend.get("JWT_SECRET_KEY") or ""
if not signing_key or signing_key.startswith(("CHANGE", "GENERATE")):
    set_key(backend_path, "JWT_SECRET_KEY", secrets.token_urlsafe(64))
elif len(signing_key) < 48:
    raise SystemExit("The existing signing key is too short. Set a strong key locally; do not share it in chat.")
def configured(value):
    return value if value and not value.startswith(("CHANGE", "GENERATE")) else None
left = configured(backend.get("STAFF_GATEWAY_KEY"))
right = configured(frontend.get("STAFF_GATEWAY_KEY"))
if left and right and left != right:
    raise SystemExit("Staff gateway keys differ. Align them locally without sharing their values.")
key = left or right or secrets.token_urlsafe(48)
if len(key) < 32:
    raise SystemExit("The existing staff gateway key is too short.")
if not left:
    set_key(backend_path, "STAFF_GATEWAY_KEY", key)
if not right:
    set_key(frontend_path, "STAFF_GATEWAY_KEY", key)
print("Local signing and staff gateway secrets configured. No values were displayed. Restart both servers.")
