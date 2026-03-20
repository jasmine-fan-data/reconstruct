import csv
import json
import re
import time
from pathlib import Path

import jieba
import requests
from log import logger

_THINK_TAG_BLOCK_RE = re.compile(r"(?is)<think>[\s\S]*?</think>")
_DATA_DIR = Path(__file__).resolve().parent / "data"
_JIEBA_USER_DICT_PATH = _DATA_DIR / "jieba_user_dict.txt"
_SYNONYM_DICT_PATH = _DATA_DIR / "synonym_dict.csv"

_LLM_MAX_RETRIES = 3
_LLM_RETRY_INTERVAL_S = 1.0

_jieba_user_dict_loaded = False
_builtin_synonym_mapping: dict[str, list[str]] | None = None


def _ensure_jieba_user_dict_loaded() -> None:
    """加载 jieba 自定义词典（仅首次调用生效）。"""
    global _jieba_user_dict_loaded
    if _jieba_user_dict_loaded:
        return
    if _JIEBA_USER_DICT_PATH.exists():
        jieba.load_userdict(str(_JIEBA_USER_DICT_PATH))
    else:
        logger.warning(f"jieba 自定义词典不存在: {_JIEBA_USER_DICT_PATH}")
    _jieba_user_dict_loaded = True


def _load_builtin_synonym_mapping() -> dict[str, list[str]]:
    """从 CSV 加载内置同义词映射（首次调用后缓存）。"""
    global _builtin_synonym_mapping
    if _builtin_synonym_mapping is not None:
        return _builtin_synonym_mapping

    mapping: dict[str, list[str]] = {}
    if _SYNONYM_DICT_PATH.exists():
        with _SYNONYM_DICT_PATH.open("r", encoding="utf-8-sig", newline="") as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                default_term = str(row.get("default_term", "")).strip()
                synonym_term = str(row.get("synonym_term", "")).strip()
                if not default_term or not synonym_term or default_term == synonym_term:
                    continue
                synonyms = mapping.setdefault(default_term, [])
                if synonym_term not in synonyms:
                    synonyms.append(synonym_term)
    else:
        logger.warning(f"同义词词典不存在: {_SYNONYM_DICT_PATH}")

    _builtin_synonym_mapping = mapping
    return mapping


def strip_think_fence_blocks(text: str) -> str:
    """移除模型输出中 <think>...</think> 块（大小写不敏感，可多次出现），并去掉首尾空白。

    Args:
        text: 模型原始文本。

    Returns:
        str: 去掉推理围栏后的文本。
    """
    if not text:
        return text
    return _THINK_TAG_BLOCK_RE.sub("", text).strip()


def request_llm(
    llm: dict,
    messages: list[dict],
    stream: bool = False,
    temperature: float | None = None,
    extra: dict | None = None,
) -> dict:
    """调用 OpenAI 兼容 Chat Completions 接口，内置重试机制。

    Args:
        llm: LLM 服务配置，需包含 base_url、api_key、model_name。
        messages: 对话消息列表。
        stream: 是否流式。
        temperature: 采样温度。
        extra: 额外请求体字段。

    Returns:
        dict: 接口 JSON 响应。
    """
    base = llm.get("base_url")
    api_key = llm.get("api_key")
    model = llm.get("model_name") or llm.get("model")
    if not base or not api_key or not model:
        raise ValueError("缺少 llm_service 配置项（base_url、api_key、model_name）")

    url = base.rstrip("/")

    payload: dict = {
        "model": model,
        "messages": messages,
        "stream": stream,
    }
    if temperature is not None:
        payload["temperature"] = temperature
    if extra:
        payload.update(extra)

    logger.info(f"LLM request ===> url: {url}, model: {model}")
    logger.debug(f"LLM request payload: {payload}")

    last_err: Exception | None = None
    for attempt in range(1, _LLM_MAX_RETRIES + 1):
        try:
            r = requests.post(
                url,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=60,
            )
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}: {r.text}")
            return r.json()
        except Exception as e:
            last_err = e
            if attempt < _LLM_MAX_RETRIES:
                logger.warning(
                    f"LLM 请求失败 (第 {attempt}/{_LLM_MAX_RETRIES} 次), "
                    f"{_LLM_RETRY_INTERVAL_S}s 后重试: {e}"
                )
                time.sleep(_LLM_RETRY_INTERVAL_S)
            else:
                logger.error(f"LLM 请求失败 (已达最大重试次数 {_LLM_MAX_RETRIES}): {e}")

    assert last_err is not None
    raise last_err


