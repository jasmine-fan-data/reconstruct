"""局部 VL 增强策略。

本模块只处理结构化行、VL 页面结果和候选对象的纯数据转换。
远端调用、配置、文件写入仍由 gen_annotator.py 负责。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from annotator_rules import is_likely_body_sentence, titles_match
from title_pipeline import is_metric_or_table_like_heading


LOCAL_VL_PAGE_MULTIPLIER = 4
LOCAL_VL_ABSOLUTE_MAX_PAGES = 20
LOCAL_VL_TABLE_WITHOUT_HTML_PRIORITY = 400
LOCAL_VL_IMPORTANT_IMAGE_PLACEHOLDER_PRIORITY = 350
LOCAL_VL_IMAGE_WITHOUT_CAPTION_PRIORITY = 300
LOCAL_VL_IMAGE_PLACEHOLDER_PRIORITY = 200
LOCAL_VL_MIXED_VISUAL_CARD_PRIORITY = 100
IMPORTANT_VISUAL_PLACEHOLDER_TEXT = "[图片：该页包含图文内容，未能识别]"
MIN_PAGE_WIDTH_FOR_VISUAL_RATIO = 1000.0
MIN_PAGE_HEIGHT_FOR_VISUAL_RATIO = 800.0
LARGE_VISUAL_AREA_RATIO = 0.25
LARGE_VISUAL_WIDTH_RATIO = 0.45
LARGE_VISUAL_HEIGHT_RATIO = 0.25
SPARSE_VISUAL_PAGE_TEXT_LEN = 220

IGNORED_LINE_KINDS = {"catalog", "cover_title", "header", "footer", "decoration"}
VL_CONTENT_MERGE_KINDS = {"table_text", "figure_text"}
VISUAL_CONTEXT_KINDS = {"figure_text", "figure_caption", "table_text", *IGNORED_LINE_KINDS}
FIGURE_TABLE_TITLE_RE = re.compile(r"^\s*[图表]\s*\d+\s*[:：、.．-]")
PURE_SCALE_OR_YEAR_RE = re.compile(r"^[\d\s.,，:：~～%()+\-—年月/]+$")


def safe_int(value: object, fallback: int = 0) -> int:
    try:
        return int(value or fallback)
    except (TypeError, ValueError):
        return fallback


def safe_float(value: object, fallback: float = 0.0) -> float:
    try:
        return float(value if value is not None else fallback)
    except (TypeError, ValueError):
        return fallback


def is_image_placeholder_text(text: str) -> bool:
    compact = re.sub(r"\s+", "", str(text or ""))
    if not compact.startswith("["):
        return False
    has_image_word = "图片" in compact or "鍥剧墖" in compact
    has_missing_word = (
        "未识别" in compact
        or "未能识别" in compact
        or "鏈瘑" in compact
        or "鍥炬敞" in compact
    )
    return has_image_word and has_missing_word


def visual_item_box(item: Dict[str, Any]) -> Tuple[float, float, float, float]:
    return (
        safe_float(item.get("x0")),
        safe_float(item.get("y0")),
        safe_float(item.get("x1")),
        safe_float(item.get("y1")),
    )


def build_visual_page_context(lines: Optional[List[Dict[str, Any]]]) -> Dict[int, Dict[str, float]]:
    context: Dict[int, Dict[str, float]] = {}
    for item in lines or []:
        page_number = safe_int(item.get("page_number"), 0)
        if page_number <= 0:
            continue
        page = context.setdefault(
            page_number,
            {"max_x": 0.0, "max_y": 0.0, "body_text_len": 0.0, "image_placeholder_count": 0.0},
        )
        _x0, _y0, x1, y1 = visual_item_box(item)
        page["max_x"] = max(page["max_x"], x1)
        page["max_y"] = max(page["max_y"], y1)
        kind = str(item.get("kind", "") or "").lower()
        text = str(item.get("text", "") or "")
        if is_image_placeholder_text(text):
            page["image_placeholder_count"] += 1
        if kind not in VISUAL_CONTEXT_KINDS and not is_image_placeholder_text(text):
            page["body_text_len"] += len(re.sub(r"\s+", "", text))
    for page in context.values():
        page["page_width"] = max(page.pop("max_x", 0.0), MIN_PAGE_WIDTH_FOR_VISUAL_RATIO)
        page["page_height"] = max(page.pop("max_y", 0.0), MIN_PAGE_HEIGHT_FOR_VISUAL_RATIO)
    return context


def is_large_visual_item(item: Dict[str, Any], page_context: Optional[Dict[str, float]]) -> bool:
    x0, y0, x1, y1 = visual_item_box(item)
    width = max(0.0, x1 - x0)
    height = max(0.0, y1 - y0)
    if width <= 0 or height <= 0:
        return False
    page_width = max(safe_float((page_context or {}).get("page_width")), MIN_PAGE_WIDTH_FOR_VISUAL_RATIO)
    page_height = max(safe_float((page_context or {}).get("page_height")), MIN_PAGE_HEIGHT_FOR_VISUAL_RATIO)
    width_ratio = width / page_width
    height_ratio = height / page_height
    area_ratio = (width * height) / max(page_width * page_height, 1.0)
    return (
        area_ratio >= LARGE_VISUAL_AREA_RATIO
        or (width_ratio >= LARGE_VISUAL_WIDTH_RATIO and height_ratio >= LARGE_VISUAL_HEIGHT_RATIO)
    )


def normalize_visual_overlap_text(text: str) -> str:
    return re.sub(r"[\W_]+", "", str(text or ""))


def text_bigram_overlap(left: str, right: str) -> float:
    left_norm = normalize_visual_overlap_text(left)
    right_norm = normalize_visual_overlap_text(right)
    if len(left_norm) < 30 or len(right_norm) < 30:
        return 0.0
    if left_norm in right_norm or right_norm in left_norm:
        return 1.0
    left_grams = {left_norm[index:index + 2] for index in range(len(left_norm) - 1)}
    right_grams = {right_norm[index:index + 2] for index in range(len(right_norm) - 1)}
    if not left_grams or not right_grams:
        return 0.0
    return len(left_grams & right_grams) / max(min(len(left_grams), len(right_grams)), 1)


def overlaps_ocr_html_table(text: str, table_texts: List[str]) -> bool:
    return any(text_bigram_overlap(text, table_text) >= 0.55 for table_text in table_texts)


def has_complete_ocr_table(item: Dict[str, Any]) -> bool:
    return bool(item.get("text_as_html"))


def has_ocr_image_reference(item: Dict[str, Any]) -> bool:
    return bool(item.get("image_path") or item.get("sfs"))


def has_ocr_image_caption(item: Dict[str, Any]) -> bool:
    caption = item.get("caption") or item.get("image_caption")
    text = str(item.get("text", "") or "")
    return bool(caption) or ("未识别到图注" not in text and text.startswith("[图片：") and len(text) > len("[图片：]"))


def visual_enrichment_priority(item: Dict[str, Any], page_context: Optional[Dict[str, float]] = None) -> int:
    """返回局部 VL 图表增强优先级；0 表示不需要 VL。"""
    jsonl_type = str(item.get("jsonl_type", "") or "")
    kind = str(item.get("kind", "") or "").lower()
    text = re.sub(r"\s+", "", str(item.get("text", "") or ""))
    if jsonl_type in {"capturedTable", "table"} or kind == "table_text":
        return 0 if has_complete_ocr_table(item) else LOCAL_VL_TABLE_WITHOUT_HTML_PRIORITY
    if jsonl_type == "capturedImage" or kind == "figure_text":
        if has_ocr_image_reference(item) and has_ocr_image_caption(item):
            return 0
        if (
            is_image_placeholder_text(text)
            and is_large_visual_item(item, page_context)
            and safe_float((page_context or {}).get("body_text_len")) <= SPARSE_VISUAL_PAGE_TEXT_LEN
        ):
            return LOCAL_VL_IMPORTANT_IMAGE_PLACEHOLDER_PRIORITY
        if is_image_placeholder_text(text) and safe_float((page_context or {}).get("image_placeholder_count")) >= 2:
            return LOCAL_VL_IMAGE_PLACEHOLDER_PRIORITY
        if kind == "figure_text" and jsonl_type != "capturedImage" and item.get("filter_reason"):
            return 0
        if not text or "未识别到图注" in text or len(text) <= 8:
            return LOCAL_VL_IMAGE_WITHOUT_CAPTION_PRIORITY
        if text.startswith("[图片"):
            return LOCAL_VL_IMAGE_PLACEHOLDER_PRIORITY
        return LOCAL_VL_MIXED_VISUAL_CARD_PRIORITY
    if kind == "figure_caption":
        return 0
    return 0


def score_visual_enrichment_pages(structured_lines: Optional[List[Dict[str, Any]]]) -> List[Tuple[int, int]]:
    page_contexts = build_visual_page_context(structured_lines)
    page_priorities: Dict[int, int] = {}
    for item in structured_lines or []:
        page_number = safe_int(item.get("page_number"), 0)
        if page_number <= 0:
            continue
        priority = visual_enrichment_priority(item, page_contexts.get(page_number))
        if priority <= 0:
            continue
        page_priorities[page_number] = max(page_priorities.get(page_number, 0), priority)
    return sorted(page_priorities.items(), key=lambda item: (-item[1], item[0]))


def important_visual_pages_from_lines(structured_lines: Optional[List[Dict[str, Any]]]) -> set[int]:
    page_contexts = build_visual_page_context(structured_lines)
    important_pages: set[int] = set()
    for item in structured_lines or []:
        page_number = safe_int(item.get("page_number"), 0)
        if page_number <= 0:
            continue
        priority = visual_enrichment_priority(item, page_contexts.get(page_number))
        if priority >= LOCAL_VL_IMPORTANT_IMAGE_PLACEHOLDER_PRIORITY:
            important_pages.add(page_number)
    return important_pages


def select_vl_enrichment_pages(
    structured_lines: Optional[List[Dict[str, Any]]],
    candidates: List[Dict[str, Any]],
    max_pages: int = LOCAL_VL_ABSOLUTE_MAX_PAGES,
) -> List[int]:
    """选择需要局部 VL 增强的图表/图片页，并按信息缺失程度排序截断。"""
    del candidates
    if max_pages <= 0:
        return []
    return [page_number for page_number, _ in score_visual_enrichment_pages(structured_lines)[:max_pages]]


def is_ignored_vl_kind(kind: object) -> bool:
    return str(kind or "").lower() in {"header", "footer", "decoration"}


def is_noisy_vl_title(title: str) -> bool:
    """过滤不适合保底的 VL 标题噪声。"""
    compact = re.sub(r"\s+", "", title or "")
    if not compact:
        return True
    if re.fullmatch(r"[\u4e00-\u9fff]{2,4}分行", compact):
        return True
    if re.fullmatch(r"截至\d{4}年末", compact):
        return True
    if is_likely_body_sentence(title):
        return True
    return is_metric_or_table_like_heading({"title": title})


def filter_vl_candidates(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """过滤局部 VL 标题候选中的明显噪声。"""
    filtered: List[Dict[str, Any]] = []
    for candidate in candidates:
        title = str(candidate.get("title", "") or "").strip()
        if title and not is_noisy_vl_title(title):
            filtered.append(dict(candidate))
    return filtered


def merge_vl_candidates(
    candidates: List[Dict[str, Any]],
    vl_candidates: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], int]:
    """把 VL 候选追加到原候选，按标题去重。"""
    original_titles = [str(item.get("title", "") or "") for item in candidates]
    merged_candidates: List[Dict[str, Any]] = [dict(item) for item in candidates]
    page_sort_anchors = collect_page_sort_anchors(candidates)
    page_offsets: Dict[int, int] = {}
    added = 0
    for candidate in filter_vl_candidates(vl_candidates):
        title = str(candidate.get("title", "") or "").strip()
        if not title:
            continue
        matched_index = next(
            (index for index, existing in enumerate(original_titles) if titles_match(title, existing)),
            None,
        )
        enriched = dict(candidate)
        page_number = safe_int(enriched.get("page_number"), 0)
        if page_number > 0 and not has_sort_index(enriched):
            page_offsets[page_number] = page_offsets.get(page_number, 0) + 1
            enriched["sort_index"] = fallback_vl_sort_index(page_number, page_offsets[page_number], page_sort_anchors)
        if matched_index is None:
            merged_candidates.append(enriched)
            original_titles.append(title)
            added += 1
            continue
        if should_replace_catalog_vl_duplicate(merged_candidates[matched_index], enriched):
            merged_candidates[matched_index] = enriched
    return merged_candidates, added


def should_replace_catalog_vl_duplicate(existing: Dict[str, Any], candidate: Dict[str, Any]) -> bool:
    """Prefer body-page VL titles over same-name catalog-page VL titles."""
    if str(existing.get("source_type", "") or "") != "vl_page":
        return False
    if str(candidate.get("source_type", "") or "") != "vl_page":
        return False
    existing_page = safe_int(existing.get("page_number"), 0)
    candidate_page = safe_int(candidate.get("page_number"), 0)
    if existing_page <= 0 or candidate_page <= 0:
        return False
    return existing_page <= 3 < candidate_page


def has_sort_index(candidate: Dict[str, Any]) -> bool:
    try:
        float(candidate.get("sort_index"))  # type: ignore[arg-type]
        return True
    except (TypeError, ValueError):
        return False


def collect_page_sort_anchors(candidates: List[Dict[str, Any]]) -> Dict[int, Tuple[float, float]]:
    anchors: Dict[int, Tuple[float, float]] = {}
    for candidate in candidates:
        page_number = safe_int(candidate.get("page_number"), 0)
        if page_number <= 0:
            continue
        try:
            sort_index = float(candidate.get("sort_index"))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            continue
        if page_number not in anchors:
            anchors[page_number] = (sort_index, sort_index)
            continue
        current_min, current_max = anchors[page_number]
        anchors[page_number] = (min(current_min, sort_index), max(current_max, sort_index))
    return anchors


def fallback_vl_sort_index(page_number: int, page_offset: int, page_sort_anchors: Dict[int, Tuple[float, float]]) -> float:
    if page_number in page_sort_anchors:
        return page_sort_anchors[page_number][1] + page_offset
    previous_pages = [page for page in page_sort_anchors if page < page_number]
    next_pages = [page for page in page_sort_anchors if page > page_number]
    if previous_pages and next_pages:
        previous_sort = page_sort_anchors[max(previous_pages)][1]
        next_sort = page_sort_anchors[min(next_pages)][0]
        gap = max(1.0, next_sort - previous_sort)
        return previous_sort + min(float(page_offset), gap / 2)
    if previous_pages:
        return page_sort_anchors[max(previous_pages)][1] + page_offset
    if next_pages:
        return page_sort_anchors[min(next_pages)][0] - page_offset
    return float(page_number * 10000 + page_offset)


def is_vl_legend_or_axis_line(text: str) -> bool:
    value = str(text or "").strip()
    if not value:
        return True
    if PURE_SCALE_OR_YEAR_RE.match(value):
        return True
    bullet_text = re.sub(r"^[\-•·*]\s*", "", value).strip()
    if bullet_text != value and len(re.sub(r"\s+", "", bullet_text)) <= 40:
        return True
    compact = re.sub(r"\s+", "", value)
    if len(compact) <= 12 and re.search(r"(左轴|右轴|图例|单位|亿元|亿吨|万吨|增速|同比|累计|产量|消费量|%)", compact):
        return True
    return False


def clean_vl_figure_text(text: str) -> str:
    """去掉 VL 图解中重复的图题、图例、坐标轴和刻度噪声。"""
    kept: List[str] = []
    for raw_line in str(text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if FIGURE_TABLE_TITLE_RE.match(line):
            continue
        if is_vl_legend_or_axis_line(line):
            continue
        kept.append(line)
    return "\n".join(kept).strip()


def vl_page_visual_content_lines(page: Dict[str, object]) -> List[Dict[str, Any]]:
    """仅将 VL 图文增强块转成主链补充行，不合入普通正文。"""
    page_number = safe_int(page.get("page_number"), 0)
    lines: List[Dict[str, Any]] = []
    for block in page.get("content_blocks", []):
        if not isinstance(block, dict):
            continue
        kind = str(block.get("kind", "paragraph") or "paragraph").lower()
        if kind not in VL_CONTENT_MERGE_KINDS:
            continue
        text = str(block.get("text", "") or "").strip()
        if kind == "figure_text":
            text = clean_vl_figure_text(text)
        if not text:
            continue
        lines.append({
            "text": text,
            "kind": kind,
            "page_number": page_number,
            "source_type": "vl_page",
            "vl_kind": kind,
        })
    return lines


def is_ocr_image_placeholder(item: Dict[str, Any]) -> bool:
    kind = str(item.get("kind", "") or "").lower()
    jsonl_type = str(item.get("jsonl_type", "") or "")
    text = str(item.get("text", "") or "").strip()
    if jsonl_type != "capturedImage" and kind != "figure_text":
        return False
    if not (jsonl_type == "capturedImage" or item.get("image_path") or item.get("sfs")):
        return False
    return text.startswith("[") and "图片" in text and ("未识别" in text or "图注" in text)


def merge_vl_content_blocks(
    structured_lines: List[Dict[str, Any]],
    page_results: List[Dict[str, object]],
    evidence_lines: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[List[Dict[str, Any]], int]:
    """把 VL 图文块作为同页补充插入，不替换 OCR/PDF layout 正文。"""
    visual_lines_by_page: Dict[int, List[Dict[str, Any]]] = {}
    important_visual_pages = important_visual_pages_from_lines(list(structured_lines) + list(evidence_lines or []))
    existing_by_page: Dict[int, set[str]] = {}
    pages_with_ocr_html_table: set[int] = set()
    ocr_html_table_texts_by_page: Dict[int, List[str]] = {}
    structured_pages: set[int] = set()
    for item in structured_lines:
        page_number = safe_int(item.get("page_number"), 0)
        if page_number > 0:
            structured_pages.add(page_number)
            existing_by_page.setdefault(page_number, set()).add(str(item.get("text", "") or "").strip())
            if (
                str(item.get("kind", "") or "").lower() == "table_text"
                and str(item.get("jsonl_type", "") or "") == "capturedTable"
                and item.get("text_as_html")
            ):
                pages_with_ocr_html_table.add(page_number)
                table_text = str(item.get("text", "") or "").strip()
                if table_text:
                    ocr_html_table_texts_by_page.setdefault(page_number, []).append(table_text)

    for page in page_results:
        page_number = safe_int(page.get("page_number"), 0)
        if page_number <= 0:
            continue
        if page_number not in structured_pages:
            continue
        # 收集相邻页的已有 OCR 文本，用于过滤 VL 跨页读出的重复内容
        neighbor_texts: List[str] = []
        for neighbor_page in (page_number - 1, page_number + 1):
            for existing_text in existing_by_page.get(neighbor_page, set()):
                if existing_text:
                    neighbor_texts.append(existing_text)
        for line in vl_page_visual_content_lines(page):
            kind = str(line.get("kind", "") or "").lower()
            if kind == "table_text" and page_number in pages_with_ocr_html_table:
                continue
            text = str(line.get("text", "") or "").strip()
            if not text or text in existing_by_page.get(page_number, set()):
                continue
            if kind == "figure_text" and overlaps_ocr_html_table(text, ocr_html_table_texts_by_page.get(page_number, [])):
                continue
            # 过滤 VL 跨页读出的与相邻页 OCR 正文高度重叠的内容
            if kind in {"figure_text", "table_text"} and any(
                text_bigram_overlap(text, neighbor_text) >= 0.55
                for neighbor_text in neighbor_texts
            ):
                continue
            visual_lines_by_page.setdefault(page_number, []).append(line)
            existing_by_page.setdefault(page_number, set()).add(text)
        if page_number in important_visual_pages and not visual_lines_by_page.get(page_number):
            visual_lines_by_page.setdefault(page_number, []).append({
                "text": IMPORTANT_VISUAL_PLACEHOLDER_TEXT,
                "kind": "figure_text",
                "page_number": page_number,
                "source_type": "vl_page",
                "vl_kind": "figure_text",
            })
    if not visual_lines_by_page:
        return list(structured_lines), 0

    output: List[Dict[str, Any]] = []
    inserted_pages: set[int] = set()
    added_count = 0
    for index, item in enumerate(structured_lines):
        page_number = safe_int(item.get("page_number"), 0)
        if page_number > 0 and is_ocr_image_placeholder(item):
            page_lines = visual_lines_by_page.get(page_number, [])
            replacement_index = next(
                (line_index for line_index, line in enumerate(page_lines) if str(line.get("kind", "") or "") == "figure_text"),
                None,
            )
            if replacement_index is not None:
                replacement = dict(item)
                replacement.update(page_lines.pop(replacement_index))
                output.append(replacement)
                added_count += 1
                continue
        output.append(item)
        if page_number <= 0 or page_number in inserted_pages:
            continue
        is_last_on_page = not any(
            safe_int(other.get("page_number"), 0) == page_number
            for other in structured_lines[index + 1:]
        )
        if is_last_on_page:
            output.extend(visual_lines_by_page.get(page_number, []))
            added_count += len(visual_lines_by_page.get(page_number, []))
            inserted_pages.add(page_number)

    for page_number in sorted(set(visual_lines_by_page) - inserted_pages):
        output.extend(visual_lines_by_page[page_number])
        added_count += len(visual_lines_by_page[page_number])
    return output, added_count
