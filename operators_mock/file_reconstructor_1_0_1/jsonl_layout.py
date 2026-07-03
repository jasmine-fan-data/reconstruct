"""JSONL 版面适配器，用于文件重构。

本模块处理 parsed_uri 中传入的 JSONL 元素数组（平台解析管线产出的
docx/PDF 结构化结果），每个元素包含 ``type``、``attrs`` 和 ``content`` 字段。

两种处理路径：
- **有坐标信息**（PDF 解析产物）：转换为 pdf_layout 兼容的 block 结构，
  复用完整版面管线（排序、去噪、结构化行生成）。
- **无坐标信息**（docx 解析产物）：直接从 JSONL 的 heading/paragraph 结构
  构建 structured_lines 和标题候选。
"""

from __future__ import annotations

from collections import Counter
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Tuple

from pdf_layout import (
    add_visual_heading_scores,
    build_layout_block_details,
    build_structured_lines,
    compact_inline_spaces,
    enrich_sort_keys,
    filter_pdf_layout_noise,
    mark_catalog_blocks,
    mark_cover_title_blocks,
    mark_semantic_heading_blocks,
    mark_weak_visual_heading_blocks,
    normalize_text_key,
    repair_layout_paragraphs,
    reorder_parallel_heading_sections,
    sort_pdf_layout_blocks,
    split_parallel_heading_blocks,
    summarize_zones,
)


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------

