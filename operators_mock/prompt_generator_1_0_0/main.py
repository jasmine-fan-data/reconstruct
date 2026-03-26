# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, Tuple, Optional

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import call_llm_for_prompt

# 允许的生成类型
_ALLOWED_GENERATE_TYPES = {"generate", "optimize"}


def _validate(inputs: dict) -> Tuple[Optional[dict], Optional[str]]:
    """统一校验入口参数，并返回归一化后的结果。

    Args:
        inputs: 算子输入参数

    Returns:
        (validated_data, error): 校验通过返回归一化后的数据和None，否则返回None和错误信息
    """
    # 1. 校验 input_prompt 参数
    input_prompt_raw = inputs.get("input_prompt")
    if not isinstance(input_prompt_raw, str):
        return None, "input_prompt 必须为字符串"

    input_prompt = input_prompt_raw.strip()
    if not input_prompt:
        return None, "input_prompt 不能为空"

    # 2. 校验 generate_type 参数
    generate_type_raw = inputs.get("generate_type")
    if not isinstance(generate_type_raw, str):
        return None, "generate_type 必须为字符串"

    generate_type = generate_type_raw.strip()
    if not generate_type or generate_type not in _ALLOWED_GENERATE_TYPES:
        return None, "generate_type 必须为 'generate' 或 'optimize'"

    # 3. 校验 llm_service 参数
    llm_service_raw = inputs.get("llm_service")
    if not isinstance(llm_service_raw, dict):
        return None, "llm_service 必须为对象"

    base_url = llm_service_raw.get("base_url")
    api_key = llm_service_raw.get("api_key")
    model_name = llm_service_raw.get("model_name")

    if not isinstance(base_url, str) or not base_url.strip():
        return None, "llm_service.base_url 必须为非空字符串"

    if not isinstance(api_key, str) or not api_key.strip():
        return None, "llm_service.api_key 必须为非空字符串"

    if not isinstance(model_name, str) or not model_name.strip():
        return None, "llm_service.model_name 必须为非空字符串"

    llm_service = dict(llm_service_raw)
    llm_service["base_url"] = base_url.strip()
    llm_service["api_key"] = api_key.strip()
    llm_service["model_name"] = model_name.strip()

    # 4. 校验 exta_info 参数（可选）
    exta_info_raw = inputs.get("exta_info", "")
    if exta_info_raw is not None and not isinstance(exta_info_raw, str):
        return None, "exta_info 必须为字符串"

    exta_info = exta_info_raw.strip() if isinstance(exta_info_raw, str) else ""

    return {
        "input_prompt": input_prompt,
        "generate_type": generate_type,
        "llm_service": llm_service,
        "exta_info": exta_info,
    }, None


def run(inputs: Dict[str, Any]):
    """
    Prompt生成算子对外统一入口（仅支持非流式）。

    - 入参：
      - input_prompt: 原始任务描述/待优化提示词
      - generate_type: 任务类型（generate/optimize）
      - llm_service: LLM调用配置
      - exta_info: 补充信息（可选）

    - 返回格式：
      {
        "code": 200,
        "msg": "请求成功",
        "data": {
          "generate_prompt": "生成/优化后的Prompt内容"
        }
      }
    """
    resp = ResMsg()
    try:
        # 统一参数校验
        validated_data, error = _validate(inputs)
        if error:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"参数校验失败：{error}",
                data={}
            )
            return resp.data

        # 提取校验后的参数
        input_prompt = validated_data["input_prompt"]
        generate_type = validated_data["generate_type"]
        llm_service = validated_data["llm_service"]
        exta_info = validated_data["exta_info"]

        # 调用核心逻辑
        r = call_llm_for_prompt(
            llm_cfg=llm_service,
            input_prompt=input_prompt,
            generate_type=generate_type,
            exta_info=exta_info
        )

        # 解析返回结果
        final_data = {}
        if isinstance(r, dict) and "generate_prompt" in r:
            final_data = r
        elif isinstance(r, str):
            final_data = {"generate_prompt": r.strip()}
        else:
            logger.error(f"LLM返回了未知类型或缺失关键字段: {r}，无法解析")
            resp.update(
                code=ResponseCode.BUSINESS_FAIL,
                msg=ResponseMessage.BUSINESS_FAIL,
                data={}
            )
            return resp.data

        # 组装成功响应
        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data=final_data
        )
        return resp.data

    except Exception:
        logger.exception("run() 内发生业务异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={}
        )
        return resp.data


if __name__ == "__main__":
    # 测试生成场景
    demo_input_generate = {
        "input_prompt": "写一个银行智能客服的prompt，能解答信用卡相关的常规问题。",
        "generate_type": "generate",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        },
        "exta_info": "要求语气要温柔"
    }
    result_generate = run(demo_input_generate)
    print("=== 生成Prompt结果 ===")
    print(json.dumps(result_generate, ensure_ascii=False, indent=2))

    # 测试优化场景
    demo_input_optimize = {
        "input_prompt": "你是银行客服，解答信用卡问题",
        "generate_type": "generate",#"optimize"
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        },
        "exta_info": "要求语气专业且有耐心"
    }
    result_optimize = run(demo_input_optimize)
    print("\n=== 优化Prompt结果 ===")
    print(json.dumps(result_optimize, ensure_ascii=False, indent=2))