def call_llm_messages(llm_service: dict, messages: list[dict]) -> str:
    """使用完整 messages 调用 LLM，返回助手回复文本。

    Args:
        llm_service: LLM 服务配置。
        messages: system / user / assistant 等组成的消息列表。

    Returns:
        str: 助手消息 content。
    """
    try:
        r = request_llm(llm_service, messages)
        choices = r.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ValueError(f"LLM 响应缺少有效的 choices 字段: {r}")
        content = choices[0].get("message", {}).get("content")
        if content is None:
            raise ValueError(f"LLM 响应缺少 message.content: {choices[0]}")
        if isinstance(content, str):
            return strip_think_fence_blocks(content)
        return content
    except Exception:
        logger.exception("call_llm_messages failed")
        raise


def parse_json_object_from_llm(text: str) -> dict:
    """从模型输出中解析 JSON 对象（可含 Markdown 代码块包裹）。

    Args:
        text: 模型原始输出。

    Returns:
        dict: 解析后的 JSON 对象。
    """
    s = text.strip()
    fence = re.match(r"^```(?:json)?\s*\r?\n", s, re.IGNORECASE)
    if fence:
        s = s[fence.end() :]
        s = re.sub(r"\r?\n```\s*$", "", s, flags=re.IGNORECASE).strip()
    return json.loads(s)


def slice_messages_by_rounds(messages: list[dict[str, str]], rewrite_rounds: int) -> list[dict[str, str]]:
    """按真实对话轮次从尾部截取消息。

    Args:
        messages: 完整对话消息列表。
        rewrite_rounds: 从末尾参与改写的用户发言轮次数。

    Returns:
        list: 截取后的消息子列表。
    """
    user_rounds = 0
    start_index = 0

    for index in range(len(messages) - 1, -1, -1):
        if messages[index]["role"] == "user":
            user_rounds += 1
            start_index = index
            if user_rounds >= rewrite_rounds:
                break

    return messages[start_index:]


def query_std(query: str, custom_synonyms: list[dict[str, str]] | None = None) -> str:
    """对重写后的查询做术语同义补充。

    基于 jieba 分词和同义词词典，将命中的默认词补充为"默认词（同义词）"格式。
    内置词典在首次调用时加载并缓存，custom_synonyms 每次动态合并。

    Args:
        query: 待处理的查询文本。
        custom_synonyms: 自定义同义词列表，每项含 default_term 和 synonym_term。

    Returns:
        str: 术语补充后的查询文本。
    """
    text = query.strip()
    if not text:
        return text

    _ensure_jieba_user_dict_loaded()

    builtin = _load_builtin_synonym_mapping()
    synonym_mapping: dict[str, list[str]] = {k: list(v) for k, v in builtin.items()}

    for item in custom_synonyms or []:
        default_term = item["default_term"]
        synonym_term = item["synonym_term"]
        if not default_term or not synonym_term or default_term == synonym_term:
            continue
        synonyms = synonym_mapping.setdefault(default_term, [])
        if synonym_term not in synonyms:
            synonyms.append(synonym_term)

    if not synonym_mapping:
        return text

    for default_term in synonym_mapping:
        jieba.add_word(default_term, freq=10000)

    words_list = list(jieba.cut(text))
    output_parts: list[str] = []
    for word in words_list:
        synonyms = synonym_mapping.get(word)
        if not synonyms:
            output_parts.append(word)
            continue

        expanded_word = f"{word}（{'、'.join(synonyms)}）"
        if expanded_word in text:
            output_parts.append(word)
        else:
            output_parts.append(expanded_word)

    return "".join(output_parts)
