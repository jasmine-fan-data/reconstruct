import requests
from log import logger


def call_model_service(llm, messages, system_prompt=None, params=None):
    try:
        base = llm.get("base_url")
        api_key = llm.get("api_key")
        model = llm.get("model_name") or llm.get("model")
        if not base or not api_key or not model:
            raise ValueError("缺少 llm_service 配置项（base_url、api_key、model_name）")

        url = base.rstrip("/")

        # 构建 messages 列表（将 system_prompt 插入最前）
        final_messages = []
        if system_prompt:
            final_messages.append({"role": "system", "content": system_prompt})

        final_messages.extend(messages)

        payload = {
            "model": model,
            "messages": final_messages,
        }

        if params:
            payload.update(params)

        logger.info(f"LLM request ===> url: {url}, payload: {payload}")

        r = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=60
        )
        if r.status_code != 200:
            logger.error(f"LLM request failed: {r.text}")
            raise RuntimeError(r.text)
        
        data = r.json()

        return data["choices"][0]["message"]["content"]
    
    except Exception as e:
        logger.exception("call_model_service_failed")
        raise e



