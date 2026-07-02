# -*- coding: utf-8 -*-

import base64
import io
import importlib.util
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

try:
    import fitz  # PyMuPDF

    HAS_FITZ = True
except ImportError:
    HAS_FITZ = False

try:
    import pdfplumber

    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False

from log import logger

HAS_PIL = importlib.util.find_spec("PIL") is not None

LIST_PREFIX_RE = re.compile(r"^(\d+\.\s+|[-*•]\s+|\([0-9一二三四五六七八九十]+\))")
CHAPTER_RE = re.compile(r"^第[一二三四五六七八九十百千万0-9]+[章节部分篇]")
SECTION_RE = re.compile(r"^(\d+(?:\.\d+){0,5})\s*")


@dataclass
class TextBlock:
    """文本块数据结构。"""

    text: str
    bbox: Tuple[float, float, float, float]
    page_no: int
    block_type: str = "paragraph"
    heading_level: int = 0


@dataclass
class TableBlock:
    """表格块数据结构。"""

    cells: List[List[str]]
    bbox: Tuple[float, float, float, float]
    page_no: int
    row_count: int = 0
    col_count: int = 0


@dataclass
class PageContent:
    """页面解析结果。"""

    page_no: int
    text_blocks: List[TextBlock] = field(default_factory=list)
    table_blocks: List[TableBlock] = field(default_factory=list)
    has_text: bool = False
    need_ocr: bool = False
    ocr_reason: str = ""


