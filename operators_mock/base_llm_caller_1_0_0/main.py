import json
from log import logger
from core import call_model_service
from response import ResponseCode, ResponseMessage


def run(inputs):
    """
    模型服务调用算子入口函数。
    从 inputs 字典中提取参数，调用模型服务并返回标准格式的响应。
    """
    try:
        # ========== 使用 get 方法提取所有参数，设置默认值 ==========
        messages = inputs.get("messages") or []
        llm_service = inputs.get("llm_service") or {}
        systen_prompt = inputs.get('system_prompt')
        params = inputs.get('params') or {}

        # ========== 必填字段校验 ==========
        if not messages or not llm_service:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": None
            }

        # ========== 调用核心逻辑 ==========
       
        result = call_model_service(llm_service, messages, systen_prompt, params)
            
        # 成功返回
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": result
        }
                
    except Exception as e:
        # 记录异常堆栈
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
            "top_k": 50,
            "max_tokens": 500,
            "frequency_penalty": 0,
            "presence_penalty" : 0
        }
    }
    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))
