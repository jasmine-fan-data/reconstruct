# -*- coding: utf-8 -*-
"""Word(.docx) 解析：使用 python-docx 解析 OOXML 文档结构。"""

from __future__ import annotations

import re
import uuid
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple
from zipfile import BadZipFile, ZipFile

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

def _ensure_docx_magic(content: bytes, file_name: str) -> None:
    if len(content) < 2:
        raise ValueError("文件过短，无法识别为 .docx")
    if content[:2] != b"PK":
        raise ValueError("不是有效的 OOXML（.docx）文件，应以 ZIP PK 头开头")

    try:
        with ZipFile(BytesIO(content)) as archive:
            names = set(archive.namelist())
            required_entries = {"[Content_Types].xml", "word/document.xml"}
            missing_entries = sorted(required_entries - names)
            if missing_entries:
                raise ValueError(
                    "不是有效的 Word(.docx) 文件，缺少必要组件: "
                    + ", ".join(missing_entries)
                )
    except BadZipFile as exc:
        raise ValueError("文件不是有效的 ZIP/OOXML 容器") from exc


def _get_heading_level(paragraph: Paragraph) -> Optional[int]:
    """从段落样式中提取标题级别，返回 None 表示不是标题。"""
    style_name = paragraph.style.name if paragraph.style else ""
    match = re.match(r"(?i)heading\s*(\d+)", style_name)
    if match:
        return int(match.group(1))
    if style_name.lower() == "title":
        return 1
    return None


def _is_list_item(paragraph: Paragraph) -> bool:
    """判断段落是否为列表项。"""
    style_name = (paragraph.style.name or "").lower() if paragraph.style else ""
    if "list" in style_name:
        return True
    # 通过 numPr XML 元素检测编号段落
    p_pr = paragraph._p.find(qn("w:pPr"))
    if p_pr is not None and p_pr.find(qn("w:numPr")) is not None:
        return True
    return False


def _heading_path_update(stack: List[Tuple[int, str]], level: int, text: str) -> str:
    """更新标题路径栈，返回当前路径文本。"""
    stack[:] = [(lvl, txt) for lvl, txt in stack if lvl < level]
    stack.append((level, text))
    return " > ".join(txt for _, txt in stack)


def _table_to_markdown(table: Table) -> str:
    """将 python-docx Table 转换为 Markdown 格式表格。"""
    rows = []
    for i, row in enumerate(table.rows):
        cells = [
            cell.text.replace("|", "\\|").replace("\n", " ").strip()
            for cell in row.cells
        ]
        rows.append("| " + " | ".join(cells) + " |")
        if i == 0:
            rows.append("|" + "|".join(["---"] * len(cells)) + "|")
    return "\n".join(rows)


def _iter_body_elements(doc: Document) -> List[Any]:
    """按文档顺序迭代主体中的段落和表格对象。"""
    body = doc.element.body
    elements = []
    for child in body:
        tag = child.tag
        if tag == qn("w:p"):
            elements.append(Paragraph(child, doc))
        elif tag == qn("w:tbl"):
            elements.append(Table(child, doc))
    return elements


def _collect_header_footer_paragraphs(doc: Document) -> Tuple[List[Paragraph], List[Paragraph]]:
    """分别收集所有节的页眉和页脚中非空段落。"""
    header_paragraphs: List[Paragraph] = []
    footer_paragraphs: List[Paragraph] = []
    seen_headers = set()
    seen_footers = set()

    def _append_unique(target: List[Paragraph], seen: set, paragraph: Paragraph) -> None:
        text = (paragraph.text or "").strip()
        if not text or text in seen:
            return
        seen.add(text)
        target.append(paragraph)

    for section in doc.sections:
        for hdr in (
            section.header,
            section.first_page_header,
            section.even_page_header,
        ):
            if hdr is None:
                continue
            try:
                for p in hdr.paragraphs:
                    _append_unique(header_paragraphs, seen_headers, p)
            except Exception:
                pass

        for ftr in (
            section.footer,
            section.first_page_footer,
            section.even_page_footer,
        ):
            if ftr is None:
                continue
            try:
                for p in ftr.paragraphs:
                    _append_unique(footer_paragraphs, seen_footers, p)
            except Exception:
                pass
    return header_paragraphs, footer_paragraphs


def parse_word_document(
    docx_bytes: bytes,
    file_name: str,
    include_headers_footers: bool = False,
) -> Dict[str, Any]:
    """解析 .docx 文档，返回统一内容块结构。"""
    _ensure_docx_magic(docx_bytes, file_name)

    doc = Document(BytesIO(docx_bytes))

    blocks: List[Dict[str, Any]] = []
    heading_stack: List[Tuple[int, str]] = []
    order_no = 0

    def _append_block(block_type: str, text: str, path_text: str = "", heading_level: Optional[int] = None) -> None:
        nonlocal order_no
        order_no += 1
        block = {
            "block_id": str(uuid.uuid4()),
            "block_type": block_type,
            "text": text,
            "order_no": order_no,
            "path_text": path_text,
            "page_no": 0,
            "sheet_name": "",
        }
        if heading_level is not None:
            block["_heading_level"] = heading_level
        blocks.append(block)

    if include_headers_footers:
        header_paragraphs, footer_paragraphs = _collect_header_footer_paragraphs(doc)
        for p in header_paragraphs:
            text = (p.text or "").strip()
            if text:
                _append_block("paragraph", text)

    for element in _iter_body_elements(doc):
        if isinstance(element, Paragraph):
            text = (element.text or "").strip()
            if not text:
                continue

            level = _get_heading_level(element)
            if level is not None:
                path_text = _heading_path_update(heading_stack, level, text)
                _append_block("heading", text, path_text=path_text, heading_level=level)
                continue

            if _is_list_item(element):
                _append_block("list_item", text, path_text=" > ".join(txt for _, txt in heading_stack))
                continue

            _append_block("paragraph", text, path_text=" > ".join(txt for _, txt in heading_stack))

        elif isinstance(element, Table):
            md = _table_to_markdown(element)
            if not md.strip():
                continue
            _append_block("table", md, path_text=" > ".join(txt for _, txt in heading_stack))

    if include_headers_footers:
        for p in footer_paragraphs:
            text = (p.text or "").strip()
            if text:
                _append_block("paragraph", text)

    plain_parts: List[str] = []
    md_parts: List[str] = []
    for b in blocks:
        bt = b["block_type"]
        tx = b["text"] or ""
        if bt == "heading":
            heading_level = max(1, int(b.get("_heading_level", 1)))
            md_parts.append(f"{'#' * heading_level} {tx}\n")
        elif bt == "table":
            md_parts.append(f"{tx}\n")
        elif bt == "list_item":
            md_parts.append(f"- {tx}\n")
        else:
            md_parts.append(f"{tx}\n")
        plain_parts.append(tx)

    sanitized_blocks = []
    for block in blocks:
        sanitized_blocks.append({k: v for k, v in block.items() if not k.startswith("_")})

    parsed_content = [{
        "content": "\n".join(plain_parts),
        "doc_name": file_name
    }]

    return {
        "parse_info": {
            "file_type": "word",
            "parser_name": "python_docx",
            "has_ocr": False,
            "page_count": 0,
        },
        "blocks": sanitized_blocks,
        "views": {
            "plain_text": "\n".join(plain_parts),
            "reading_markdown": "".join(md_parts),
        },
        "ocr_pages": [],
        "parsed_content": parsed_content
    }
