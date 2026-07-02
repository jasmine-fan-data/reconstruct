"""局部 VL 增强策略。

本模块只处理结构化行、VL 页面结果和候选对象的纯数据转换。
远端调用、配置、文件写入仍由 gen_annotator.py 负责。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from annotator_rules import is_likely_body_sentence, titles_match
from title_pipeline import is_metric_or_table_like_heading


LOCAL_VL_MAX_PAGES = 5
LOCAL_VL_MIN_PROBLEM_SCORE = 3
LOCAL_VL_SHORT_PAGE_TEXT_LEN = 80
LOCAL_VL_EMPTY_PAGE_TEXT_LEN = 20
LOCAL_VL_BODY_SUPPLEMENT_TEXT_LEN = 80

IGNORED_LINE_KINDS = {"catalog", "cover_title", "header", "footer", "decoration"}
INFORMATIVE_VL_KINDS = {"paragraph", "list_item", "table_text", "figure_text", "figure_caption", "title"}


def safe_int(value: object, fallback: int = 0) -> int:
    try:
        return int(value or fallback)
    except (TypeError, ValueError):
        return fallback


def page_text_lengths(structured_lines: List[Dict[str, Any]]) -> Dict[int, int]:
    """按页统计有效文本长度，供局部 VL 判断是否需要补正文。"""
    lengths: Dict[int, int] = {}
    for item in structured_lines:
        page_number = safe_int(item.get("page_number"), 0)
        if page_number <= 0:
            continue
        kind = str(item.get("kind", "body") or "body").lower()
        if kind in IGNORED_LINE_KINDS:
            continue
        text = re.sub(r"\s+", "", str(item.get("text", "") or ""))
        lengths[page_number] = lengths.get(page_number, 0) + len(text)
    return lengths


def collect_page_stats(
    structured_lines: Optional[List[Dict[str, Any]]],
    candidates: List[Dict[str, Any]],
) -> Dict[int, Dict[str, int]]:
    """统计每页文本、短块、图表特征和标题数量。"""
    page_stats: Dict[int, Dict[str, int]] = {}
    if not structured_lines:
        return page_stats
    for item in structured_lines:
        page_number = safe_int(item.get("page_number"), 0)
        if page_number <= 0:
            continue
        kind = str(item.get("kind", "body") or "body").lower()
        if kind in IGNORED_LINE_KINDS:
            continue
        text = str(item.get("text", "") or "").strip()
        compact = re.sub(r"\s+", "", text)
        if not compact:
            continue
        stats = page_stats.setdefault(
            page_number,
            {"text_len": 0, "block_count": 0, "short_block_count": 0, "table_or_figure_count": 0, "title_count": 0},
        )
        stats["text_len"] += len(compact)
        stats["block_count"] += 1
        if len(compact) <= 12:
            stats["short_block_count"] += 1
        if kind in {"table_text", "figure_text", "figure_caption"} or re.search(r"(图|表|资料来源|单位[:：]|亿元|%)", compact):
            stats["table_or_figure_count"] += 1

    for candidate in candidates:
        page_number = safe_int(candidate.get("page_number"), 0)
        if page_number in page_stats:
            page_stats[page_number]["title_count"] += 1
    return page_stats


def select_local_vl_pages(
    structured_lines: Optional[List[Dict[str, Any]]],
    candidates: List[Dict[str, Any]],
    max_pages: int = LOCAL_VL_MAX_PAGES,
) -> List[int]:
    """选择少量疑似图文/列表/缺文本问题页，避免全量 VL。"""
    scored_pages: List[Tuple[int, int]] = []
    for page_number, stats in collect_page_stats(structured_lines, candidates).items():
        if stats["block_count"] <= 1 and stats["title_count"] > 0 and stats["table_or_figure_count"] == 0:
            continue
        score = 0
        if stats["text_len"] < LOCAL_VL_EMPTY_PAGE_TEXT_LEN:
            score += 5
        elif stats["text_len"] < LOCAL_VL_SHORT_PAGE_TEXT_LEN:
            score += 3
        if stats["title_count"] == 0 and stats["block_count"] >= 2:
            score += 2
        if stats["short_block_count"] >= 3:
            score += 2
        elif stats["short_block_count"] >= 2:
            score += 1
        score += min(stats["table_or_figure_count"], 3)
        if score >= LOCAL_VL_MIN_PROBLEM_SCORE:
            scored_pages.append((page_number, score))
    scored_pages.sort(key=lambda item: (-item[1], item[0]))
    return [page_number for page_number, _ in scored_pages[:max_pages]]


def is_ignored_vl_kind(kind: object) -> bool:
    return str(kind or "").lower() in {"header", "footer", "decoration"}


def build_text_from_vl_pages(page_results: List[Dict[str, object]]) -> str:
    """把 VL 返回的 content_blocks 重组回连续正文文本。"""
    lines: List[str] = []
    for page in sorted(page_results, key=lambda item: safe_int(item.get("page_number"), 0)):
        for block in page.get("content_blocks", []):
            if not isinstance(block, dict) or is_ignored_vl_kind(block.get("kind")):
                continue
            text = str(block.get("text", "")).strip()
            if text:
                lines.append(text)
    return "\n".join(lines)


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
        if title and not any(titles_match(title, existing) for existing in original_titles):
            enriched = dict(candidate)
            page_number = safe_int(enriched.get("page_number"), 0)
            if page_number > 0 and not has_sort_index(enriched):
                page_offsets[page_number] = page_offsets.get(page_number, 0) + 1
                enriched["sort_index"] = fallback_vl_sort_index(page_number, page_offsets[page_number], page_sort_anchors)
            merged_candidates.append(enriched)
            original_titles.append(title)
            added += 1
    return merged_candidates, added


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


def vl_page_to_structured_lines(page: Dict[str, object]) -> List[Dict[str, Any]]:
    """将单页 VL content_blocks 转成主链 structured_lines。"""
    page_number = safe_int(page.get("page_number"), 0)
    lines: List[Dict[str, Any]] = []
    for block in page.get("content_blocks", []):
        if not isinstance(block, dict):
            continue
        kind = str(block.get("kind", "paragraph") or "paragraph").lower()
        if is_ignored_vl_kind(kind):
            continue
        text = str(block.get("text", "") or "").strip()
        if not text:
            continue
        line_kind = "title" if kind == "title" else "body"
        lines.append({"text": text, "kind": line_kind, "page_number": page_number, "source_type": "vl_page", "vl_kind": kind})
    return lines


def supplement_short_pages_with_vl(
    structured_lines: List[Dict[str, Any]],
    page_results: List[Dict[str, object]],
) -> Tuple[List[Dict[str, Any]], int]:
    """仅当原页文本极短时，补充 VL 正文内容。"""
    replacements: Dict[int, List[Dict[str, Any]]] = {}
    for page in page_results:
        page_number = safe_int(page.get("page_number"), 0)
        if page_number <= 0:
            continue
        new_lines = vl_page_to_structured_lines(page)
        if new_lines:
            replacements[page_number] = new_lines
    if not replacements:
        return list(structured_lines), 0

    output: List[Dict[str, Any]] = []
    replaced_pages = set()
    added_body_pages = 0
    for item in structured_lines:
        page_number = safe_int(item.get("page_number"), 0)
        if page_number not in replacements:
            output.append(item)
            continue
        if page_number in replaced_pages:
            continue
        output.extend(replacements[page_number])
        replaced_pages.add(page_number)
        added_body_pages += 1
    for page_number in sorted(set(replacements) - replaced_pages):
        output.extend(replacements[page_number])
        added_body_pages += 1
    return output, added_body_pages
