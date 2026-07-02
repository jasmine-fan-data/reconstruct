# -*- coding: utf-8 -*-
"""image_parser 核心解析：调用内部 VL 对图片进行 OCR 和结构化解析。"""

from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import uuid
from io import BytesIO
from typing import Any, Dict, List

import requests
from PIL import Image

from log import logger
from response import ImageParserError, ResponseCode

_ALLOWED_BLOCK_TYPES = {"ocr_text", "table"}


def _bytes_to_data_uri(image_bytes: bytes, file_name: str = "") -> str:
    """将图片字节流转为 base64 data URI，供 VL API 调用。"""
    mime_type = "image/png"
    if file_name:
        ext = os.path.splitext(file_name)[-1].lower()
        mime_map = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
            ".gif": "image/gif",
            ".bmp": "image/bmp",
        }
        mime_type = mime_map.get(ext, mimetypes.guess_type(file_name)[0] or "image/png")

    b64 = base64.b64encode(image_bytes).decode("utf-8")
    return f"data:{mime_type};base64,{b64}"


def _ensure_rgba_png(image_bytes: bytes) -> bytes:
    """确保图片为 RGBA PNG 格式（解决部分 VL 对 24 位图片的兼容问题）。"""
    try:
        img = Image.open(BytesIO(image_bytes))
        if img.mode == "RGBA" and image_bytes[:8] == b"\x89PNG\r\n\x1a\n":
            return image_bytes
        if img.mode != "RGBA":
            img = img.convert("RGBA")
        buf = BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception as e:
        logger.warning("图片格式转换失败，使用原始字节: %s", e)
        return image_bytes


_MODE_PROMPTS = {
    "document": (
        "你是专业文档图像分析助手。请严格按照以下要求分析图片并返回 JSON 结果（仅返回 JSON，无任何额外文字）：\n"
        "需要返回的字段：blocks, content_summary, layout_description\n"
        "各字段要求：\n"
        "- blocks：按图片中的自然阅读顺序输出数组。每个元素必须包含 block_type 和 text。\n"
        "- block_type：仅允许 ocr_text 或 table；标题、段落、列表统一用 ocr_text。\n"
        "- text：ocr_text 保留原有换行；table 使用 Markdown 表格。\n"
        "- content_summary：一句话概括文档主题或用途，无法判断时填空字符串。\n"
        "- layout_description：详细描述图片视觉布局和版式特征。"
        + "\n"
        'JSON 格式示例：\n{"blocks": [{"block_type": "ocr_text", "text": "第一段文字"}, '
        '{"block_type": "table", "text": "| 列1 | 列2 |\\n| --- | --- |\\n| 内容1 | 内容2 |"}], '
        '"content_summary": "这是一张制度说明文档首页", '
        '"layout_description": "图片为纵向A4文档布局，顶部为标题栏..."}'
    ),
    "general": (
        "你是专业图像分析助手。请严格按照以下要求分析图片并返回 JSON 结果（仅返回 JSON，无任何额外文字）：\n"
        "需要返回的字段：blocks, content_summary, layout_description\n"
        "各字段要求：\n"
        "- blocks：按图片中的自然阅读顺序输出数组；普通文字用 ocr_text，表格用 table。\n"
        "- content_summary：客观、简要概括图片核心内容。\n"
        "- layout_description：详细描述图片视觉布局、主体位置、配色与构图特征。"
        + "\n"
        'JSON 格式示例：\n{"blocks": [{"block_type": "ocr_text", "text": "海报标题"}], '
        '"content_summary": "一张介绍新品活动的宣传海报", '
        '"layout_description": "图片为横向海报布局，左侧为标题，右侧为产品图..."}'
    ),
    "auto": (
        "你是专业图像分析助手。请先判断图片更接近文档型还是通用图片，再返回 JSON 结果（仅返回 JSON，无任何额外文字）：\n"
        "需要返回的字段：detected_mode, blocks, content_summary, layout_description\n"
        "各字段要求：\n"
        "- detected_mode：只能是 document 或 general。\n"
        "- blocks：按图片中的自然阅读顺序输出数组；普通文字用 ocr_text，表格用 table。\n"
        "- content_summary：如果 detected_mode=document，概括文档主题；如果 detected_mode=general，概括图片核心内容。\n"
        "- layout_description：详细描述视觉布局、内容区域与构图特征。"
        + "\n"
        'JSON 格式示例：\n{"detected_mode": "document", '
        '"blocks": [{"block_type": "ocr_text", "text": "会议纪要"}], '
        '"content_summary": "这是一张会议纪要截图", '
        '"layout_description": "图片为纵向截图布局，顶部为标题，主体为多段正文..."}'
    ),
}


