from typing import Any, Dict
import httpx
from loguru import logger
from app.config import get_settings

settings = get_settings()


async def post_json(
    url: str,
    json_data: Dict[str, Any],
    timeout: float | None = None,
    retry: int | None = None,
) -> Dict[str, Any]:
    timeout = timeout or float(settings.operator_http_timeout)
    max_retry = retry if retry is not None else settings.operator_http_retry

    last_exc: Exception | None = None
    for attempt in range(max_retry + 1):
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(url, json=json_data)
                resp.raise_for_status()
                return resp.json()
        except Exception as e:
            last_exc = e
            logger.warning(
                "operator http call failed, attempt=%s, url=%s, err=%r",
                attempt,
                url,
                e,
            )
            if attempt == max_retry:
                raise
    if last_exc:
        raise last_exc
    return {}
