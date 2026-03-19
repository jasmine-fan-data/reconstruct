import json
from log import logger
from core import call_model_service, ParamValidationError, LLMServiceError
from response import ResponseCode, ResponseMessage


def _build_message(base_message: str, detail: str = "") -> str:
    detail = (detail or "").strip()
    return f"{base_message}: {detail}" if detail else base_message


def run(inputs):
    """
    模型服务调用算子入口函数。
    从 inputs 字典中提取参数，调用模型服务并返回标准格式的响应。
    """
    try:
        if not isinstance(inputs, dict):
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": f"{ResponseMessage.PARAM_FAIL}：inputs 必须是对象",
                "data": {}
            }

        messages = inputs.get("messages") or []
        llm_service = inputs.get("llm_service") or {}
        system_prompt = inputs.get('system_prompt', '')
        params = inputs.get('params') or {}

        if not messages or not llm_service:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": f"{ResponseMessage.PARAM_FAIL}:messages、llm_service为必填项",
                "data": {}
            }

        result = call_model_service(llm_service, messages, system_prompt, params)
            
        # 成功返回
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": result
        }

    except ParamValidationError as e:
        return {
            "code": ResponseCode.PARAM_FAIL,
            "msg": _build_message(ResponseMessage.PARAM_FAIL, str(e)),
            "data": {}
        }

    except LLMServiceError as e:
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": _build_message(ResponseMessage.BUSINESS_FAIL, str(e)),
            "data": {}
        }

    except Exception as e:
        logger.exception("run() 函数执行异常")
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": ResponseMessage.BUSINESS_FAIL,
            "data": {}
        }

if __name__ == '__main__':
    demo_input = {
        "messages": [
            {"role": "user", "content": "什么是机器学习？"},
            {"role": "assistant", "content": "机器学习是人工智能的一个分支，它使计算机能够从数据中学习并做出决策或预测，而无需明确编程。"},
            {"role": "user", "content": "它有哪些主要类型？"}
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "system_prompt": "你是一位耐心且专业的AI导师，用通俗易懂的语言解释复杂概念。",
        "params": {
            "temperature": 0.7,
            "top_p": 0.9,
            "top_k": 150,
            "max_tokens": 1024,
            "frequency_penalty": 0,
            "presence_penalty" : 0
        }
    }
    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))
