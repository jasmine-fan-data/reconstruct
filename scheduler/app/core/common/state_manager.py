# -*- coding: utf-8 -*-

import uuid
import time


def gen_run_id():
    return f"run-{int(time.time()*1000)}-{uuid.uuid4().hex[:8]}"


def gen_trace_id(existing_trace_id=None):
    """优先使用传入的trace_id，如果没有则生成新的"""
    if existing_trace_id and existing_trace_id.strip():
        return existing_trace_id.strip()
    return f"trace-{uuid.uuid4().hex[:8]}"