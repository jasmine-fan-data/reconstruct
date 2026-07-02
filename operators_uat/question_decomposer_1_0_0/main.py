# -*- coding: utf-8 -*-

import json
from typing import Any, Dict

from core import decompose_question
from log import logger
from response import ResMsg, ResponseCode, ResponseMessage

_DEFAULT_ERROR_DATA = {"need_decompose": False, "sub_questions": []}


def _validate_inputs(inputs: Dict[str, Any]) -> tuple[bool, str]:
    """校验输入参数。"""

    question = inputs.get("question")
    if not isinstance(question, str) or not question.strip():
        return False, "question is required"

    llm_service = inputs.get("llm_service")
    if not isinstance(llm_service, dict):
        return False, "llm_service is required"

    base_url = llm_service.get("base_url")
    api_key = llm_service.get("api_key")
    model_name = llm_service.get("model_name") or llm_service.get("model")
    if not isinstance(base_url, str) or not base_url.strip():
        return False, "llm_service.base_url is required"
    if not isinstance(api_key, str) or not api_key.strip():
        return False, "llm_service.api_key is required"
    if not isinstance(model_name, str) or not model_name.strip():
        return False, "llm_service.model_name is required"

    max_sub_questions = inputs.get("max_sub_questions", 3)
    if isinstance(max_sub_questions, bool):
        return False, "max_sub_questions must be an integer between 1 and 5"
    try:
        max_sub_questions = int(max_sub_questions)
    except (TypeError, ValueError):
        return False, "max_sub_questions must be an integer between 1 and 5"
    if max_sub_questions < 1 or max_sub_questions > 5:
        return False, "max_sub_questions must be between 1 and 5"

    return True, ""


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """问题分解算子入口。"""

    resp = ResMsg()
    try:
        valid, err_msg = _validate_inputs(inputs)
        if not valid:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"{ResponseMessage.PARAM_FAIL}: {err_msg}",
                data={},
            )
            return resp.data

        question = str(inputs.get("question", "")).strip()
        llm_service = dict(inputs.get("llm_service", {}))
        llm_service["model_name"] = str(llm_service.get("model_name") or llm_service.get("model")).strip()
        max_sub_questions = int(inputs.get("max_sub_questions", 3))

        result = decompose_question(
            question=question,
            llm_service=llm_service,
            max_sub_questions=max_sub_questions,
        )
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=result)
        return resp.data
    except Exception as exc:
        logger.exception("question_decomposer 算子执行异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}",
            data=_DEFAULT_ERROR_DATA,
        )
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "question": "白金信用卡年费怎么减免，和普通信用卡有什么区别？",
        "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
        },
        "max_sub_questions": 3,
    }
    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))