class PDFParser:
    """PDF 解析器。"""

    def __init__(self, render_dpi: int = 200):
        self.render_dpi = render_dpi
        self._check_dependencies()

    def _check_dependencies(self) -> None:
        if not HAS_FITZ:
            raise ImportError("PyMuPDF (fitz) is required for PDF parsing")
        if not HAS_PDFPLUMBER:
            logger.warning("pdfplumber not available, table extraction will be skipped")
        if not HAS_PIL:
            logger.warning("PIL not available, OCR rendering may be limited")

    def parse_pdf(
        self,
        pdf_bytes: bytes,
        page_range: Optional[str] = None,
        ocr_mode: str = "auto",
    ) -> Tuple[List[PageContent], int]:
        """解析 PDF 并返回页内容。"""

        try:
            with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
                total_pages = len(doc)
                page_numbers = self._parse_page_range(page_range, total_pages)
                logger.info(f"PDF total pages: {total_pages}, parsing pages: {page_numbers}")

                plumber_pdf = None
                if HAS_PDFPLUMBER:
                    plumber_pdf = pdfplumber.open(io.BytesIO(pdf_bytes))

                try:
                    page_contents: List[PageContent] = []
                    for page_no in page_numbers:
                        plumber_page = None
                        if plumber_pdf and page_no <= len(plumber_pdf.pages):
                            plumber_page = plumber_pdf.pages[page_no - 1]
                        page_contents.append(
                            self._parse_page(
                                doc=doc,
                                page_no=page_no,
                                ocr_mode=ocr_mode,
                                plumber_page=plumber_page,
                            )
                        )
                finally:
                    if plumber_pdf:
                        plumber_pdf.close()

                return page_contents, total_pages
        except Exception as exc:
            logger.warning(f"PyMuPDF parse failed, trying pdfplumber fallback: {exc}")
            fallback_result = self._parse_pdf_with_pdfplumber(
                pdf_bytes=pdf_bytes,
                page_range=page_range,
                ocr_mode=ocr_mode,
            )
            if fallback_result is not None:
                return fallback_result
            raise

    def _parse_page(
        self,
        doc: "fitz.Document",
        page_no: int,
        ocr_mode: str,
        plumber_page: Optional["pdfplumber.page.Page"] = None,
    ) -> PageContent:
        page = doc[page_no - 1]
        page_content = PageContent(page_no=page_no)

        text_blocks = self._extract_text_blocks(page, page_no)
        page_content.text_blocks = text_blocks
        page_content.has_text = bool("".join(block.text.strip() for block in text_blocks))

        if plumber_page is not None:
            try:
                if self._page_may_have_tables(plumber_page):
                    page_content.table_blocks = self._extract_tables_from_page(plumber_page, page_no)
            except Exception as exc:
                logger.warning(f"Skip table extraction for page {page_no}: {exc}")

        page_content.need_ocr, page_content.ocr_reason = self._should_use_ocr(
            page_content=page_content,
            ocr_mode=ocr_mode,
            page=page,
        )
        return page_content

    def _parse_pdf_with_pdfplumber(
        self,
        pdf_bytes: bytes,
        page_range: Optional[str],
        ocr_mode: str,
    ) -> Optional[Tuple[List[PageContent], int]]:
        """当 PyMuPDF 在特定环境异常时，使用 pdfplumber 保底提取文本。"""

        if not HAS_PDFPLUMBER:
            return None

        try:
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as plumber_pdf:
                total_pages = len(plumber_pdf.pages)
                page_numbers = self._parse_page_range(page_range, total_pages)
                logger.info(f"Fallback PDF total pages: {total_pages}, parsing pages: {page_numbers}")

                page_contents: List[PageContent] = []
                for page_no in page_numbers:
                    plumber_page = plumber_pdf.pages[page_no - 1]
                    page_content = PageContent(page_no=page_no)
                    page_content.text_blocks = self._extract_text_blocks_from_plumber(
                        page=plumber_page,
                        page_no=page_no,
                    )
                    page_content.has_text = bool(
                        "".join(block.text.strip() for block in page_content.text_blocks)
                    )
                    try:
                        if self._page_may_have_tables(plumber_page):
                            page_content.table_blocks = self._extract_tables_from_page(plumber_page, page_no)
                    except Exception as exc:
                        logger.warning(f"Skip fallback table extraction for page {page_no}: {exc}")

                    page_content.need_ocr, page_content.ocr_reason = self._should_use_ocr_without_fitz(
                        page_content=page_content,
                        ocr_mode=ocr_mode,
                    )
                    page_contents.append(page_content)

                return page_contents, total_pages
        except Exception:
            logger.exception("pdfplumber fallback parse failed")
            return None

    def _extract_text_blocks(self, page: "fitz.Page", page_no: int) -> List[TextBlock]:
        """按行提取文本，便于与表格区域去重。"""

        blocks: List[TextBlock] = []
        try:
            text_dict = page.get_text("dict")
            for block in text_dict.get("blocks", []):
                if block.get("type") != 0:
                    continue

                for line in block.get("lines", []):
                    text = "".join(span.get("text", "") for span in line.get("spans", [])).strip()
                    if not text:
                        continue

                    spans = line.get("spans", [])
                    max_font_size = max((float(span.get("size", 0)) for span in spans), default=0.0)
                    is_bold = any(int(span.get("flags", 0)) & 16 for span in spans)
                    bbox = tuple(line.get("bbox") or block.get("bbox") or (0.0, 0.0, 0.0, 0.0))
                    block_type, heading_level = self._classify_line(
                        text=text,
                        font_size=max_font_size,
                        is_bold=is_bold,
                    )
                    blocks.append(
                        TextBlock(
                            text=text,
                            bbox=bbox,
                            page_no=page_no,
                            block_type=block_type,
                            heading_level=heading_level,
                        )
                    )
        except Exception as exc:
            logger.warning(f"Extract text blocks failed for page {page_no}: {exc}")

        blocks.sort(key=lambda item: (item.bbox[1], item.bbox[0]))
        return blocks

    def _extract_text_blocks_from_plumber(
        self,
        page: "pdfplumber.page.Page",
        page_no: int,
    ) -> List[TextBlock]:
        """使用 pdfplumber 提取文本行，作为 PyMuPDF 异常时的保底路径。"""

        try:
            words = page.extract_words(
                use_text_flow=True,
                keep_blank_chars=False,
                extra_attrs=["size", "fontname"],
            )
        except TypeError:
            words = page.extract_words(use_text_flow=True, keep_blank_chars=False)
        except Exception as exc:
            logger.warning(f"Fallback extract words failed for page {page_no}: {exc}")
            words = []

        blocks = self._build_text_blocks_from_words(words=words, page_no=page_no)
        if blocks:
            return blocks

        try:
            text = page.extract_text() or ""
        except Exception as exc:
            logger.warning(f"Fallback extract text failed for page {page_no}: {exc}")
            return []

        text_blocks: List[TextBlock] = []
        for line_no, line in enumerate(text.splitlines()):
            stripped = line.strip()
            if not stripped:
                continue
            block_type, heading_level = self._classify_line(
                text=stripped,
                font_size=0.0,
                is_bold=False,
            )
            y0 = float(line_no) * 20.0
            text_blocks.append(
                TextBlock(
                    text=stripped,
                    bbox=(0.0, y0, float(page.width), y0 + 10.0),
                    page_no=page_no,
                    block_type=block_type,
                    heading_level=heading_level,
                )
            )
        return text_blocks

    def _build_text_blocks_from_words(
        self,
        words: List[Dict[str, Any]],
        page_no: int,
    ) -> List[TextBlock]:
        if not words:
            return []

        lines: List[List[Dict[str, Any]]] = []
        for word in sorted(words, key=lambda item: (float(item.get("top", 0.0)), float(item.get("x0", 0.0)))):
            word_top = float(word.get("top", 0.0))
            if not lines or abs(float(lines[-1][0].get("top", 0.0)) - word_top) > 3.0:
                lines.append([word])
                continue
            lines[-1].append(word)

        blocks: List[TextBlock] = []
        for line_words in lines:
            line_words.sort(key=lambda item: float(item.get("x0", 0.0)))
            text = " ".join(str(word.get("text", "")).strip() for word in line_words).strip()
            if not text:
                continue

            font_size = max((float(word.get("size", 0.0) or 0.0) for word in line_words), default=0.0)
            is_bold = any("bold" in str(word.get("fontname", "")).lower() for word in line_words)
            bbox = (
                min(float(word.get("x0", 0.0)) for word in line_words),
                min(float(word.get("top", 0.0)) for word in line_words),
                max(float(word.get("x1", 0.0)) for word in line_words),
                max(float(word.get("bottom", 0.0)) for word in line_words),
            )
            block_type, heading_level = self._classify_line(
                text=text,
                font_size=font_size,
                is_bold=is_bold,
            )
            blocks.append(
                TextBlock(
                    text=text,
                    bbox=bbox,
                    page_no=page_no,
                    block_type=block_type,
                    heading_level=heading_level,
                )
            )
        return blocks

    def _classify_line(self, text: str, font_size: float, is_bold: bool) -> Tuple[str, int]:
        heading_level = self._infer_heading_level(text=text, font_size=font_size, is_bold=is_bold)
        if heading_level > 0:
            return "heading", heading_level
        if LIST_PREFIX_RE.match(text):
            return "list_item", 0
        return "paragraph", 0

    def _infer_heading_level(self, text: str, font_size: float, is_bold: bool) -> int:
        if CHAPTER_RE.match(text):
            return 1

        match = SECTION_RE.match(text)
        if match:
            return min(match.group(1).count(".") + 1, 6)

        if font_size >= 16:
            return 1
        if font_size >= 14:
            return 2
        if font_size >= 12.5 and is_bold:
            return 3
        return 0

    def _page_may_have_tables(self, page: "pdfplumber.page.Page") -> bool:
        line_like_count = len(page.lines or []) + len(page.rects or []) + len(page.curves or [])
        return line_like_count > 0

    def _extract_tables_from_page(
        self,
        page: "pdfplumber.page.Page",
        page_no: int,
    ) -> List[TableBlock]:
        tables: List[TableBlock] = []
        try:
            for found_table in page.find_tables():
                table_block = self._build_table_block(
                    found_table=found_table,
                    page_no=page_no,
                    page_width=float(page.width),
                    page_height=float(page.height),
                )
                if table_block is None:
                    continue
                tables.append(table_block)
        except Exception as exc:
            logger.warning(f"Extract tables failed for page {page_no}: {exc}")
        return tables

    def _build_table_block(
        self,
        found_table: "pdfplumber.table.Table",
        page_no: int,
        page_width: float,
        page_height: float,
    ) -> Optional[TableBlock]:
        table_data = found_table.extract()
        if not table_data:
            return None

        normalized_rows = self._normalize_table_rows(
            found_table=found_table,
            table_data=table_data,
            page_width=page_width,
        )
        if not normalized_rows:
            return None

        cleaned_cells = [row["texts"] for row in normalized_rows]
        row_count = len(cleaned_cells)
        col_count = max(len(row) for row in cleaned_cells)
        bbox = self._calculate_table_bbox(normalized_rows)

        if self._is_suspicious_table(
            bbox=bbox,
            row_count=row_count,
            col_count=col_count,
            page_width=page_width,
            page_height=page_height,
        ):
            return None

        return TableBlock(
            cells=cleaned_cells,
            bbox=bbox,
            page_no=page_no,
            row_count=row_count,
            col_count=col_count,
        )

    def _normalize_table_rows(
        self,
        found_table: "pdfplumber.table.Table",
        table_data: List[List[Optional[str]]],
        page_width: float,
    ) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for row_index, raw_row in enumerate(table_data):
            cleaned_row = [str(cell).strip() if cell else "" for cell in raw_row]
            if not any(cleaned_row):
                continue

            row_meta = found_table.rows[row_index] if row_index < len(found_table.rows) else None
            row_bbox = tuple(getattr(row_meta, "bbox", found_table.bbox))
            row_cells = list(getattr(row_meta, "cells", [])) if row_meta is not None else []
            rows.append(
                {
                    "texts": cleaned_row,
                    "bbox": row_bbox,
                    "cells": row_cells,
                }
            )

        if len(rows) <= 1:
            return rows

        start_index = 0
        end_index = len(rows)
        col_count = max(len(row["texts"]) for row in rows)

        while start_index < end_index and self._is_sparse_edge_row(rows[start_index], col_count, page_width):
            start_index += 1
        while end_index > start_index and self._is_sparse_edge_row(rows[end_index - 1], col_count, page_width):
            end_index -= 1

        trimmed_rows = rows[start_index:end_index]
        return trimmed_rows or rows

    def _is_sparse_edge_row(
        self,
        row: Dict[str, Any],
        col_count: int,
        page_width: float,
    ) -> bool:
        if col_count <= 1:
            return False

        texts = row["texts"]
        non_empty_texts = [text for text in texts if text]
        if len(non_empty_texts) != 1:
            return False

        text = non_empty_texts[0]
        if len(text) < 40 and "\n" not in text:
            return False

        row_bbox = row["bbox"]
        row_width = max(row_bbox[2] - row_bbox[0], 0.0)
        if page_width <= 0 or row_width / page_width < 0.8:
            return False

        cell_bboxes = [cell for cell in row["cells"] if cell is not None]
        if len(cell_bboxes) != 1:
            return False

        return True

    def _calculate_table_bbox(
        self,
        rows: List[Dict[str, Any]],
    ) -> Tuple[float, float, float, float]:
        cell_bboxes = [
            tuple(cell)
            for row in rows
            for cell in row["cells"]
            if cell is not None
        ]
        if not cell_bboxes:
            first_row_bbox = rows[0]["bbox"]
            return tuple(first_row_bbox)

        x0 = min(cell[0] for cell in cell_bboxes)
        y0 = min(cell[1] for cell in cell_bboxes)
        x1 = max(cell[2] for cell in cell_bboxes)
        y1 = max(cell[3] for cell in cell_bboxes)
        return (x0, y0, x1, y1)

    def _is_suspicious_table(
        self,
        bbox: Tuple[float, float, float, float],
        row_count: int,
        col_count: int,
        page_width: float,
        page_height: float,
    ) -> bool:
        if page_width <= 0 or page_height <= 0:
            return False

        width_ratio = max(bbox[2] - bbox[0], 0.0) / page_width
        height_ratio = max(bbox[3] - bbox[1], 0.0) / page_height

        if col_count <= 1 and row_count <= 4 and width_ratio >= 0.8 and height_ratio >= 0.6:
            return True

        return False

    def _should_use_ocr(
        self,
        page_content: PageContent,
        ocr_mode: str,
        page: "fitz.Page",
    ) -> Tuple[bool, str]:
        if ocr_mode == "force":
            return True, "force"
        if ocr_mode == "off":
            return False, ""

        native_text = "\n".join(block.text for block in page_content.text_blocks if block.block_type != "ocr_text").strip()
        if not native_text and not page_content.table_blocks:
            return True, "scan_page"
        if len(native_text) < 20:
            return True, "low_text_coverage"

        try:
            image_count = len(page.get_images())
            text_area = sum(self._bbox_area(block.bbox) for block in page_content.text_blocks)
            page_area = float(page.rect.width * page.rect.height)
            if image_count > 0 and page_area > 0 and text_area / page_area < 0.03:
                return True, "scan_page"
        except Exception:
            logger.debug("Failed to inspect page image coverage for OCR decision")

        return False, ""

    def _should_use_ocr_without_fitz(
        self,
        page_content: PageContent,
        ocr_mode: str,
    ) -> Tuple[bool, str]:
        if ocr_mode == "force":
            return True, "force"
        if ocr_mode == "off":
            return False, ""

        native_text = "\n".join(block.text for block in page_content.text_blocks).strip()
        if not native_text and not page_content.table_blocks:
            return True, "scan_page"
        if len(native_text) < 20:
            return True, "low_text_coverage"
        return False, ""

    def render_page_to_image(
        self,
        pdf_bytes: bytes,
        page_no: int,
        dpi: Optional[int] = None,
    ) -> Optional[bytes]:
        if not HAS_PIL:
            logger.warning("PIL not available, cannot render page to image")
            return None

        try:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            if page_no < 1 or page_no > len(doc):
                doc.close()
                return None

            page = doc[page_no - 1]
            render_dpi = dpi or self.render_dpi
            pix = page.get_pixmap(matrix=fitz.Matrix(render_dpi / 72, render_dpi / 72))
            image_bytes = pix.tobytes("png")
            doc.close()
            return image_bytes
        except Exception:
            logger.exception(f"Render page {page_no} to image failed")
            return None

    def _parse_page_range(self, page_range: Optional[str], total_pages: int) -> List[int]:
        if not page_range or page_range.strip().lower() == "all":
            return list(range(1, total_pages + 1))

        pages: List[int] = []
        for part in page_range.split(","):
            item = part.strip()
            if not item:
                continue
            if "-" in item:
                start_str, end_str = item.split("-", 1)
                try:
                    start = int(start_str.strip())
                    end = int(end_str.strip())
                except ValueError as exc:
                    raise ValueError(f"Invalid page range: {item}") from exc
                if start > end:
                    raise ValueError(f"Invalid page range: {item}")
                pages.extend(range(start, end + 1))
            else:
                try:
                    pages.append(int(item))
                except ValueError as exc:
                    raise ValueError(f"Invalid page number: {item}") from exc

        valid_pages = sorted({page_no for page_no in pages if 1 <= page_no <= total_pages})
        if not valid_pages:
            raise ValueError(f"page_range does not match any valid page: {page_range}")
        return valid_pages

    @staticmethod
    def _bbox_area(bbox: Tuple[float, float, float, float]) -> float:
        return max(bbox[2] - bbox[0], 0.0) * max(bbox[3] - bbox[1], 0.0)

    @staticmethod
    def table_to_markdown(table: TableBlock) -> str:
        if not table.cells:
            return ""

        max_cols = max(len(row) for row in table.cells)
        rows = [row + [""] * (max_cols - len(row)) for row in table.cells]

        lines: List[str] = []
        for index, row in enumerate(rows):
            processed_row = [cell.replace("|", "\\|") for cell in row]
            lines.append("| " + " | ".join(processed_row) + " |")
            if index == 0:
                lines.append("| " + " | ".join(["---"] * max_cols) + " |")
        return "\n".join(lines)


