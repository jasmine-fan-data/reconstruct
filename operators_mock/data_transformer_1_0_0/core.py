# -*- coding: utf-8 -*-
"""
Data transformer core logic.

Supports format conversion (str/JSON/XML/CSV), encoding conversion
(Base64/URL), and LLM-based freeform transformation.
"""

import base64
import csv
import io
import json
import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, List
from urllib.parse import quote, unquote

import requests

LLM_TRANSFORM_TYPE = "llm_transform"

SUPPORTED_TRANSFORM_TYPES = frozenset(
    {
        "str_to_json",
        "json_to_str",
        "json_to_xml",
        "xml_to_json",
        "json_to_csv",
        "csv_to_json",
        "base64_encode",
        "base64_decode",
        "url_encode",
        "url_decode",
    }
)


class LLMServiceError(Exception):
    """Raised when the LLM service call fails."""


def _str_to_json(input_data: str, config: Dict[str, Any]) -> str:
    data = json.loads(input_data)
    indent = config.get("indent", None)
    if indent is not None and not isinstance(indent, int):
        indent = 2
    ensure_ascii = config.get("ensure_ascii", False)
    sort_keys = config.get("sort_keys", False)
    return json.dumps(data, ensure_ascii=ensure_ascii, sort_keys=sort_keys, indent=indent)


def _json_to_str(input_data: str, config: Dict[str, Any]) -> str:
    obj = json.loads(input_data)
    indent = config.get("indent", 2)
    ensure_ascii = config.get("ensure_ascii", False)
    sort_keys = config.get("sort_keys", False)
    return json.dumps(obj, ensure_ascii=ensure_ascii, sort_keys=sort_keys, indent=indent)


def _dict_to_xml_element(parent: ET.Element, key: str, value: Any, item_element: str) -> None:
    if isinstance(value, dict):
        child = ET.SubElement(parent, key)
        for child_key, child_value in value.items():
            _dict_to_xml_element(child, child_key, child_value, item_element)
    elif isinstance(value, list):
        child = ET.SubElement(parent, key)
        for item in value:
            _dict_to_xml_element(child, item_element, item, item_element)
    elif value is not None:
        elem = ET.SubElement(parent, key)
        elem.text = str(value)
    else:
        ET.SubElement(parent, key)


def _json_to_xml(input_data: str, config: Dict[str, Any]) -> str:
    data = json.loads(input_data)
    root_element = config.get("root_element", "root")
    item_element = config.get("item_element", "item")

    root = ET.Element(root_element)
    if isinstance(data, dict):
        for key, value in data.items():
            _dict_to_xml_element(root, key, value, item_element)
    elif isinstance(data, list):
        for item in data:
            _dict_to_xml_element(root, item_element, item, item_element)
    else:
        root.text = str(data)

    return ET.tostring(root, encoding="unicode", method="xml")


def _xml_to_json_simple(elem: ET.Element) -> Any:
    if len(elem) == 0:
        return (elem.text or "").strip()

    result: Dict[str, Any] = {}
    for child in elem:
        if not isinstance(child.tag, str) or child.tag.startswith("{"):
            continue
        tag = re.sub(r"^{[^}]+}", "", child.tag) or "item"
        value = _xml_to_json_simple(child)
        if tag in result:
            if not isinstance(result[tag], list):
                result[tag] = [result[tag]]
            result[tag].append(value)
        else:
            result[tag] = value
    return result


def _xml_to_json(input_data: str, config: Dict[str, Any]) -> str:
    root = ET.fromstring(input_data)
    obj = _xml_to_json_simple(root)
    indent = config.get("indent", 2)
    ensure_ascii = config.get("ensure_ascii", False)
    return json.dumps(obj, ensure_ascii=ensure_ascii, indent=indent)


def _json_to_csv(input_data: str, config: Dict[str, Any]) -> str:
    data = json.loads(input_data)
    if not isinstance(data, list):
        data = [data]
    if not data:
        return ""

    delimiter = config.get("delimiter", ",")
    include_header = config.get("include_header", True)
    fields = config.get("fields")
    if not fields:
        fields = []
        for row in data:
            if isinstance(row, dict):
                for key in row:
                    if key not in fields:
                        fields.append(key)

    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=fields, delimiter=delimiter, extrasaction="ignore")
    if include_header:
        writer.writeheader()
    for row in data:
        if isinstance(row, dict):
            writer.writerow(row)
        else:
            writer.writerow({fields[0]: row} if fields else {})
    return out.getvalue().rstrip("\r\n")


def _csv_to_json(input_data: str, config: Dict[str, Any]) -> str:
    delimiter = config.get("delimiter", ",")
    has_header = config.get("has_header", True)
    reader = csv.reader(io.StringIO(input_data), delimiter=delimiter)
    rows = list(reader)
    if not rows:
        return "[]"
    if has_header:
        headers = rows[0]
        data = [dict(zip(headers, row)) for row in rows[1:]]
    else:
        data = [row for row in rows]
    indent = config.get("indent", 2)
    return json.dumps(data, ensure_ascii=False, indent=indent)


