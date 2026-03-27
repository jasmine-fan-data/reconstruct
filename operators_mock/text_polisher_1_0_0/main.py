# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List, Tuple, Optional

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage

# 假设 core.py 中提供了处理文本润色的核心 LLM 调用逻辑
from core import call_llm_for_polish

# 允许的消息角色
_ALLOWED_MESSAGE_ROLES = {"system", "user", "assistant"}


def _validate(inputs: dict) -> Tuple[Optional[dict], Optional[str]]:
    """统一校验入口参数，并返回归一化后的结果。

    Args:
        inputs: 算子输入参数

    Returns:
        (validated_data, error): 校验通过返回归一化后的数据和None，否则返回None和错误信息
    """

    # 1. 校验 messages 参数（可选）
    messages_raw = inputs.get("messages")
    messages: List[Dict[str, str]] = []

    if messages_raw is not None:
        if not isinstance(messages_raw, list):
            return None, "messages 必须为数组"

        for index, msg in enumerate(messages_raw):
            if not isinstance(msg, dict):
                return None, f"messages[{index}] 必须为对象"

            role = msg.get("role")
            content = msg.get("content")

            if role is None or content is None:
                return None, f"messages[{index}] 需包含 role 与 content 字段"

            if not isinstance(role, str) or role not in _ALLOWED_MESSAGE_ROLES:
                return None, f"messages[{index}].role 必须为 system/user/assistant 之一"

            if not isinstance(content, str) or not content.strip():
                return None, f"messages[{index}].content 必须为非空字符串"

            messages.append({"role": role, "content": content.strip()})

    # 2. 校验 llm_service 参数（必填）
    llm_service_raw = inputs.get("llm_service")
    if not isinstance(llm_service_raw, dict):
        return None, "llm_service 必须为对象"

    base_url = llm_service_raw.get("base_url")
    api_key = llm_service_raw.get("api_key")
    model_name = llm_service_raw.get("model_name") or llm_service_raw.get("model")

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

    # 3. 校验 polish_prompt 参数（可选）
    polish_prompt_raw = inputs.get("polish_prompt", "")
    if polish_prompt_raw is not None and not isinstance(polish_prompt_raw, str):
        return None, "polish_prompt 必须为字符串"

    polish_prompt = polish_prompt_raw.strip() if isinstance(polish_prompt_raw, str) else ""

    return {
        "messages": messages,
        "llm_service": llm_service,
        "polish_prompt": polish_prompt,
    }, None


def run(inputs: Dict[str, Any]):
    """
    文本润色算子对外统一入口（仅支持非流式）。

    - 入参：
      - polish_prompt: 润色提示词
      - llm_service: LLM 调用配置
      - messages: 历史会话（可选）

    - 返回格式：
      {
        "code": 200,
        "msg": "请求成功",
        "data": {
          "polished_text": "该方案总体具备可行性，但部分细节仍有待进一步明确与完善。"
        }
      }
    """
    resp = ResMsg()
    default_data = {}

    try:
        # 参数校验
        validated, err = _validate(inputs)
        if err:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"{ResponseMessage.PARAM_FAIL}: {err}",
                data=default_data
            )
            return resp.data

        messages = validated["messages"]
        llm_service = validated["llm_service"]
        polish_prompt = validated["polish_prompt"]

        # 仅非流式调用大模型
        r = call_llm_for_polish(
            llm_cfg=llm_service,
            polish_prompt=polish_prompt,
            messages=messages
        )

        # 解析 core 返回的数据
        # 兼容 core 返回纯字符串 或者 返回 {"polished_text": "..."} 字典
        final_data = {}
        if isinstance(r, str):
            final_data = {"polished_text": r.strip()}
        elif isinstance(r, dict) and "polished_text" in r:
            final_data = r
        else:
            logger.error(f"LLM 返回了未知类型或缺失关键字段: {r}，无法解析")
            resp.update(
                code=ResponseCode.BUSINESS_FAIL,
                msg=ResponseMessage.BUSINESS_FAIL,
                data=default_data
            )
            return resp.data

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
            data=default_data
        )
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "messages": [
            { "role": "user", "content": "帮我把这段工作反馈写得更正式、商务一点。" },
            { "role": "assistant", "content": "没问题，请发送您需要润色的文本内容。" },
            { "role": "user", "content": "这个方案还行，就是有些细节没讲清楚，还需要再改改。" }
        ],
        "polish_prompt": """你是一个专业的文本润色助手，为银行科技人员提供文本优化服务。

请根据文本类型自动识别并优化：
- 工作汇报：突出成果、量化数据、逻辑清晰
- 技术文档：表述准确、结构完整、术语规范
- 沟通协调：语气得体、重点明确、礼貌专业
- 问题处理：事实准确、责任清晰、解决方案明确
- 会议纪要：要点突出、决议清晰、责任到人
- 代码注释：简洁明了、逻辑清晰、便于维护
- 知识分享：深入浅出、实例丰富、易于理解
- 需求描述：业务清晰、功能完整、边界明确

优化原则：
1. 保持原意不变，仅优化表达方式
2. 使用专业、规范的术语
3. 保持逻辑清晰、结构合理
4. 根据场景调整语气（正式/简洁/友好等）

直接输出润色后的结果，不要添加解释说明。""",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        }
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))