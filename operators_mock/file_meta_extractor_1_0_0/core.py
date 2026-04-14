# -*- coding: utf-8 -*-
"""file_meta_extractor 核心逻辑：文件类型检测与属性提取。"""

import os
import zipfile
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple

import chardet
from log import logger

# ---------- 类型检测 ----------

# (magic_bytes, offset) -> (mime_type, extension, file_category)
_MAGIC_SIGNATURES: List[Tuple[bytes, int, str, str, str]] = [
    (b"%PDF", 0, "application/pdf", "pdf", "document"),
    (b"\xff\xd8\xff", 0, "image/jpeg", "jpg", "image"),
    (b"\x89PNG", 0, "image/png", "png", "image"),
    (b"GIF8", 0, "image/gif", "gif", "image"),
    (b"BM", 0, "image/bmp", "bmp", "image"),
]

# Office Open XML MIME 映射（从 [Content_Types].xml 中检测）
_OOXML_TYPE_MAP = {
    "wordprocessingml.document.main": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "docx",
    ),
    "spreadsheetml.sheet.main": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "xlsx",
    ),
    "presentationml.presentation.main": (
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "pptx",
    ),
}

# 扩展名 -> (mime_type, file_category) 兜底映射
_EXTENSION_FALLBACK: Dict[str, Tuple[str, str]] = {
    "pdf": ("application/pdf", "document"),
    "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "document"),
    "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "document"),
    "pptx": ("application/vnd.openxmlformats-officedocument.presentationml.presentation", "document"),
    "jpg": ("image/jpeg", "image"),
    "jpeg": ("image/jpeg", "image"),
    "png": ("image/png", "image"),
    "gif": ("image/gif", "image"),
    "webp": ("image/webp", "image"),
    "bmp": ("image/bmp", "image"),
    "txt": ("text/plain", "text"),
    "csv": ("text/csv", "text"),
    "json": ("application/json", "text"),
    "xml": ("application/xml", "text"),
    "md": ("text/plain", "text"),
}

_MAX_TEXT_ANALYSIS_BYTES = 10 * 1024 * 1024  # 10MB


def detect_file_type(file_bytes: bytes, file_name: str = "") -> Tuple[str, str, str]:
    """检测文件类型。

    Args:
        file_bytes: 文件二进制数据
        file_name: 文件名（含扩展名），辅助识别

    Returns:
        (mime_type, extension, file_category) 三元组
    """
    header = file_bytes[:32]

    # 1. Magic bytes 检测
    for magic, offset, mime_type, ext, category in _MAGIC_SIGNATURES:
        if header[offset : offset + len(magic)] == magic:
            return mime_type, ext, category

    # 2. WebP 特殊检测（RIFF....WEBP）
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "image/webp", "webp", "image"

    # 3. Office Open XML 检测（ZIP 包）
    if header[:4] == b"PK\x03\x04":
        ooxml_result = _detect_ooxml_type(file_bytes)
        if ooxml_result:
            return ooxml_result[0], ooxml_result[1], "document"
        return "application/zip", "zip", "unknown"

    # 4. 文本文件兜底判定
    if _is_likely_text(file_bytes):
        ext = _get_extension_from_name(file_name)
        if ext in _EXTENSION_FALLBACK and _EXTENSION_FALLBACK[ext][1] == "text":
            return _EXTENSION_FALLBACK[ext][0], ext, "text"
        return "text/plain", ext or "txt", "text"

    # 5. 无法识别
    ext = _get_extension_from_name(file_name)
    return "application/octet-stream", ext, "unknown"


def extract_file_size_readable(file_size: int) -> str:
    """将字节数转为可读字符串。"""
    if file_size >= 1024 * 1024:
        return f"{file_size / 1024 / 1024:.1f} MB"
    elif file_size >= 1024:
        return f"{file_size / 1024:.1f} KB"
    return f"{file_size} B"


