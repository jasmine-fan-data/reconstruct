import requests
from .log import logger


def request_llm(llm, messages, stream=False, temperature=None, extra=None):
    base = llm.get("base_url")
    api_key = llm.get("api_key")
    model = llm.get("model_name") or llm.get("model")
    if not base or not api_key or not model:
        raise ValueError("缺少 llm_service 配置项（base_url、api_key、model_name）")

    url = base.rstrip("/") + "/chat/completions"

    payload = {
        "model": model,
        "messages": messages,
        "stream": stream
    }
    if temperature is not None:
        payload["temperature"] = temperature
    if extra:
        payload.update(extra)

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
    return r.json()


def _call_llm(llm_service, system_prompt, user_content):
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ]
    try:
        r = request_llm(llm_service, messages)
        return r["choices"][0]["message"]["content"]
    except Exception as e:
        logger.exception("_call_llm failed")
        raise e