def call_vl_service(
    llm_service: Dict[str, Any],
    image_data_uri: str,
    image_mode: str,
) -> Dict[str, Any]:
    """调用内部 VL 服务，返回解析结果。失败时抛出 ImageParserError。"""
    prompt = _MODE_PROMPTS.get(image_mode, _MODE_PROMPTS["auto"])

    payload = {
        "model": llm_service["model_name"],
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": image_data_uri}},
                    {"type": "text", "text": prompt},
                ],
            }
        ],
        "temperature": 0.0,
        "stream": False,
    }

    headers={
        "Authorization": f"{llm_service['api_key']}",
        "Host": "msmp-llm.spdbbiz.com",
        "Content-Type":"application/json"
    }

    try:
        resp = requests.post(
            llm_service["base_url"],
            headers=headers,
            json=payload,
            timeout=120,
        )
        resp.raise_for_status()
        resp_json = resp.json()
        llm_response = ""
        try:
            llm_response = resp_json["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError) as e:
            raise ImageParserError(
                "VL 返回格式异常",
                detail=f"缺少 choices/content 字段: {e}",
                code=ResponseCode.LLM_SERVICE_ERROR,
            )
        # 清理 VL 返回中可能的 markdown 代码块包裹 (```json ... ```)
        cleaned = re.sub(r"^```(?:json)?\s*\n?", "", llm_response)
        cleaned = re.sub(r"\n?```\s*$", "", cleaned)
        return json.loads(cleaned.strip())
    except requests.exceptions.Timeout:
        raise ImageParserError("VL 服务调用超时 (120s)", code=ResponseCode.LLM_SERVICE_ERROR)
    except requests.exceptions.HTTPError as e:
        raise ImageParserError(
            "VL 服务 HTTP 错误",
            detail=str(e.response.status_code),
            code=ResponseCode.LLM_SERVICE_ERROR,
        )
    except json.JSONDecodeError:
        raise ImageParserError(
            "VL 返回非 JSON 格式",
            detail=llm_response[:200],
            code=ResponseCode.LLM_SERVICE_ERROR,
        )
    except ImageParserError:
        raise
    except Exception as e:
        raise ImageParserError("VL 服务调用失败", detail=str(e), code=ResponseCode.LLM_SERVICE_ERROR)


def parse_image(
    image_bytes: bytes,
    file_name: str,
    llm_service: Dict[str, Any],
    image_mode: str = "auto",
) -> Dict[str, Any]:
    """解析图片，返回统一输出结构。

    Args:
        image_bytes: 图片原始字节
        file_name: 文件名
        llm_service: VL 服务配置
        image_mode: 解析模式 auto/document/general

    Returns:
        统一输出结构 dict，包含 parse_info / blocks / views / ocr_pages
    """
    # 1. 预处理图片（转为 RGBA PNG 兼容 VL）
    processed_bytes = _ensure_rgba_png(image_bytes)
    data_uri = _bytes_to_data_uri(processed_bytes, file_name)

    # 2. 调用 VL
    vl_result = call_vl_service(llm_service, data_uri, image_mode)
    ordered_blocks = _extract_ordered_blocks(vl_result)
    detected_mode = _resolve_detected_mode(vl_result, image_mode, ordered_blocks)

    # 3. 构建统一 blocks
    blocks: List[Dict[str, Any]] = []
    for index, block in enumerate(ordered_blocks, start=1):
        blocks.append(
            {
                "block_id": str(uuid.uuid4()),
                "block_type": block["block_type"],
                "text": block["text"],
                "order_no": index,
                "path_text": "",
                "page_no": 0,
                "sheet_name": "",
            }
        )

    # 4. 生成 views
    views = _build_views(blocks, vl_result)

    parsed_content = [{"content":views["plain_text"], "doc_name": file_name}]

    # 6. 组装结果
    return {
        "parse_info": {
            "file_type": "image",
            "parser_name": "vl",
            "has_ocr": True,
            "page_count": 0,
            "detected_mode": detected_mode,
        },
        "blocks": blocks,
        "views": views,
        "ocr_pages": [{"page_no": 1, "reason": "vl_ocr"}],
        "parsed_content": parsed_content
    }


def _extract_ordered_blocks(vl_result: Dict[str, Any]) -> List[Dict[str, str]]:
    """优先使用 VL 返回的 blocks，缺失时兼容旧字段。"""
    raw_blocks = vl_result.get("blocks")
    normalized_blocks: List[Dict[str, str]] = []

    if isinstance(raw_blocks, list):
        for item in raw_blocks:
            if not isinstance(item, dict):
                continue
            block_type = _normalize_block_type(item.get("block_type"))
            text = str(item.get("text") or "").strip()
            if not block_type or not text:
                continue
            normalized_blocks.append({"block_type": block_type, "text": text})

    if normalized_blocks:
        return normalized_blocks

    text_content = str(vl_result.get("text_content") or "").strip()
    if text_content:
        normalized_blocks.append({"block_type": "ocr_text", "text": text_content})

    tables = vl_result.get("tables", [])
    if isinstance(tables, str):
        tables = [tables]
    if isinstance(tables, list):
        for table_md in tables:
            table_text = str(table_md or "").strip()
            if not table_text:
                continue
            normalized_blocks.append({"block_type": "table", "text": table_text})

    return normalized_blocks


def _normalize_block_type(raw_block_type: Any) -> str:
    value = str(raw_block_type or "").strip().lower()
    if value in _ALLOWED_BLOCK_TYPES:
        return value
    if value in {"text", "paragraph", "heading", "list_item"}:
        return "ocr_text"
    if value in {"markdown_table", "sheet_table"}:
        return "table"
    return ""


def _resolve_detected_mode(
    vl_result: Dict[str, Any],
    requested_mode: str,
    ordered_blocks: List[Dict[str, str]],
) -> str:
    if requested_mode in {"document", "general"}:
        return requested_mode

    detected_mode = str(vl_result.get("detected_mode") or "").strip().lower()
    if detected_mode in {"document", "general"}:
        return detected_mode

    if any(block["block_type"] == "table" for block in ordered_blocks):
        return "document"
    if any("\n" in block["text"] for block in ordered_blocks if block["block_type"] == "ocr_text"):
        return "document"
    return "general"


def _build_views(blocks: List[Dict[str, Any]], vl_result: Dict[str, Any]) -> Dict[str, str]:
    plain_parts: List[str] = []
    markdown_parts: List[str] = []

    for block in blocks:
        text = str(block.get("text") or "").strip()
        if not text:
            continue

        if block.get("block_type") == "table":
            plain_parts.append(markdown_table_to_plain_text(text))
            markdown_parts.append(text)
            continue

        plain_parts.append(text)
        markdown_parts.append(text)

    content_summary = str(
        vl_result.get("content_summary") or vl_result.get("summary") or vl_result.get("description") or ""
    ).strip()
    layout_description = str(
        vl_result.get("layout_description") or vl_result.get("image_description") or ""
    ).strip()

    return {
        "plain_text": "\n\n".join(part for part in plain_parts if part).strip(),
        "reading_markdown": "\n\n".join(part for part in markdown_parts if part).strip(),
        "content_summary": content_summary,
        "layout_description": layout_description,
    }


def markdown_table_to_plain_text(markdown_text: str) -> str:
    lines = []
    for line in markdown_text.splitlines():
        stripped = line.strip()
        if not stripped or set(stripped.replace("|", "").replace(" ", "")) == {"-"}:
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        lines.append("\t".join(cells))
    return "\n".join(lines)
