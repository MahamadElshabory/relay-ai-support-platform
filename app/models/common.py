from datetime import datetime, timezone
from uuid import uuid4

def uid() -> str:
    return str(uuid4())

def now():
    return datetime.now(timezone.utc)
