"""Generate local-only settings once, without overwriting existing secrets."""

import os
import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
target = root / ".env"
if target.exists():
    print("Keeping existing .env")
else:
    data = (root / ".env.example").read_text(encoding="utf-8")
    replacements = {
        "POSTGRES_PASSWORD": secrets.token_hex(32),
        "SESSION_SECRET": secrets.token_hex(32),
        "S3_ACCESS_KEY": f"app{secrets.token_hex(8)}",
        "S3_SECRET_KEY": secrets.token_hex(32),
    }
    for key, value in replacements.items():
        data = data.replace(f"{key}=\n", f"{key}={value}\n")
    with open(target, "x", encoding="utf-8", opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
        f.write(data)
