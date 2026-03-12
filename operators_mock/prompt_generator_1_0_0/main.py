# -*- coding: utf-8 -*-

import json
from typing import Dict, Any

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import call_llm_for_prompt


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
        # 解析入参
        input_prompt = inputs.get("input_prompt", "").strip()
        generate_type = inputs.get("generate_type", "").strip()
        llm_service = inputs.get("llm_service") or {}
        exta_info = inputs.get("exta_info", "").strip()

        # 基本参数校验
        if not input_prompt:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg="参数校验失败：input_prompt不能为空",
                data={}
            )
            return resp.data
        if not generate_type or generate_type not in ["generate", "optimize"]:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg="参数校验失败：generate_type必须为generate或optimize",
                data={}
            )
            return resp.data
        if not llm_service or not all([llm_service.get("base_url"), llm_service.get("api_key"), llm_service.get("model_name")]):
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg="参数校验失败：llm_service需包含base_url、api_key、model_name",
                data={}
            )
            return resp.data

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
        "generate_type": "optimize",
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