def _as_float(value: object, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_int(value: object, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _get_nested(data: Dict[str, Any], *keys: str) -> Any:
    """按层级安全读取嵌套字典值。"""
    value: Any = data
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


# ---------------------------------------------------------------------------
# 检测
# ---------------------------------------------------------------------------

def is_jsonl_element_list(obj: Any) -> bool:
    """判断 *obj* 是否为 JSONL 元素数组。

    JSONL 元素需同时包含 ``type``（str）、``attrs``（dict）和 ``content``
    （list），至少 80% 的元素满足条件才认定为 JSONL 数组。
    """
    if not isinstance(obj, list) or len(obj) == 0:
        return False
    match_count = 0
    for item in obj:
        if (
            isinstance(item, dict)
            and isinstance(item.get("type"), str)
            and isinstance(item.get("attrs"), dict)
            and isinstance(item.get("content"), list)
        ):
            match_count += 1
    return match_count >= len(obj) * 0.8


def jsonl_items_have_coordinates(items: List[Dict[str, Any]]) -> bool:
    """判断 JSONL 元素中是否包含坐标信息。"""
    for item in items:
        coords = _get_nested(item, "attrs", "metadata", "coordinates")
        if isinstance(coords, dict) and coords.get("points"):
            return True
    return False


# ---------------------------------------------------------------------------
# 文本提取
# ---------------------------------------------------------------------------

def _extract_content_text(content: List[Dict[str, Any]]) -> str:
    """递归提取 JSONL ``content`` 数组中的文本。"""
    parts: List[str] = []
    for node in content:
        if not isinstance(node, dict):
            continue
        node_type = node.get("type", "")
        # 直接文本节点
        if node_type == "text" and isinstance(node.get("text"), str):
            parts.append(node["text"])
            continue
        # 嵌套 content（如 heading > content > text）
        nested = node.get("content")
        if isinstance(nested, list):
            parts.append(_extract_content_text(nested))
    return "".join(parts)


def _metadata(item: Dict[str, Any]) -> Dict[str, Any]:
    value = _get_nested(item, "attrs", "metadata")
    return value if isinstance(value, dict) else {}


def _metadata_value(item: Dict[str, Any], key: str) -> Any:
    meta = _metadata(item)
    if key in meta:
        return meta.get(key)
    attrs = item.get("attrs")
    if isinstance(attrs, dict):
        return attrs.get(key)
    return None


def _rows_to_markdown_table(rows: List[List[str]]) -> str:
    rows = [row for row in rows if any(str(cell).strip() for cell in row)]
    if not rows:
        return ""
    col_count = max(len(row) for row in rows)
    padded = [row + [""] * (col_count - len(row)) for row in rows]
    header = padded[0]
    body = padded[1:] or [[""] * col_count]

    def fmt(row: List[str]) -> str:
        return "| " + " | ".join(str(cell).replace("|", "\\|").strip() for cell in row) + " |"

    return "\n".join([fmt(header), fmt(["---"] * col_count), *[fmt(row) for row in body]])


class _HtmlTableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: List[List[str]] = []
        self._table_depth = 0
        self._current_row: Optional[List[str]] = None
        self._current_cell: Optional[List[str]] = None
        self._current_col = 0
        self._current_cell_col = 0
        self._current_colspan = 1
        self._current_rowspan = 1
        self._rowspans: Dict[int, int] = {}
        self._new_rowspans: Dict[int, int] = {}

    @staticmethod
    def _span_value(attrs: List[Tuple[str, Optional[str]]], name: str) -> int:
        for key, value in attrs:
            if key.lower() != name:
                continue
            try:
                return max(1, int(value or 1))
            except (TypeError, ValueError):
                return 1
        return 1

    def _fill_pending_rowspans(self) -> None:
        if self._current_row is None:
            return
        while self._rowspans.get(self._current_col, 0) > 0:
            self._current_row.append("")
            remaining = self._rowspans[self._current_col] - 1
            if remaining > 0:
                self._rowspans[self._current_col] = remaining
            else:
                self._rowspans.pop(self._current_col, None)
            self._current_col += 1

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag = tag.lower()
        if tag == "table":
            self._table_depth += 1
        elif tag == "tr" and self._table_depth > 0:
            self._current_row = []
            self._current_col = 0
            self._new_rowspans = {}
        elif tag in {"td", "th"} and self._current_row is not None:
            self._fill_pending_rowspans()
            self._current_cell = []
            self._current_cell_col = self._current_col
            self._current_colspan = self._span_value(attrs, "colspan")
            self._current_rowspan = self._span_value(attrs, "rowspan")
        elif tag == "br" and self._current_cell is not None:
            self._current_cell.append(" ")

    def handle_data(self, data: str) -> None:
        if self._current_cell is not None:
            self._current_cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"td", "th"} and self._current_cell is not None and self._current_row is not None:
            self._current_row.append(compact_inline_spaces("".join(self._current_cell).strip()))
            for _ in range(self._current_colspan - 1):
                self._current_row.append("")
            if self._current_rowspan > 1:
                for column in range(self._current_cell_col, self._current_cell_col + self._current_colspan):
                    self._new_rowspans[column] = max(self._new_rowspans.get(column, 0), self._current_rowspan - 1)
            self._current_col += self._current_colspan
            self._current_cell = None
        elif tag == "tr" and self._current_row is not None:
            max_pending_col = max(self._rowspans.keys(), default=-1)
            while self._current_col <= max_pending_col:
                if self._rowspans.get(self._current_col, 0) > 0:
                    self._fill_pending_rowspans()
                else:
                    self._current_col += 1
            if any(cell.strip() for cell in self._current_row):
                self.rows.append(self._current_row)
            for column, remaining in self._new_rowspans.items():
                self._rowspans[column] = max(self._rowspans.get(column, 0), remaining)
            self._current_row = None
            self._current_cell = None
        elif tag == "table" and self._table_depth > 0:
            self._table_depth -= 1


def _html_table_to_rows(html: str) -> List[List[str]]:
    parser = _HtmlTableParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        return []
    return parser.rows


def _table_text_from_metadata(item: Dict[str, Any]) -> str:
    html = _metadata_value(item, "text_as_html")
    if isinstance(html, str) and html.strip():
        rows = _html_table_to_rows(html)
        if rows:
            return _rows_to_markdown_table(rows)
    return ""


def _image_placeholder_from_metadata(item: Dict[str, Any]) -> str:
    caption = _metadata_value(item, "caption") or _metadata_value(item, "image_caption")
    caption_text = compact_inline_spaces(str(caption or "").strip())
    return f"[图片：{caption_text}]" if caption_text else "[图片：未识别到图注]"


def _jsonl_item_text(item_type: str, item: Dict[str, Any]) -> str:
    if item_type in {"table", "capturedTable"}:
        table_text = _table_text_from_metadata(item)
        if table_text:
            return table_text
    content = item.get("content")
    text = _extract_content_text(content).strip() if isinstance(content, list) else ""
    if text:
        return compact_inline_spaces(text)
    if item_type == "capturedImage":
        return _image_placeholder_from_metadata(item)
    return ""


def _jsonl_extra_fields(item: Dict[str, Any]) -> Dict[str, Any]:
    """保留平台 OCR 图文块的关键元信息，供诊断和后续增强使用。"""
    extras: Dict[str, Any] = {}
    for key in ("table_as_cells", "text_as_html", "image_path", "sfs", "caption", "image_caption"):
        value = _metadata_value(item, key)
        if value not in (None, "", [], {}):
            extras[key] = value
    if _metadata_value(item, "image_base64"):
        extras["has_image_base64"] = True
    return extras


JSONL_EXTRA_FIELD_KEYS = (
    "table_as_cells",
    "text_as_html",
    "image_path",
    "sfs",
    "caption",
    "image_caption",
    "has_image_base64",
)


def extract_text_from_jsonl_items(items: List[Dict[str, Any]]) -> str:
    """从 JSONL 元素列表提取纯文本（heading/paragraph 的 content text 拼接）。"""
    lines: List[str] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        item_type = str(item.get("type", ""))
        content = item.get("content")
        if not isinstance(content, list):
            continue
        text = _extract_content_text(content).strip()
        if not text:
            continue
        # 跳过纯图片块
        if item_type == "capturedImage":
            continue
        lines.append(text)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 直接构建路径（无坐标 — docx 解析产物）
# ---------------------------------------------------------------------------

# 标题层级 → 模拟字号（用于 visual_heading_score 一致性）
_LEVEL_FONT_SIZE = {1: 22.0, 2: 18.0, 3: 16.0, 4: 14.0}


def build_structured_lines_from_jsonl(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """直接从 JSONL 元素构建 structured_lines（无坐标场景）。

    heading 元素标记为 ``kind="semantic_heading"`` 并保留 level；
    paragraph 等元素标记为 ``kind="body"``。
    """
    structured: List[Dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        item_type = str(item.get("type", ""))
        text = _jsonl_item_text(item_type, item)
        if not text:
            continue
        if item_type == "heading":
            level = _as_int(_get_nested(item, "attrs", "level"), 2)
            structured.append({
                "text": text,
                "kind": "semantic_heading",
                "heading_level": level,
                "jsonl_type": "heading",
                "jsonl_level": level,
                "font_name_main": "jsonl_heading",
                "font_size_max": _LEVEL_FONT_SIZE.get(level, 12.0),
                "bold_signal": True,
                "visual_heading_score": 1.0,
            })
        else:
            structured.append({"text": text, "kind": _jsonl_kind(item_type), "jsonl_type": item_type, **_jsonl_extra_fields(item)})
    return structured


def build_title_candidates_from_jsonl(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """从 JSONL heading 元素提取标题候选。"""
    candidates: List[Dict[str, Any]] = []
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        item_type = str(item.get("type", ""))
        if item_type != "heading":
            continue
        content = item.get("content")
        if not isinstance(content, list):
            continue
        text = _extract_content_text(content).strip()
        if not text:
            continue
        level = _as_int(_get_nested(item, "attrs", "level"), 2)
        font_size = _LEVEL_FONT_SIZE.get(level, 12.0)
        candidates.append({
            "title": text,
            "level": level,
            "rule_level": 0,
            "kind": "semantic_heading",
            "source_type": "jsonl_heading",
            "jsonl_type": "heading",
            "jsonl_level": level,
            "page_number": _as_int(_get_nested(item, "attrs", "metadata", "page_number"), 1),
            "visual_heading_score": 1.0,
            "font_size_max": font_size,
            "font_size_avg": font_size,
            "font_name_main": "jsonl_heading",
            "bold_signal": True,
            "source_index": idx,
        })
    return candidates


# ---------------------------------------------------------------------------
# 版面管线路径（有坐标 — PDF 解析产物）
# ---------------------------------------------------------------------------

def _extract_bbox_from_points(points: Any) -> Optional[Tuple[float, float, float, float]]:
    """将 ``coordinates.points``（四角坐标）转换为 ``(x0, y0, x1, y1)``。"""
    if not isinstance(points, (list, tuple)) or len(points) < 2:
        return None
    xs: List[float] = []
    ys: List[float] = []
    for pt in points:
        if not isinstance(pt, (list, tuple)) or len(pt) < 2:
            continue
        xs.append(_as_float(pt[0]))
        ys.append(_as_float(pt[1]))
    if len(xs) < 2 or len(ys) < 2:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def _jsonl_kind(item_type: str) -> str:
    """JSONL type 映射为内部 block kind。"""
    if item_type == "heading":
        return "semantic_heading"
    if item_type in {"table", "capturedTable"}:
        return "table_text"
    if item_type == "capturedImage":
        return "figure_text"
    if item_type == "caption":
        return "figure_caption"
    return "body"


def _jsonl_visual_features(item_type: str, level: int = 0) -> Dict[str, Any]:
    """为 JSONL block 合成视觉特征。"""
    kind = _jsonl_kind(item_type)
    if kind == "semantic_heading":
        font_size = _LEVEL_FONT_SIZE.get(level, 14.0)
        return {
            "font_size_max": font_size,
            "font_size_avg": font_size,
            "font_name_main": "jsonl_heading",
            "font_flags": 0,
            "bold_signal": True,
            "color": None,
        }
    return {
        "font_size_max": 12.0,
        "font_size_avg": 12.0,
        "font_name_main": "jsonl",
        "font_flags": 0,
        "bold_signal": False,
        "color": None,
    }


def normalize_jsonl_blocks(items: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """将 JSONL 元素转换为 pdf_layout 兼容的 block 结构。

    仅含坐标信息的元素生成 block；无坐标的元素被跳过
    （由直接构建路径处理）。
    """
    blocks: List[Dict[str, Any]] = []
    skipped_no_coords = 0
    skipped_empty_text = 0
    type_counter: Counter[str] = Counter()
    page_dims: Dict[int, Tuple[float, float]] = {}

    for block_index, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        item_type = str(item.get("type", ""))
        type_counter[item_type] += 1

        text = _jsonl_item_text(item_type, item)
        if not text:
            skipped_empty_text += 1
            continue

        coords = _get_nested(item, "attrs", "metadata", "coordinates")
        points = coords.get("points") if isinstance(coords, dict) else None
        bbox = _extract_bbox_from_points(points)
        if bbox is None:
            skipped_no_coords += 1
            continue
        x0, y0, x1, y1 = bbox
        if x1 <= x0 or y1 <= y0:
            skipped_no_coords += 1
            continue

        page_number = _as_int(_get_nested(item, "attrs", "metadata", "page_number"), 1)
        # 确定页面尺寸
        if page_number not in page_dims:
            layout_w = _as_float(coords.get("layout_width")) if isinstance(coords, dict) else 0.0
            layout_h = _as_float(coords.get("layout_height")) if isinstance(coords, dict) else 0.0
            if layout_w <= 0:
                layout_w = max(x1, 595.0)
            if layout_h <= 0:
                layout_h = max(y1, 842.0)
            page_dims[page_number] = (layout_w, layout_h)
        page_width, page_height = page_dims[page_number]

        level = _as_int(_get_nested(item, "attrs", "level"), 0) if item_type == "heading" else 0
        visual = _jsonl_visual_features(item_type, level)

        blocks.append({
            "page_number": page_number,
            "block_index": block_index,
            "page_width": page_width,
            "page_height": page_height,
            "page_ratio": page_width / page_height if page_height else 0.0,
            "x0": x0,
            "y0": y0,
            "x1": x1,
            "y1": y1,
            "block_width": x1 - x0,
            "block_height": y1 - y0,
            "text": text,
            "raw_text": text,
            "normalized": normalize_text_key(text),
            "line_count": len([ln for ln in text.splitlines() if ln.strip()]),
            "jsonl_type": item_type,
            "jsonl_level": level,
            "kind": _jsonl_kind(item_type),
            **visual,
            **_jsonl_extra_fields(item),
        })

    page_stats = [
        {
            "page_number": page,
            "width": width,
            "height": height,
            "ratio": width / height if height else 0.0,
            "wide": bool(height and width / height > 1.30),
        }
        for page, (width, height) in sorted(page_dims.items())
    ]
    diagnostics = {
        "strategy": "jsonl_layout",
        "jsonl_element_count": len(items),
        "jsonl_text_block_count": len(blocks),
        "jsonl_skipped_empty_text_count": skipped_empty_text,
        "jsonl_skipped_no_coords_count": skipped_no_coords,
        "jsonl_type_counts": dict(type_counter),
        "page_count": len(page_stats),
        "wide_page_count": sum(1 for ps in page_stats if ps["wide"]),
        "block_count": len(blocks),
        "page_stats": page_stats,
    }
    return blocks, diagnostics


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------

def extract_jsonl_layout_text(
    items: List[Dict[str, Any]],
    return_blocks: bool = False,
    return_structured: bool = False,
):
    """从 JSONL 元素列表提取阅读顺序文本。

    委托 pdf_layout 管线完成排序、过滤和结构化输出。
    """
    blocks, diagnostics = normalize_jsonl_blocks(items)
    keyed_blocks = enrich_sort_keys(blocks)
    keyed_blocks, visual_stats = add_visual_heading_scores(keyed_blocks)

    # 过滤 header/footer 类型的 block（JSONL 通常不含，做防护）
    type_filtered: List[Dict[str, Any]] = []
    prefiltered_blocks: List[Dict[str, Any]] = []
    for block in keyed_blocks:
        if str(block.get("kind", "")).lower() in {"header", "footer"}:
            item = dict(block)
            item["filter_reason"] = f"jsonl_{block.get('kind')}"
            item.setdefault("sort_index", None)
            type_filtered.append(item)
        else:
            prefiltered_blocks.append(block)

    filtered_blocks, filter_stats, filtered_details = filter_pdf_layout_noise(
        prefiltered_blocks, include_details=True,
    )
    filtered_details.extend(type_filtered)
    sorted_blocks = sort_pdf_layout_blocks(filtered_blocks)
    sorted_blocks, parallel_split_stats = split_parallel_heading_blocks(sorted_blocks)
    ordered_blocks, parallel_stats = reorder_parallel_heading_sections(sorted_blocks)
    repaired_blocks, paragraph_stats = repair_layout_paragraphs(ordered_blocks)
    for block in repaired_blocks:
        if str(block.get("kind", "")) == "table_text":
            block["text"] = str(block.get("raw_text", block.get("text", "")) or "")
    repaired_blocks, catalog_stats = mark_catalog_blocks(repaired_blocks)
    repaired_blocks, cover_stats = mark_cover_title_blocks(repaired_blocks)
    repaired_blocks, semantic_stats = mark_semantic_heading_blocks(repaired_blocks)
    repaired_blocks, weak_visual_stats = mark_weak_visual_heading_blocks(repaired_blocks)

    block_details = build_layout_block_details(repaired_blocks, filtered_details)
    for detail in block_details:
        matching = next(
            (
                block for block in repaired_blocks
                if _as_int(block.get("sort_index"), -1) == _as_int(detail.get("sort_index"), -2)
            ),
            None,
        )
        if matching:
            detail["jsonl_type"] = matching.get("jsonl_type", "")
            detail["jsonl_level"] = matching.get("jsonl_level", 0)
            if str(matching.get("kind", "")) == "table_text":
                detail["text"] = matching.get("text", "")
                detail["raw_text"] = matching.get("raw_text", matching.get("text", ""))
            for key in JSONL_EXTRA_FIELD_KEYS:
                if key in matching:
                    detail[key] = matching[key]

    structured_lines = build_structured_lines(repaired_blocks)
    for line in structured_lines:
        matching = next(
            (
                block for block in repaired_blocks
                if _as_int(block.get("sort_index"), -1) == _as_int(line.get("sort_index"), -2)
            ),
            None,
        )
        if matching:
            if str(matching.get("kind", "")) == "table_text":
                line["text"] = matching.get("text", "")
            for key in ("jsonl_type", "jsonl_level", *JSONL_EXTRA_FIELD_KEYS):
                if key in matching:
                    line[key] = matching[key]
    lines = [
        str(block.get("text", "")).strip()
        for block in repaired_blocks
        if str(block.get("text", "")).strip()
        and str(block.get("kind", "body") or "body") != "cover_title"
    ]
    text = "\n".join(lines)

    diagnostics.update({
        "jsonl_layout_mode": "layout_pipeline",
        "filtered_header_footer_count": int(filter_stats.get("filtered_header_footer_count", 0)),
        "filtered_page_number_count": int(filter_stats.get("filtered_page_number_count", 0)),
        "filtered_vertical_decoration_count": int(filter_stats.get("filtered_vertical_decoration_count", 0)),
        "output_text_length": len(normalize_text_key(text)),
        **parallel_split_stats,
        **parallel_stats,
        **paragraph_stats,
        **catalog_stats,
        **cover_stats,
        **semantic_stats,
        **weak_visual_stats,
        **visual_stats,
        **summarize_zones(repaired_blocks),
    })

    if return_blocks and return_structured:
        return text, diagnostics, block_details, structured_lines
    if return_blocks:
        return text, diagnostics, block_details
    if return_structured:
        return text, diagnostics, structured_lines
    return text, diagnostics
