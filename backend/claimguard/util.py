from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def sha256(obj) -> str:
    if not isinstance(obj, (bytes, str)):
        obj = json.dumps(obj, ensure_ascii=False, sort_keys=True)
    if isinstance(obj, str):
        obj = obj.encode("utf-8")
    return hashlib.sha256(obj).hexdigest()