def extract_metadata(file_bytes: bytes, file_name: str) -> Dict[str, Any]:
    """提取文件元信息。

    Args:
        file_bytes: 文件二进制数据
        file_name: 文件名

    Returns:
        完整的元信息字典
    """
    file_size = len(file_bytes)
    mime_type, file_extension, file_category = detect_file_type(file_bytes, file_name)

    result: Dict[str, Any] = {
        "file_name": file_name,
        "file_extension": file_extension,
        "mime_type": mime_type,
        "file_category": file_category,
        "file_size": file_size,
        "file_size_readable": extract_file_size_readable(file_size),
        "doc_properties": {},
        "image_properties": {},
        "text_properties": {},
    }

    # 按类型提取属性
    try:
        if file_category == "document":
            result["doc_properties"] = _extract_doc_properties(file_bytes, file_extension)
        elif file_category == "image":
            result["image_properties"] = _extract_image_properties(file_bytes)
        elif file_category == "text":
            result["text_properties"] = _extract_text_properties(file_bytes)
    except Exception as exc:
        logger.warning("属性提取失败，返回基础信息: %s", exc)

    return result


def _format_datetime(dt: Optional[Any]) -> str:
    """将 datetime 对象转为 ISO 格式字符串，None 或空值返回空字符串。"""
    if dt is None:
        return ""
    try:
        from datetime import datetime

        if isinstance(dt, datetime):
            return dt.isoformat()
        return str(dt)
    except Exception:
        return ""


def _normalize_pdf_date(raw: Optional[str]) -> str:
    """将 PDF 日期字符串（如 D:20260205233322Z00'00'）转为 ISO 格式。

    PDF 日期格式参考：D:YYYYMMDDHHmmSSOHH'mm'
    """
    if not raw:
        return ""
    s = raw.strip()
    if s.startswith("D:"):
        s = s[2:]
    # 去掉时区后缀中的引号
    s = s.replace("'", "")
    if len(s) < 14:
        return raw
    try:
        year = s[0:4]
        month = s[4:6]
        day = s[6:8]
        hour = s[8:10]
        minute = s[10:12]
        second = s[12:14]
        tz_part = s[14:] if len(s) > 14 else ""
        iso = f"{year}-{month}-{day}T{hour}:{minute}:{second}"
        if tz_part:
            # Z 或 +HHmm / -HHmm
            if tz_part.upper().startswith("Z"):
                iso += "Z"
            elif len(tz_part) >= 3 and tz_part[0] in ("+", "-"):
                sign = tz_part[0]
                tz_hour = tz_part[1:3]
                tz_min = tz_part[3:5] if len(tz_part) >= 5 else "00"
                iso += f"{sign}{tz_hour}:{tz_min}"
        return iso
    except Exception:
        return raw


def _detect_ooxml_type(file_bytes: bytes) -> Optional[Tuple[str, str]]:
    """从 ZIP 包的 [Content_Types].xml 中检测 Office 文档类型。"""
    try:
        with zipfile.ZipFile(BytesIO(file_bytes)) as zf:
            content = zf.read("[Content_Types].xml").decode("utf-8", errors="ignore")
            for key, (mime, ext) in _OOXML_TYPE_MAP.items():
                if key in content:
                    return mime, ext
    except (KeyError, zipfile.BadZipFile):
        pass
    return None


def _is_likely_text(file_bytes: bytes) -> bool:
    """简单判断是否为文本文件（前 8KB 中无 NULL 字节）。"""
    sample = file_bytes[:8192]
    if not sample:
        return False
    return b"\x00" not in sample


def _get_extension_from_name(file_name: str) -> str:
    """从文件名提取小写扩展名。"""
    if not file_name:
        return ""
    _, ext = os.path.splitext(file_name)
    return ext.lstrip(".").lower()


