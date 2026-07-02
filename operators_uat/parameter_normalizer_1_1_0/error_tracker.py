# -*- coding: utf-8 -*-
import traceback
import inspect
import json

ERRORS = []


def add_error(e):
    frame = inspect.stack()[1]
    ERRORS.append({
        "where": f"{frame.filename}:{frame.lineno}",
        "type": type(e).__name__,
        "msg": str(e),
        "stack": traceback.format_exception(type(e), e, e.__traceback__)
    })


def get_errors_str():
    if not ERRORS:
        return ""
    return json.dumps(ERRORS,ensure_ascii=False)


def clear_errors():
    ERRORS.clear()
