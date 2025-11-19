import uuid,time


def gen_run_id():
    return f"run-{int(time.time()*1000)}-{uuid.uuid4().hex[:8]}"


def gen_trace_id(t):
    return t or f"trace-{uuid.uuid4().hex[:8]}"
