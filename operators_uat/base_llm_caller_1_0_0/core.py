import json
import requests
from log import logger
from typing import Any, List, Dict, Optional

class ParamValidationError(ValueError):
    pass

class LLMServiceError(Exception):
    pass


def _validate_llm_params(params: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(params, dict):
        raise ParamValidationError("params 必须是对象")
    
    temperature = params.get("temperature", 0.7)
    max_tokens = params.get("max_tokens", 2048)
    top_p = params.get("top_p", 0.9)
    top_k = params.get("top_k", 50)         
    frequency_penalty = params.get("frequency_penalty", 0.0)
    presence_penalty = params.get("presence_penalty", 0.0)

    if not isinstance(temperature, (int, float)) or not (0 <= temperature <= 2):
        raise ParamValidationError("temperature 必须是 0-2 之间的数值")
    if not isinstance(max_tokens, int) or not (1 <= max_tokens <= 32768):
        raise ParamValidationError("max_tokens 必须是 1-32768 的整数")
    if not isinstance(top_p, (int, float)) or not (0 < top_p <= 1):
        raise ParamValidationError("top_p 必须大于 0 且小于等于 1")
    if not isinstance(top_k, int) or not (1 <= top_k <= 100):
        raise ParamValidationError("top_k 必须是 1-100 的整数")
    if not isinstance(frequency_penalty, (int, float)) or not (-2 <= frequency_penalty <= 2):
        raise ParamValidationError("frequency_penalty 必须是 -2 到 2 之间的数值")
    if not isinstance(presence_penalty, (int, float)) or not (-2 <= presence_penalty <= 2):
        raise ParamValidationError("presence_penalty 必须是 -2 到 2 之间的数值")

    return {
        "temperature": temperature,
        "max_tokens": max_tokens,
        "top_p": top_p,
        "top_k": top_k,
        "frequency_penalty": frequency_penalty,
        "presence_penalty": presence_penalty
    }


def _build_messages(system_prompt: str, history_messages: List[Dict[str, Any]],) -> List[Dict]:
    """
    构造请求大模型的 messages 列表。
    """
    messages = []

    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})

    for msg in history_messages:
        role = msg.get("role")
        content = msg.get("content")
        if role and content:
            messages.append({"role": role, "content": content})

    return messages

def call_model_service(
    llm_service: Dict[str, Any], 
    messages: List[Dict[str, Any]],
    system_prompt: str = "", 
    params: Optional[Dict[str, Any]] = None
)-> Dict[str, str]:

    try:
        base = llm_service.get("base_url")
        api_key = llm_service.get("api_key")
        model = llm_service.get("model_name") or llm.get("model")
        if not base or not api_key or not model:
            raise ParamValidationError("缺少 llm_service 配置项(base_url、api_key、model_name)")

        url = base.rstrip("/")

        final_messages = _build_messages(system_prompt, messages)

        payload = {
            "model": model,
            "messages": final_messages
        }

        validate_params = _validate_llm_params(params)

        payload.update(params)

        logger.info(f"LLM request ===> url: {url}, payload: {payload}")

        r = requests.post(
            url,
            headers={
                "Authorization": api_key,
                "Host": "msmp-llm.spdbbiz.com",
                "Content-Type":"application/json"
            },
            json=payload,
            timeout=60
        )
        if r.status_code != 200:
            raise LLMServiceError("LLM 服务请求失败")
        
        data = r.json()

        r_content = data["choices"][0]["message"]["content"]

        return {"response": r_content}
    
    except requests.exceptions.RequestException as e:
        raise LLMServiceError(f"请求大模型服务失败: {str(e)}") from e
    except json.JSONDecodeError as e:
        raise LLMServiceError(f"响应解析失败: {str(e)}") from e