def _extract_doc_properties(file_bytes: bytes, file_extension: str) -> Dict[str, Any]:
    """提取文档属性。"""
    props: Dict[str, Any] = {}

    if file_extension == "pdf":
        props = _extract_pdf_properties(file_bytes)
    elif file_extension == "docx":
        props = _extract_docx_properties(file_bytes)
    elif file_extension == "xlsx":
        props = _extract_xlsx_properties(file_bytes)

    return props


def _extract_pdf_properties(file_bytes: bytes) -> Dict[str, Any]:
    """提取 PDF 属性：页数、标题、作者、创建时间、修改时间。"""
    import fitz

    props: Dict[str, Any] = {}
    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        try:
            props["page_count"] = doc.page_count
            meta = doc.metadata or {}
            props["title"] = meta.get("title", "")
            props["author"] = meta.get("author", "")
            props["creation_date"] = _normalize_pdf_date(meta.get("creationDate", ""))
            props["modification_date"] = _normalize_pdf_date(meta.get("modDate", ""))
        finally:
            doc.close()
    except Exception as exc:
        logger.warning("PDF 属性提取失败: %s", exc)
    return props


def _extract_docx_properties(file_bytes: bytes) -> Dict[str, Any]:
    """提取 Word 属性：段落数、表格数、标题、作者、创建时间、修改时间。"""
    from docx import Document

    props: Dict[str, Any] = {}
    try:
        doc = Document(BytesIO(file_bytes))
        props["paragraph_count"] = len(doc.paragraphs)
        props["table_count"] = len(doc.tables)
        core_props = doc.core_properties
        props["title"] = core_props.title or ""
        props["author"] = core_props.author or ""
        props["creation_date"] = _format_datetime(core_props.created)
        props["modification_date"] = _format_datetime(core_props.modified)
    except Exception as exc:
        logger.warning("Word 属性提取失败: %s", exc)
    return props


def _extract_xlsx_properties(file_bytes: bytes) -> Dict[str, Any]:
    """提取 Excel 属性：Sheet 列表、数量、创建时间、修改时间。"""
    from openpyxl import load_workbook

    props: Dict[str, Any] = {}
    try:
        wb = load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)
        try:
            sheet_names = wb.sheetnames
            props["sheet_names"] = [{"name": sheet_name} for sheet_name in sheet_names]
            props["sheet_count"] = len(sheet_names)
            wb_props = wb.properties
            props["creation_date"] = _format_datetime(wb_props.created)
            props["modification_date"] = _format_datetime(wb_props.modified)
        finally:
            wb.close()
    except Exception as exc:
        logger.warning("Excel 属性提取失败: %s", exc)
    return props


def _extract_image_properties(file_bytes: bytes) -> Dict[str, Any]:
    """提取图片属性：宽高、色彩模式。"""
    from PIL import Image

    props: Dict[str, Any] = {}
    try:
        img = Image.open(BytesIO(file_bytes))
        props["width"] = img.width
        props["height"] = img.height
        props["color_mode"] = img.mode
        img.close()
    except Exception as exc:
        logger.warning("图片属性提取失败: %s", exc)
    return props


def _extract_text_properties(file_bytes: bytes) -> Dict[str, Any]:
    """提取文本属性：编码、行数、字符数。"""
    props: Dict[str, Any] = {}

    # 编码检测
    sample = file_bytes[:65536]  # 前 64KB 用于编码检测
    detected = chardet.detect(sample)
    encoding = detected.get("encoding", "utf-8") or "utf-8"
    confidence = detected.get("confidence", 0)
    logger.debug("编码检测结果: %s (confidence=%.2f)", encoding, confidence)

    props["encoding"] = encoding.lower()

    # 文本解码和统计（限制 10MB）
    analysis_bytes = file_bytes[:_MAX_TEXT_ANALYSIS_BYTES]
    try:
        text = analysis_bytes.decode(encoding, errors="replace")
        props["line_count"] = text.count("\n") + (1 if text else 0)
        props["char_count"] = len(text)
    except Exception as exc:
        logger.warning("文本统计失败: %s", exc)
        props["line_count"] = 0
        props["char_count"] = 0

    return props
