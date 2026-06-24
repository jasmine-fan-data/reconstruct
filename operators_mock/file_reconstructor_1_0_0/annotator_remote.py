"""远端模型交互工具。

这个模块专门承载与远端 VL / LLM 服务交互相关的通用能力，
避免这些网络和页图处理细节混在主编排器里。

当前主要职责：
1. PDF 渲染为页图；
2. 组装 VL 请求消息；
3. 统一执行带重试的 HTTP 请求；
4. 清洗模型返回的 JSON；
5. 将 VL 页面结果标准化为主链可消费的结构。
"""

import base64
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable, Dict, List, Optional, Tuple, Union

import fitz
import requests
from tenacity import retry, stop_after_attempt, wait_exponential


def strip_code_fences(text: str) -> str:
    """去掉模型常见的 Markdown 代码块包装。"""
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*", "", text)
        text = re.sub(r"```$", "", text.strip())
    return text.strip()


def is_vl_page_payload(payload: object) -> bool:
    """判断 parsed payload 是否已经是 VL 页面结果格式。"""
    return (
        isinstance(payload, list)
        and bool(payload)
        and isinstance(payload[0], dict)
        and ("page_number" in payload[0] or "content_blocks" in payload[0] or "title_candidates" in payload[0])
    )


def render_pdf_pages(pdf_path: str, page_numbers: Optional[List[int]] = None) -> List[Dict[str, Union[int, str]]]:
    """把 PDF 每一页渲染成 base64 图片。

    主链不会直接把 PDF 发给远端模型，而是先在本地转成页图，
    再按页调用远端 VL。
    """
    pdf_doc = fitz.open(pdf_path)
    pages: List[Dict[str, Union[int, str]]] = []
    selected_indexes = None
    if page_numbers is not None:
        selected_indexes = {
            int(page_number) - 1
            for page_number in page_numbers
            if isinstance(page_number, int) and page_number > 0
        }
    try:
        for page_index in range(pdf_doc.page_count):
            if selected_indexes is not None and page_index not in selected_indexes:
                continue
            page = pdf_doc.load_page(page_index)
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            image_b64 = base64.b64encode(pix.tobytes("png")).decode("utf-8")
            pages.append({
                "page_number": page_index + 1,
                "image_url": f"data:image/png;base64,{image_b64}",
            })
    finally:
        pdf_doc.close()
    return pages


def get_pdf_page_count(pdf_path: str) -> int:
    """只读取 PDF 总页数，不渲染页面图片。"""
    pdf_doc = fitz.open(pdf_path)
    try:
        return int(pdf_doc.page_count)
    finally:
        pdf_doc.close()


def run_page_batch(
    pages: List[Dict[str, Union[int, str]]],
    max_concurrency: int,
    parse_page: Callable[
        [Dict[str, Union[int, str]]],
        Tuple[Dict[str, object], List[Dict[str, object]]],
    ],
) -> Tuple[List[Dict[str, object]], List[Dict[str, object]]]:
    """按并发上限执行单批页面任务，并按页码整理结果。"""
    results: List[Dict[str, object]] = []
    diagnostics: List[Dict[str, object]] = []
    if max_concurrency <= 1 or len(pages) <= 1:
        completed = [parse_page(page) for page in pages]
    else:
        with ThreadPoolExecutor(max_workers=min(max_concurrency, len(pages))) as executor:
            completed = [future.result() for future in as_completed(
                executor.submit(parse_page, page) for page in pages
            )]
    for result, page_diagnostics in completed:
        results.append(result)
        diagnostics.extend(page_diagnostics)
    results.sort(key=lambda item: int(item.get("page_number", 0) or 0))
    diagnostics.sort(key=lambda item: int(item.get("page_number", 0) or 0))
    return results, diagnostics


def build_vl_page_messages(prompt: str, image_url: str) -> List[Dict]:
    """组装 OpenAI 兼容的多模态 messages。"""
    return [
        {
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": image_url}},
                {"type": "text", "text": prompt},
            ],
        }
    ]


def post_json_once(endpoint: str, payload: Dict, headers: Dict, timeout: Optional[int]) -> requests.Response:
    """发送一次 JSON POST 请求，由调用方控制重试策略。"""
    response = requests.post(endpoint, headers=headers, json=payload, timeout=timeout)
    response.raise_for_status()
    return response


def is_retryable_request_error(error: Exception) -> bool:
    """判断模型请求失败后是否值得重试。"""
    if isinstance(error, requests.HTTPError):
        status_code = getattr(getattr(error, "response", None), "status_code", None)
        return status_code in {408, 429} or bool(status_code and status_code >= 500)
    if isinstance(error, requests.RequestException):
        return isinstance(error, (requests.Timeout, requests.ConnectionError))
    # 非法 JSON 或结构标准化失败可能只是模型的偶发输出。
    return True


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10), reraise=True)
def post_json_with_retry(endpoint: str, payload: Dict, headers: Dict, timeout: Optional[int]) -> requests.Response:
    """统一的 POST 重试包装，给 VL 和 LLM 共用。"""
    return post_json_once(endpoint, payload, headers, timeout)


def parse_json_response(raw_content: object) -> object:
    """把模型返回尽量解析成 JSON。

    常见模型会在 JSON 外再包一层代码块，或者在正文里夹带解释，
    这里做一次集中清洗，减少主链分支复杂度。
    """
    if isinstance(raw_content, (dict, list)):
        return raw_content
    cleaned = strip_code_fences(str(raw_content or ""))
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"(\{.*\}|\[.*\])", cleaned, re.S)
        if not match:
            raise
        return json.loads(match.group(0))


def normalize_vl_page_result(page_number: int, raw_page_result: object, max_heading_level: int) -> Dict[str, object]:
    """把远端 VL 返回统一压成标准页面结构。

    返回结构固定为：
    - page_number
    - title_candidates
    - content_blocks

    这样后面的候选提取和正文拼接就不需要关心模型具体返回细节。
    """
    parsed = parse_json_response(raw_page_result)
    if isinstance(parsed, list):
        parsed = {"page_number": page_number, "title_candidates": [], "content_blocks": parsed}
    if not isinstance(parsed, dict):
        raise ValueError("VL page response must be a JSON object")

    normalized_titles = []
    for item in parsed.get("title_candidates") or []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title", "")).strip()
        if not title:
            continue
        level_hint = item.get("level_hint", item.get("level", 0))
        try:
            level_hint = int(level_hint) if level_hint not in (None, "") else 0
        except (TypeError, ValueError):
            level_hint = 0
        normalized_titles.append({"title": title, "level_hint": max(0, min(level_hint, max_heading_level))})

    normalized_blocks = []
    for item in parsed.get("content_blocks") or []:
        if isinstance(item, str):
            text = item.strip()
            kind = "paragraph"
        elif isinstance(item, dict):
            text = str(item.get("text", "")).strip()
            kind = str(item.get("kind", "paragraph")).strip() or "paragraph"
        else:
            continue
        if text:
            normalized_blocks.append({"kind": kind, "text": text})

    return {
        "page_number": int(parsed.get("page_number", page_number) or page_number),
        "title_candidates": normalized_titles,
        "content_blocks": normalized_blocks,
    }
