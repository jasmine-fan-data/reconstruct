# -*- coding: utf-8 -*-

from typing import Any, Dict, List, Optional, Tuple

from log import logger
from parser import OCRClient, PDFParser, PageContent, TableBlock, TextBlock


OCR_SENTINEL_BBOX = (0.0, 1_000_000.0, 1_000_000.0, 1_000_001.0)


def parse_pdf_document(
    pdf_bytes: bytes,
    llm_service: Optional[Dict[str, str]] = None,
    ocr_mode: str = "auto",
    file_name: str = "",
    page_range: Optional[str] = None,
    render_dpi: int = 200,
    vl_max_pages: int = 0,
) -> Dict[str, Any]:
    """解析 PDF 并输出第五阶段统一结构。"""

    parser = PDFParser(render_dpi=render_dpi)
    page_contents, total_pages = parser.parse_pdf(
        pdf_bytes=pdf_bytes,
        page_range=page_range,
        ocr_mode=ocr_mode,
    )

    has_ocr = False
    ocr_pages: List[Dict[str, Any]] = []

    if ocr_mode != "off" and llm_service:
        ocr_client = OCRClient(llm_service)
        remaining_pages = vl_max_pages if vl_max_pages > 0 else None

        for page_content in page_contents:
            if not page_content.need_ocr:
                continue
            if remaining_pages is not None and remaining_pages <= 0:
                break

            image_bytes = parser.render_page_to_image(
                pdf_bytes=pdf_bytes,
                page_no=page_content.page_no,
                dpi=render_dpi,
            )
            if not image_bytes:
                logger.warning(f"Skip OCR for page {page_content.page_no} because page rendering failed")
                continue

            has_ocr = True
            ocr_pages.append(
                {
                    "page_no": page_content.page_no,
                    "reason": page_content.ocr_reason or "scan_page",
                }
            )
            ocr_result = ocr_client.recognize(image_bytes=image_bytes)
            ocr_text = (ocr_result.get("text") or "").strip()
            if ocr_text:
                page_content.text_blocks.append(
                    TextBlock(
                        text=ocr_text,
                        bbox=OCR_SENTINEL_BBOX,
                        page_no=page_content.page_no,
                        block_type="ocr_text",
                    )
                )

            if remaining_pages is not None:
                remaining_pages -= 1

    blocks = merge_to_blocks(page_contents)
    views = build_views(blocks)
    parsed_content = [{"content":views["plain_text"], "doc_name": file_name}]
    return {
        "parse_info": {
            "file_type": "pdf",
            "parser_name": "pymupdf_pdfplumber",
            "has_ocr": has_ocr,
            "page_count": total_pages,
        },
        "blocks": blocks,
        "views": views,
        "ocr_pages": ocr_pages,
        "parsed_content": parsed_content
    }


def merge_to_blocks(page_contents: List[PageContent]) -> List[Dict[str, Any]]:
    """合并文本块与表格块，输出统一 block 结构。"""

    blocks: List[Dict[str, Any]] = []
    block_counter = 0
    heading_stack: List[str] = []

    for page_content in page_contents:
        table_bboxes = [expand_bbox(table.bbox, padding=5.0) for table in page_content.table_blocks]
        merged_text_blocks = [
            text_block
            for text_block in page_content.text_blocks
            if text_block.block_type == "ocr_text" or not overlaps_table(text_block.bbox, table_bboxes)
        ]

        ordered_items: List[Tuple[Tuple[float, float, float, float], str, Any]] = []
        ordered_items.extend((text_block.bbox, "text", text_block) for text_block in merged_text_blocks)
        ordered_items.extend((table.bbox, "table", table) for table in page_content.table_blocks)
        ordered_items.sort(key=lambda item: (item[0][1], item[0][0], 1 if item[1] == "table" else 0))

        for _, item_type, payload in ordered_items:
            block_counter += 1

            if item_type == "table":
                table: TableBlock = payload
                path_text = current_path_text(heading_stack, table.page_no)
                blocks.append(
                    {
                        "block_id": f"block_{block_counter:04d}",
                        "block_type": "table",
                        "text": PDFParser.table_to_markdown(table),
                        "order_no": block_counter,
                        "path_text": path_text,
                        "page_no": table.page_no,
                        "sheet_name": "",
                    }
                )
                continue

            text_block: TextBlock = payload
            if text_block.block_type == "heading":
                heading_stack = update_heading_stack(
                    heading_stack=heading_stack,
                    heading_level=text_block.heading_level,
                    heading_text=text_block.text,
                )
            path_text = current_path_text(heading_stack, text_block.page_no)
            blocks.append(
                {
                    "block_id": f"block_{block_counter:04d}",
                    "block_type": text_block.block_type,
                    "text": text_block.text,
                    "order_no": block_counter,
                    "path_text": path_text,
                    "page_no": text_block.page_no,
                    "sheet_name": "",
                }
            )

    return blocks


