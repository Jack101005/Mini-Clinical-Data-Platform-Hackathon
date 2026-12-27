import hashlib
import hmac
import os
import secrets
from pathlib import Path


def load_secret(path: Path) -> bytes:
    env = os.getenv("CLINICAL_SECRET")
    if env:
        return env.encode()
    path = Path(path)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_hex(32))
        path.chmod(0o600)
    return path.read_text().strip().encode()


class Pseudonymizer:
    def __init__(self, secret: bytes):
        self.secret = secret

    def _digest(self, kind: str, value: str) -> str:
        return hmac.new(self.secret, f"{kind}:{value}".encode(), hashlib.sha256).hexdigest()

    def patient(self, value: str) -> str:
        return "P" + self._digest("patient", value)[:12].upper()

    def encounter(self, value: str) -> str:
        return "E" + self._digest("encounter", value)[:12].upper() if value else ""

    def shift_days(self, value: str, attempt: int = 0) -> int:
        n = int(self._digest(f"shift{attempt}", value)[:8], 16) % 730
        return n - 365 if n < 365 else n - 364

    def map(self, kind: str, values) -> dict:
        fn = getattr(self, kind)
        return {v: fn(v) for v in set(values)}
