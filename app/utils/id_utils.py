import time
import uuid


def generate_run_id() -> str:
    return f"run-{int(time.time() * 1000)}-{uuid.uuid4().hex[:8]}"


def ensure_trace_id(trace_id: str | None) -> str:
    return trace_id or f"trace-{uuid.uuid4().hex[:8]}"
