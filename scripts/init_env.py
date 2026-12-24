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
    data = data.replace("POSTGRES_PASSWORD=\n", f"POSTGRES_PASSWORD={secrets.token_hex(32)}\n")
    with open(target, "x", encoding="utf-8", opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
        f.write(data)