def _base64_encode(input_data: str, config: Dict[str, Any]) -> str:
    encoding = config.get("encoding", "utf-8")
    return base64.b64encode(input_data.encode(encoding)).decode("ascii")


def _base64_decode(input_data: str, config: Dict[str, Any]) -> str:
    encoding = config.get("encoding", "utf-8")
    return base64.b64decode(input_data).decode(encoding)


def _url_encode(input_data: str, config: Dict[str, Any]) -> str:
    encoding = config.get("encoding", "utf-8")
    safe = config.get("safe", "")
    return quote(input_data, safe=safe, encoding=encoding)


def _url_decode(input_data: str, config: Dict[str, Any]) -> str:
    encoding = config.get("encoding", "utf-8")
    return unquote(input_data, encoding=encoding)


def _build_chat_completion_url(base_url: str) -> str:
    base = base_url.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def _extract_content_from_openai_response(resp_json: Dict[str, Any]) -> str:
    try:
        choices = resp_json.get("choices") or []
        message = choices[0].get("message") or {}
        content = message.get("content")
    except (IndexError, AttributeError):
        content = None

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        chunks: List[str] = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                text = item.get("text")
                if isinstance(text, str):
                    chunks.append(text)
            elif isinstance(item, str):
                chunks.append(item)
        return "".join(chunks).strip()

    return ""


def llm_transform(
    input_data: str,
    custom_prompt: str,
    llm_service: Dict[str, Any],
    config: Dict[str, Any] | None = None,
) -> str:
    cfg = config or {}
    timeout_seconds = cfg.get("llm_timeout_seconds", 30)
    if not isinstance(timeout_seconds, (int, float)) or timeout_seconds <= 0:
        timeout_seconds = 30

    retry_times = cfg.get("llm_retry_times", 3)
    if not isinstance(retry_times, int) or retry_times <= 0:
        retry_times = 3

    base_url = str(llm_service.get("base_url") or "").strip()
    api_key = str(llm_service.get("api_key") or "").strip()
    model_name = str(llm_service.get("model_name") or llm_service.get("model") or "").strip()
    if not base_url or not api_key or not model_name:
        raise ValueError("Missing llm_service config: base_url, api_key, model_name")

    system_prompt = (
        "You are a data transformation assistant. Follow the user's instructions exactly. "
        "Return only the transformed result, with no explanation or markdown."
    )

    prompt_text = custom_prompt.strip() if isinstance(custom_prompt, str) else ""
    if not prompt_text:
        prompt_text = "Transform the input into a clear, readable, structured result without changing the core meaning."

    user_content = (
        "[Custom Prompt]\n"
        f"{prompt_text}\n\n"
        "[Transform Config]\n"
        f"{json.dumps(cfg, ensure_ascii=False)}\n\n"
        "[Input]\n"
        f"{input_data}"
    )

    payload = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        "temperature": 0.1,
        "stream": False,
    }

    last_error: Exception | None = None
    url = _build_chat_completion_url(base_url)
    for attempt in range(1, retry_times + 1):
        try:
            response = requests.post(
                url,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload,
                timeout=timeout_seconds,
            )
            response.raise_for_status()
            try:
                resp_json = response.json()
            except Exception as exc:
                last_error = LLMServiceError(f"LLM response not JSON on attempt {attempt}/{retry_times}: {exc}")
                if attempt == retry_times:
                    raise last_error
                continue
            break
        except Exception as exc:
            last_error = LLMServiceError(f"LLM call failed on attempt {attempt}/{retry_times}: {exc}")
            if attempt == retry_times:
                raise last_error
            continue

    content = _extract_content_from_openai_response(resp_json)
    if not content:
        raise LLMServiceError("LLM returned empty content")
    return content


_DISPATCHER = {
    "str_to_json": _str_to_json,
    "json_to_str": _json_to_str,
    "json_to_xml": _json_to_xml,
    "xml_to_json": _xml_to_json,
    "json_to_csv": _json_to_csv,
    "csv_to_json": _csv_to_json,
    "base64_encode": _base64_encode,
    "base64_decode": _base64_decode,
    "url_encode": _url_encode,
    "url_decode": _url_decode,
}


def transform(input_data: str, transform_type: str, config: Dict[str, Any] | None = None) -> str:
    if transform_type not in SUPPORTED_TRANSFORM_TYPES:
        raise ValueError(f"Unsupported transform_type: {transform_type}, supported: {sorted(SUPPORTED_TRANSFORM_TYPES)}")
    return _DISPATCHER[transform_type](input_data, config or {})