def build_views(blocks: List[Dict[str, Any]]) -> Dict[str, str]:
    """根据统一 blocks 生成纯文本和阅读 Markdown。"""

    plain_parts: List[str] = []
    markdown_parts: List[str] = []

    for block in blocks:
        text = (block.get("text") or "").strip()
        if not text:
            continue

        block_type = block.get("block_type", "")
        if block_type == "heading":
            plain_parts.append(text)
            markdown_parts.append(f"{heading_prefix(block.get('path_text', ''))} {text}".strip())
        elif block_type == "list_item":
            plain_parts.append(text)
            markdown_parts.append(f"- {text}")
        elif block_type == "table":
            plain_parts.append(markdown_table_to_plain_text(text))
            markdown_parts.append(text)
        elif block_type == "ocr_text":
            plain_parts.append(text)
            markdown_parts.append(f"> OCR: {text}")
        else:
            plain_parts.append(text)
            markdown_parts.append(text)

    return {
        "plain_text": "\n\n".join(part for part in plain_parts if part).strip(),
        "reading_markdown": "\n\n".join(part for part in markdown_parts if part).strip(),
    }


def update_heading_stack(
    heading_stack: List[str],
    heading_level: int,
    heading_text: str,
) -> List[str]:
    level = heading_level if heading_level > 0 else 1
    next_stack = heading_stack[: max(level - 1, 0)]
    next_stack.append(heading_text)
    return next_stack


def current_path_text(heading_stack: List[str], page_no: int) -> str:
    if heading_stack:
        return " > ".join(heading_stack)
    return f"第{page_no}页"


def overlaps_table(
    text_bbox: Tuple[float, float, float, float],
    table_bboxes: List[Tuple[float, float, float, float]],
    overlap_threshold: float = 0.7,
) -> bool:
    for table_bbox in table_bboxes:
        if calculate_overlap_ratio(text_bbox, table_bbox) >= overlap_threshold:
            return True
    return False


def calculate_overlap_ratio(
    bbox1: Tuple[float, float, float, float],
    bbox2: Tuple[float, float, float, float],
) -> float:
    x0_inter = max(bbox1[0], bbox2[0])
    y0_inter = max(bbox1[1], bbox2[1])
    x1_inter = min(bbox1[2], bbox2[2])
    y1_inter = min(bbox1[3], bbox2[3])

    if x1_inter <= x0_inter or y1_inter <= y0_inter:
        return 0.0

    inter_area = (x1_inter - x0_inter) * (y1_inter - y0_inter)
    bbox1_area = max(bbox1[2] - bbox1[0], 0.0) * max(bbox1[3] - bbox1[1], 0.0)
    if bbox1_area <= 0:
        return 0.0
    return inter_area / bbox1_area


def expand_bbox(
    bbox: Tuple[float, float, float, float],
    padding: float,
) -> Tuple[float, float, float, float]:
    return (
        bbox[0] - padding,
        bbox[1] - padding,
        bbox[2] + padding,
        bbox[3] + padding,
    )


def markdown_table_to_plain_text(markdown_text: str) -> str:
    lines = []
    for line in markdown_text.splitlines():
        stripped = line.strip()
        if not stripped or set(stripped.replace("|", "").replace(" ", "")) == {"-"}:
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        lines.append("\t".join(cells))
    return "\n".join(lines)


def heading_prefix(path_text: str) -> str:
    depth = path_text.count(" > ") + 1 if path_text else 1
    return "#" * min(max(depth, 1), 6)
