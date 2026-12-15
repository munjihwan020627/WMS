"""Generate credentials once for the loopback-only Compose lab."""
from pathlib import Path
import secrets

path = Path(__file__).resolve().parents[1] / ".env"
with path.open("x", encoding="utf-8") as stream:
    path.chmod(0o600)
    for key in ("DJANGO_SECRET_KEY", "POSTGRES_PASSWORD"):
        stream.write(f"{key}={secrets.token_urlsafe(48)}\n")
