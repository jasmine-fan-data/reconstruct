# -*- coding: utf-8 -*-

from __future__ import annotations

import json
from typing import Any, Dict, List

from core import generate_faq
from log import logger
from prompts import DEFAULT_SYS_PROMPT, DEFAULT_USR_PROMPT
from response import (
    EmptyResultError,
    FAQGeneratorError,
    LLMServiceError,
    ParamValidationError,
    ResponseCode,
    ResponseMessage,
    ResMsg,
    ResultParseError,
)


def _validate_positive_integer(value: Any, param_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=param_name, detail="必须是大于 0 的整数")
    return value


def _as_optional_string(value: Any) -> str:
    return str(value or "").strip()


def _validate_corpus_list(value: Any) -> List[Dict[str, Any]]:
    if not isinstance(value, list) or not value:
        raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name="corpus_list", detail="必须是非空数组")

    items: List[Dict[str, Any]] = []
    for idx, entry in enumerate(value):
        if isinstance(entry, dict):
            corpus = str(entry.get("corpus") or "").strip()
            if not corpus:
                raise ParamValidationError(
                    ResponseMessage.PARAM_FAIL,
                    param_name=f"corpus_list[{idx}].corpus",
                    detail="不能为空",
                )
            items.append({"corpus": corpus})
            continue

        corpus = str(entry or "").strip()
        if not corpus:
            raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=f"corpus_list[{idx}]", detail="不能为空")
        items.append({"corpus": corpus})

    return items


def _validate_llm_service(llm_service: Any) -> Dict[str, Any]:
    if not llm_service or not isinstance(llm_service, dict):
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL, param_name="llm_service", detail="必须是对象类型且不能为空"
        )

    for field in ("base_url", "api_key", "model_name"):
        if not str(llm_service.get(field) or "").strip():
            raise ParamValidationError(ResponseMessage.PARAM_FAIL, param_name=f"llm_service.{field}", detail="不能为空")
    return llm_service


def _validate(inputs: Dict[str, Any]) -> Dict[str, Any]:
    corpus_list = _validate_corpus_list(inputs.get("corpus_list"))
    sys_prompt = _as_optional_string(inputs.get("sys_prompt")) or DEFAULT_SYS_PROMPT
    usr_prompt = _as_optional_string(inputs.get("usr_prompt")) or DEFAULT_USR_PROMPT
    raw_words_per_qa = inputs.get("words_per_qa")
    words_per_qa = 500 if raw_words_per_qa is None else _validate_positive_integer(raw_words_per_qa, "words_per_qa")
    llm_service = _validate_llm_service(inputs.get("llm_service"))

    if "{{content}}" not in usr_prompt:
        raise ParamValidationError(
            ResponseMessage.PARAM_FAIL,
            param_name="usr_prompt",
            detail="必须包含占位符 {{content}}",
        )

    return {
        "corpus_list": corpus_list,
        "sys_prompt": sys_prompt,
        "usr_prompt": usr_prompt,
        "words_per_qa": words_per_qa,
        "llm_service": llm_service,
    }


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """算子统一入口函数。"""
    resp = ResMsg(data={})

    try:
        validated_inputs = _validate(inputs)
        logger.info(
            "faq_generator 开始执行: "
            f"corpus_count={len(validated_inputs['corpus_list'])}, words_per_qa={validated_inputs['words_per_qa']}"
        )

        data = generate_faq(**validated_inputs)
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=data)
        return resp.data

    except ParamValidationError as exc:
        logger.warning(f"faq_generator 参数校验失败: {exc}")
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {exc}", data={})
        return resp.data

    except LLMServiceError as exc:
        logger.error(f"faq_generator 大模型调用失败: {exc}")
        resp.update(code=ResponseCode.LLM_SERVICE_ERROR, msg=f"{ResponseMessage.LLM_SERVICE_ERROR}: {exc}", data={})
        return resp.data

    except ResultParseError as exc:
        logger.error(f"faq_generator 结果解析失败: {exc}")
        resp.update(code=ResponseCode.RESULT_PARSE_ERROR, msg=f"{ResponseMessage.RESULT_PARSE_ERROR}: {exc}", data={})
        return resp.data

    except EmptyResultError as exc:
        logger.warning(f"faq_generator 结果为空: {exc}")
        resp.update(code=ResponseCode.EMPTY_RESULT_ERROR, msg=f"{ResponseMessage.EMPTY_RESULT_ERROR}: {exc}", data={})
        return resp.data

    except FAQGeneratorError as exc:
        logger.error(f"faq_generator 业务处理失败: {exc}")
        resp.update(code=exc.code, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data

    except Exception as exc:
        logger.exception("faq_generator 发生未知异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {exc}", data={})
        return resp.data


if __name__ == "__main__":
    corpus_demo_1 = (
        "太保保利盈A两全保险产品说明书|四、保险金额及保障责任 |4.2 保险责任 |在合同保险期间内，且合同有效的前提下，本公司按以下约定承担保险责任："
        "4.2.1 身故保险金或全残保险金 若被保险人因遭受意外伤害导致身故或全残，或在合同生效之日起90日后因意外伤害以外的原因导致身故或全残，"
        "本公司按以下两项中金额较大者给付身故保险金或全残保险金，合同终止：①投保人根据合同约定已支付的保险费总额乘以被保险人身故或确定全残时的到达年龄所对应的比例："
        "表 1-被保险人身故或确定全残时的到达年龄所对应的比例 ②被保险人身故或确定全残时合同的现金价值。 若被保险人在合同生效之日起90日内因意外伤害以外的原因导致身故或全残，"
        "本公司按投保人根据合同约定已支付的保险费总额给付身故保险金或全残保险金，合同终止。 4.2.2 民航交通意外身故保险金或民航交通意外全残保险金 "
        "若被保险人乘坐经营客运业务的民航班机，自进入航班班机的舱门时起至飞抵目的地走出舱门时止，遭受意外伤害，并自该意外伤害发生之日起180日内以该次意外伤害为直接原因导致身故或全残，"
        "本公司按身故保险金或全残保险金的2倍给付民航交通意外身故保险金或民航交通意外全残保险金，合同终止。 4.2.3 满期保险金 若被保险人生存至保险期间届满，"
        "本公司按基本保险金额给付满期保险金，合同终止。 在任何情况下，身故保险金、全残保险金、民航交通意外身故保险金、民航交通意外全残保险金和满期保险金中，"
        "任意两项或数项不可兼得，即若本公司给付其中任何一项保险金，则其他保险金不再给付。"
    )
    corpus_demo_2 = (
        "太保保利盈A两全保险产品说明书|五、重要提示与说明|5.1 释义与说明|在合同条款中，“保险期间”指自合同生效之日起至保险期间届满之日24时止。"
        "“到达年龄”指被保险人在身故或确定全残时的周岁年龄。“现金价值”指合同约定的现价金额。"
        "若涉及保险费支付、保险责任触发或免责条款等内容，应以合同约定为准。"
        "如需办理保单服务，可通过官方渠道提交申请并按要求提供必要资料。"
    )

    demo_inputs = {
        "corpus_list": [
            {"corpus": corpus_demo_1},
            {"corpus": corpus_demo_2},
        ],
        "sys_prompt": DEFAULT_SYS_PROMPT,
        "usr_prompt": DEFAULT_USR_PROMPT,
        "words_per_qa": 500,
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        },
    }

    print(json.dumps(run(demo_inputs), ensure_ascii=False, indent=2))
