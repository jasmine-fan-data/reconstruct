import requests
from log import logger


def request_llm(llm, messages, stream=False, temperature=None, extra=None):
    try:
        base = llm.get("base_url")
        if not base:
            logger.error("llm_service.base_url missing")
            raise Exception("llm_service.base_url missing")

        url = base.rstrip("/") + "/chat/completions"

        payload = {
            "model": llm.get("model_name") or llm.get("model"),
            "messages": messages,
            "stream": stream
        }

        if temperature is not None:
            payload["temperature"] = temperature

        if extra:
            payload.update(extra)

        logger.info(f"LLM request url={url}, payload={payload}")

        r = requests.post(
            url,
            headers={
                "Authorization": "Bearer " + llm["api_key"],
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=60
        )

        if r.status_code != 200:
            logger.error(f"LLM request failed: status={r.status_code}, body={r.text}")
            raise Exception(r.text)

        logger.info("LLM request success")
        return r.json()

    except Exception as e:
        logger.exception("Error occurred in answer_aggregator")
        raise e


def _call_llm(llm_service, system_prompt, user_content):
    msgs = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ]
    try:
        r = request_llm(llm_service, msgs)
        return r["choices"][0]["message"]["content"]
    except Exception as e:
        logger.exception("_call_llm failed")
        raise e