class OCRClient:
    """内部视觉模型客户端。"""

    def __init__(self, llm_service: Dict[str, str]):
        self.base_url = llm_service.get("base_url", "")
        self.api_key = llm_service.get("api_key", "")
        self.model_name = llm_service.get("model_name", "")

    def recognize(
        self,
        image_bytes: bytes,
        prompt: Optional[str] = None,
        language_hint: str = "",
    ) -> Dict[str, Any]:
        import requests

        default_result = {"text": "", "confidence": 0.0}
        if not self.base_url or not self.model_name:
            logger.warning("LLM service not configured, skipping OCR")
            return default_result

        text_prompt = prompt or "请完整提取页面中的文字内容，如有表格请保留为 Markdown 表格。"
        if language_hint:
            text_prompt += f" 语言提示：{language_hint}。"

        try:
            image_b64 = base64.b64encode(image_bytes).decode("utf-8")
            payload = {
                "model": self.model_name,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": text_prompt},
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/png;base64,{image_b64}"},
                            },
                        ],
                    }
                ],
            }

            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"

            response = requests.post(self.base_url, json=payload, headers=headers, timeout=120)
            response.raise_for_status()
            result = response.json()
            content = self._extract_message_content(result)
            return {"text": content.strip(), "confidence": 0.8 if content.strip() else 0.0}
        except Exception:
            logger.exception("OCR recognition failed")
            return default_result

    @staticmethod
    def _extract_message_content(result: Dict[str, Any]) -> str:
        choices = result.get("choices") or []
        if not choices:
            return ""
        content = choices[0].get("message", {}).get("content", "")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    parts.append(str(item.get("text", "")))
            return "\n".join(part for part in parts if part)
        return str(content)
