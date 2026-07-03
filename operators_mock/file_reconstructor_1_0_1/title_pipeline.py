"""标题候选筛选与层级后处理工具。

本模块只处理候选对象和标题层级结果，不访问文件、不调用远端模型。
gen_annotator.py 负责主流程编排，本模块负责把候选筛选和轻量版面
后处理逻辑集中维护，避免主流程类继续膨胀。
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple, Union

from annotator_rules import (
    MAX_HEADING_LEVEL,
    is_likely_body_sentence,
    normalize_title_text,
)


logger = logging.getLogger("gen_annotate_docs")

PDF_VISUAL_LEVEL_NORMALIZE_SCORE_THRESHOLD = 4.5
LLM_CANDIDATE_LIMIT = 100
LLM_RESERVED_JSONL_MAIN_LIMIT = 80
LLM_RESERVED_VL_PAGE_LIMIT = 3
LLM_CONTEXT_LIMIT = 50
PRE_ANCHOR_MAIN_HINT_LIMIT = 4
LOCAL_HEADING_DENSE_PAGE_THRESHOLD = 6
FRONT_MATTER_TITLE_TEXTS = {
    "目录",
    "联络人",
    "联系人",
    "其他联络人",
    "其他联系人",
    "联系方式",
}
LLM_STRONG_TITLE_PATTERNS = [
    re.compile(r"^\s*第[一二三四五六七八九十百千万0-9]+[章节篇部卷条款]"),
    re.compile(r"^\s*[一二三四五六七八九十百千万]+[、.]"),
    re.compile(r"^\s*[（(][一二三四五六七八九十百千万A-Za-z0-9]+[）)]"),
    re.compile(r"^\s*\d+(?:\.\d+)+[\s.)）、]*"),
]


def safe_int(value: object, fallback: int = 0) -> int:
    """安全转换整数，用于读取版面排序字段。"""
    try:
        return int(value or fallback)
    except (TypeError, ValueError):
        return fallback


def is_strong_title_candidate(title: str) -> bool:
    """返回候选对象是否带有明确的结构化标题标记。"""
    return any(pattern.search(title or "") for pattern in LLM_STRONG_TITLE_PATTERNS)


def is_jsonl_heading_candidate(candidate: Dict[str, Any]) -> bool:
    """判断候选是否来自 JSONL heading 元素。"""
    return (
        str(candidate.get("jsonl_type", "") or "") == "heading"
        or str(candidate.get("source_type", "") or "") == "jsonl_heading"
        or str(candidate.get("font_name_main", "") or "") == "jsonl_heading"
    )


def is_strong_jsonl_heading_candidate(candidate: Dict[str, Any]) -> bool:
    """判断候选是否是版面信号明确的 JSONL 标题。"""
    if not is_jsonl_heading_candidate(candidate):
        return False
    title = str(candidate.get("title", "") or "").strip()
    normalized = normalize_title_text(title)
    if not normalized or len(normalized) > 36:
        return False
    if re.search(r"[。！？!?；;]", title) or is_likely_body_sentence(title):
        return False
    try:
        visual_score = float(candidate.get("visual_heading_score", 0) or 0)
    except (TypeError, ValueError):
        visual_score = 0
    try:
        font_size = float(candidate.get("font_size_max", 0) or 0)
    except (TypeError, ValueError):
        font_size = 0
    return visual_score >= PDF_VISUAL_LEVEL_NORMALIZE_SCORE_THRESHOLD or font_size >= 16


def is_metric_or_table_like_heading(candidate: Dict[str, Any]) -> bool:
    """过滤指标值、金额、日期等表格型短文本。"""
    title = re.sub(r"\s+", "", str(candidate.get("title", "") or ""))
    if not title:
        return True
    if re.match(r"^\d+[.．、][^\d.．、%％]{2,}", title):
        return False
    if re.fullmatch(r"[\d,.，:%％亿万千百十元吨笔人次小时学时+-]+", title):
        return True
    if re.fullmatch(r"\d{4}年(?:\d{1,2}月)?", title):
        return True
    if re.search(r"\d", title) and len(re.findall(r"[\u4e00-\u9fffA-Za-z]", title)) <= 2:
        return True
    if re.fullmatch(r"[\d,.，:%％亿万千百十元吨笔人次小时学时万元亿元兆瓦时次tCOeCO2e+-]+", title, re.IGNORECASE):
        return True
    if re.fullmatch(r"\d+(?:\.\d+)?[%％]?[万亿千百十]?(?:元|吨|笔|人次|小时|学时|万元|亿元|兆瓦时|tCOe|CO2e)", title, re.IGNORECASE):
        return True
    if re.fullmatch(r"(?:\d+(?:\.\d+)?[万亿千百十]?(?:元|吨|笔|人次|小时|学时|万元|亿元|兆瓦时|次)|\d+(?:\.\d+)?[%％]){2,}", title):
        return True
    return False


def is_vl_figure_or_table_title(candidate: Dict[str, Any]) -> bool:
    if str(candidate.get("source_type", "") or "") != "vl_page":
        return False
    title = re.sub(r"\s+", "", str(candidate.get("title", "") or ""))
    return bool(re.match(r"^[图表]\d+[:：]", title))


def is_front_matter_title(candidate: Dict[str, Any]) -> bool:
    """过滤目录、联系人等报告前置信息标题，避免进入正文层级判定。"""
    title = str(candidate.get("title", "") or "").strip()
    normalized = normalize_title_text(title)
    if not normalized or len(normalized) > 8:
        return False
    return normalized in FRONT_MATTER_TITLE_TEXTS


def is_weak_paragraph_lead_candidate(candidate: Dict[str, Any]) -> bool:
    if str(candidate.get("source_type", "") or "") != "pdf_layout_weak_visual":
        return False
    if str(candidate.get("jsonl_type", "") or "") != "paragraph":
        return False
    title = str(candidate.get("title", "") or "").strip()
    if not title or is_strong_title_candidate(title):
        return False
    compact = re.sub(r"\s+", "", title)
    if title.endswith((",", "，", "、")):
        return True
    if len(compact) > 8 and re.search(r"[,，;；]", title):
        return True
    return is_likely_body_sentence(title)


def should_drop_llm_candidate(candidate: Dict[str, Any]) -> bool:
    return (
        is_front_matter_title(candidate)
        or is_vl_figure_or_table_title(candidate)
        or is_weak_paragraph_lead_candidate(candidate)
        or is_metric_or_table_like_heading(candidate)
    )


def is_reserved_jsonl_main_candidate(candidate: Dict[str, Any]) -> bool:
    """判断 JSONL heading 是否应保底进入 LLM 候选窗口。"""
    if not is_strong_jsonl_heading_candidate(candidate):
        return False
    if is_metric_or_table_like_heading(candidate):
        return False
    title = str(candidate.get("title", "") or "").strip()
    normalized = normalize_title_text(title)
    try:
        rule_level = int(candidate.get("rule_level", 0) or 0)
    except (TypeError, ValueError):
        rule_level = 0
    if re.search(r"(篇|章|部分|专题)$", normalized):
        return True
    if 1 <= rule_level <= 2:
        return True
    return False


def is_reserved_vl_page_candidate(candidate: Dict[str, Any]) -> bool:
    """判断局部 VL 候选是否值得预留少量 LLM 窗口。"""
    if str(candidate.get("source_type", "") or "") != "vl_page":
        return False
    if is_vl_figure_or_table_title(candidate):
        return False
    title = str(candidate.get("title", "") or "").strip()
    compact = re.sub(r"\s+", "", title)
    if not compact or len(compact) > 40:
        return False
    if is_metric_or_table_like_heading(candidate):
        return False
    if re.fullmatch(r"截至\d{4}年末", compact):
        return False
    if re.fullmatch(r"[\u4e00-\u9fff]{2,4}分行", compact):
        return False
    if re.search(r"[。！？!?；;]$", title) or is_likely_body_sentence(title):
        return False
    return True


def is_structural_vl_heading_candidate(candidate: Dict[str, Any]) -> bool:
    if not is_reserved_vl_page_candidate(candidate):
        return False
    if safe_int(candidate.get("page_number"), 0) <= 3:
        return False
    title = normalize_title_text(str(candidate.get("title", "") or ""))
    if len(title) > 12:
        return False
    return bool(re.search(r"(篇|章|部分|专题)$", title))


def title_candidate_score(candidate: Dict[str, Union[str, int, None]], index: int) -> int:
    """给标题候选打分，用于决定哪些候选优先送给 LLM。"""
    title = str(candidate.get("title", "") or "").strip()
    compact = re.sub(r"\s+", "", title)
    source_type = str(candidate.get("source_type", "") or "")
    try:
        visual_score = float(candidate.get("visual_heading_score", 0) or 0)
    except (TypeError, ValueError):
        visual_score = 0
    score = 0
    if is_strong_jsonl_heading_candidate(candidate):  # type: ignore[arg-type]
        score += 2200
    elif is_jsonl_heading_candidate(candidate):  # type: ignore[arg-type]
        score += 1500
    elif source_type in {"pdf_layout_visual", "pdf_layout_semantic_heading", "pdf_layout_weak_visual"}:
        score += 600
    elif is_reserved_vl_page_candidate(candidate):  # type: ignore[arg-type]
        score += 500
        if is_structural_vl_heading_candidate(candidate):  # type: ignore[arg-type]
            score += 80
    if is_strong_title_candidate(title):
        score += 1000
    try:
        rule_level = int(candidate.get("rule_level", 0) or 0)
    except (TypeError, ValueError):
        rule_level = 0
    if 1 <= rule_level <= MAX_HEADING_LEVEL:
        score += max(1, MAX_HEADING_LEVEL + 1 - rule_level) * 5

    length = len(compact)
    if length <= 30:
        score += 30
    elif length <= 50:
        score += 10
    elif length > 80:
        score -= 80
    elif length > 60:
        score -= 40

    punctuation_count = len(re.findall(r"[，,;；。！？!?]", title))
    score -= punctuation_count * 15
    if punctuation_count >= 2:
        score -= 30
    if title.endswith(("。", "！", "？", ".", "!", "?")):
        score -= 40
    if is_likely_body_sentence(title) and not is_strong_title_candidate(title):
        score -= 60
    if 4 <= length <= 24 and not re.search(r"[。！？!?；;]", title):
        score += 20
    if re.search(r"[,，、]", title) and length <= 24 and punctuation_count <= 1:
        score += 25
    if visual_score >= 2 and length <= 30 and not re.search(r"[。！？!?；;]", title):
        score += 25
    return score


def truncate_llm_context(value: object, limit: int = LLM_CONTEXT_LIMIT) -> str:
    """控制候选上下文长度，避免 prompt 过大影响层级判断。"""
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "..."


def refine_candidate_level_hint(candidate: Dict[str, Union[str, int, None]]) -> int:
    """基于版面信号给 LLM 一个参考层级，不覆盖规则初判。"""
    try:
        rule_level = int(candidate.get("rule_level", 0) or 0)
    except (TypeError, ValueError):
        rule_level = 0
    source_type = str(candidate.get("source_type", "") or "")
    if source_type == "docx_jsonl_heading":
        return 0
    jsonl_type = str(candidate.get("jsonl_type", "") or "")
    try:
        font_size = float(candidate.get("font_size_max", 0) or 0)
    except (TypeError, ValueError):
        font_size = 0
    try:
        visual_score = float(candidate.get("visual_heading_score", 0) or 0)
    except (TypeError, ValueError):
        visual_score = 0

    is_layout_heading = source_type == "jsonl_heading" or source_type.startswith("pdf_layout") or jsonl_type == "heading"
    if not is_layout_heading:
        return 0
    if is_reserved_jsonl_main_candidate(candidate):  # type: ignore[arg-type]
        return 1
    if font_size >= 22 or visual_score >= 6.0:
        return 1
    if font_size >= 16 or visual_score >= 2.5:
        return min(max(rule_level or 2, 1), 2)
    if source_type in {"pdf_layout_weak_visual", "pdf_layout_semantic_heading"}:
        return max(rule_level or 3, 2)
    return rule_level


def is_scope_strong_visual(candidate: Dict[str, Any]) -> bool:
    """判断候选是否有足够强的 JSONL/PDF 版面标题信号。"""
    if str(candidate.get("source_type", "") or "") == "docx_jsonl_heading":
        return False
    if not is_strong_jsonl_heading_candidate(candidate) or is_metric_or_table_like_heading(candidate):
        return False
    source_type = str(candidate.get("source_type", "") or "")
    jsonl_type = str(candidate.get("jsonl_type", "") or "")
    return source_type.startswith("pdf_layout") or source_type == "jsonl_heading" or jsonl_type == "heading"


def is_parallel_topic_title(candidate: Dict[str, Any]) -> bool:
    """判断候选是否像 A,B 形式的并列专题标题。"""
    if not is_strong_jsonl_heading_candidate(candidate):
        return False
    title = str(candidate.get("title", "") or "").strip()
    compact = re.sub(r"\s+", "", title)
    if not re.search(r"[,，]", compact):
        return False
    if len(re.findall(r"[,，]", compact)) != 1:
        return False
    left, right = re.split(r"[,，]", compact, maxsplit=1)
    return 2 <= len(left) <= 12 and 2 <= len(right) <= 12


def apply_section_scope_hints(
    candidates: List[Dict[str, Union[str, int, None]]],
    doc_uuid: str = "",
    file_name: str = "",
) -> List[Dict[str, Union[str, int, None]]]:
    """给 LLM 候选增加版面作用域提示，不直接改最终层级。"""
    enriched: List[Dict[str, Union[str, int, None]]] = [dict(candidate, section_scope_hint="") for candidate in candidates]
    if not enriched:
        return enriched

    strong_indexes = [index for index, candidate in enumerate(enriched) if is_scope_strong_visual(candidate)]  # type: ignore[arg-type]

    page_groups: Dict[object, List[int]] = {}
    for index in strong_indexes:
        page_key = enriched[index].get("page_number")
        page_groups.setdefault(page_key, []).append(index)
    for group in page_groups.values():
        if len(group) < 2:
            continue
        group.sort(key=lambda idx: safe_int(enriched[idx].get("sort_index"), idx))
        for index in group[1:]:
            enriched[index]["section_scope_hint"] = "local"

    parallel_indexes = [index for index, candidate in enumerate(enriched) if is_parallel_topic_title(candidate)]  # type: ignore[arg-type]
    parallel_indexes.sort(key=lambda idx: safe_int(enriched[idx].get("sort_index"), idx))
    parallel_group: List[int] = []
    for index in parallel_indexes:
        if not parallel_group:
            parallel_group = [index]
            continue
        prev = enriched[parallel_group[-1]]
        current = enriched[index]
        page_gap = abs(safe_int(current.get("page_number"), 0) - safe_int(prev.get("page_number"), 0))
        sort_gap = abs(safe_int(current.get("sort_index"), index) - safe_int(prev.get("sort_index"), parallel_group[-1]))
        if page_gap <= 2 and sort_gap <= 40:
            parallel_group.append(index)
            continue
        if len(parallel_group) >= 3:
            for group_index in parallel_group:
                enriched[group_index]["section_scope_hint"] = "parallel_topic"
        parallel_group = [index]
    if len(parallel_group) >= 3:
        for group_index in parallel_group:
            enriched[group_index]["section_scope_hint"] = "parallel_topic"

    first_strong_by_page = set()
    seen_pages = set()
    for index in strong_indexes:
        candidate = enriched[index]
        page_key = candidate.get("page_number")
        if page_key in seen_pages:
            continue
        seen_pages.add(page_key)
        first_strong_by_page.add(index)
    anchor_indexes = [
        index for index in strong_indexes
        if re.search(r"(篇|章|部分|专题)$", normalize_title_text(str(enriched[index].get("title", "") or "")))
    ]
    anchor_indexes.sort(key=lambda idx: safe_int(enriched[idx].get("sort_index"), idx))
    has_anchor_constraints = bool(anchor_indexes)
    if has_anchor_constraints:
        first_anchor_sort = safe_int(enriched[anchor_indexes[0]].get("sort_index"), anchor_indexes[0])
        for index in anchor_indexes:
            enriched[index]["section_scope_hint"] = "main"
        for index in strong_indexes:
            if index in anchor_indexes or enriched[index].get("section_scope_hint") == "parallel_topic":
                continue
            current_sort = safe_int(enriched[index].get("sort_index"), index)
            if current_sort > first_anchor_sort:
                enriched[index]["section_scope_hint"] = "local"
    for index in first_strong_by_page:
        if not enriched[index].get("section_scope_hint"):
            if has_anchor_constraints:
                current_sort = safe_int(enriched[index].get("sort_index"), index)
                if current_sort > first_anchor_sort:
                    continue
            enriched[index]["section_scope_hint"] = "main"

    if has_anchor_constraints:
        pre_anchor_first_indexes = [
            index for index in first_strong_by_page
            if safe_int(enriched[index].get("sort_index"), index) < first_anchor_sort
        ]
        pre_anchor_first_indexes.sort(key=lambda idx: safe_int(enriched[idx].get("sort_index"), idx))
        main_hint_count = 0
        previous_main_page = 0
        previous_main_dense = False
        for index in pre_anchor_first_indexes:
            if enriched[index].get("section_scope_hint") == "parallel_topic":
                continue
            page_number = safe_int(enriched[index].get("page_number"), 0)
            adjacent_to_previous_main = previous_main_page > 0 and page_number - previous_main_page <= 1
            if adjacent_to_previous_main and not previous_main_dense:
                enriched[index]["section_scope_hint"] = "local"
                continue
            if main_hint_count >= PRE_ANCHOR_MAIN_HINT_LIMIT:
                enriched[index]["section_scope_hint"] = "local"
                continue
            enriched[index]["section_scope_hint"] = "main"
            main_hint_count += 1
            previous_main_page = page_number
            previous_main_dense = len(page_groups.get(enriched[index].get("page_number"), [])) >= LOCAL_HEADING_DENSE_PAGE_THRESHOLD

    scope_counts = {"main": 0, "local": 0, "parallel_topic": 0}
    for candidate in enriched:
        scope = str(candidate.get("section_scope_hint", "") or "")
        if scope in scope_counts:
            scope_counts[scope] += 1
    if any(scope_counts.values()):
        logger.info(
            "task-[%s] %s section scope hints: main=%s local=%s parallel_topic=%s",
            doc_uuid,
            file_name,
            scope_counts["main"],
            scope_counts["local"],
            scope_counts["parallel_topic"],
        )
    return enriched


def prepare_llm_candidates(
    candidates: List[Dict[str, Union[str, int, None]]],
    doc_uuid: str = "",
    file_name: str = "",
) -> List[Dict[str, Union[str, int, None]]]:
    """去重、打分、截断 LLM 候选窗口，并保留少量高质量 VL 候选。"""
    candidates = [dict(candidate, layout_level_hint=refine_candidate_level_hint(candidate)) for candidate in candidates]
    candidates = apply_section_scope_hints(candidates, doc_uuid=doc_uuid, file_name=file_name)
    total_count = len(candidates)
    deduped: List[Tuple[int, int, Dict[str, Union[str, int, None]]]] = []
    seen_titles = set()
    duplicate_count = 0
    for index, candidate in enumerate(candidates):
        title = str(candidate.get("title", "") or "").strip()
        if should_drop_llm_candidate(candidate):  # type: ignore[arg-type]
            continue
        normalized = normalize_title_text(title) or re.sub(r"\s+", "", title)
        if not normalized:
            continue
        if normalized in seen_titles:
            duplicate_count += 1
            continue
        seen_titles.add(normalized)
        deduped.append((index, title_candidate_score(candidate, index), candidate))

    strong_candidates = [
        item for item in deduped
        if (
            is_strong_title_candidate(str(item[2].get("title", "") or ""))
            or is_jsonl_heading_candidate(item[2])  # type: ignore[arg-type]
            or str(item[2].get("source_type", "") or "") in {
                "pdf_layout_visual",
                "pdf_layout_semantic_heading",
                "pdf_layout_weak_visual",
            }
        )
    ]
    strong_jsonl_total = sum(1 for item in deduped if is_strong_jsonl_heading_candidate(item[2]))  # type: ignore[arg-type]
    first_strong_jsonl_by_page = set()
    seen_jsonl_pages = set()
    for item in deduped:
        candidate = item[2]
        if not is_strong_jsonl_heading_candidate(candidate) or is_metric_or_table_like_heading(candidate):  # type: ignore[arg-type]
            continue
        page_key = (candidate.get("page_number"), candidate.get("logical_page"))
        if page_key in seen_jsonl_pages:
            continue
        seen_jsonl_pages.add(page_key)
        first_strong_jsonl_by_page.add(item[0])

    reserved_jsonl_main = [
        item for item in deduped
        if is_reserved_jsonl_main_candidate(item[2]) or item[0] in first_strong_jsonl_by_page  # type: ignore[arg-type]
    ][:min(LLM_RESERVED_JSONL_MAIN_LIMIT, LLM_CANDIDATE_LIMIT)]
    reserved_vl_page = sorted(
        [
            item for item in deduped
            if is_reserved_vl_page_candidate(item[2])  # type: ignore[arg-type]
        ],
        key=lambda item: (-item[1], candidate_document_order_key(item[2], item[0])),
    )[:min(LLM_RESERVED_VL_PAGE_LIMIT, LLM_CANDIDATE_LIMIT)]
    reserved_indexes = {item[0] for item in reserved_jsonl_main + reserved_vl_page}
    weak_candidates = [
        item for item in deduped
        if (
            not is_strong_title_candidate(str(item[2].get("title", "") or ""))
            and not is_jsonl_heading_candidate(item[2])  # type: ignore[arg-type]
            and str(item[2].get("source_type", "") or "") not in {
                "pdf_layout_visual",
                "pdf_layout_semantic_heading",
                "pdf_layout_weak_visual",
            }
        )
    ]
    strong_candidates = [item for item in strong_candidates if item[0] not in reserved_indexes]
    weak_candidates = [item for item in weak_candidates if item[0] not in reserved_indexes]
    strong_candidates.sort(key=lambda item: (-item[1], item[0]))
    weak_candidates.sort(key=lambda item: (-item[1], item[0]))
    remaining_limit = max(0, LLM_CANDIDATE_LIMIT - len(reserved_jsonl_main) - len(reserved_vl_page))
    selected = reserved_jsonl_main + reserved_vl_page + (strong_candidates + weak_candidates)[:remaining_limit]
    selected.sort(key=lambda item: candidate_document_order_key(item[2], item[0]))

    selected_candidates = [item[2] for item in selected]
    logger.info(
        "task-[%s] %s llm candidate filter: original=%s deduped=%s selected=%s dropped=%s duplicates=%s strong_jsonl_total=%s reserved_jsonl_main=%s reserved_vl_page=%s",
        doc_uuid,
        file_name,
        total_count,
        len(deduped),
        len(selected_candidates),
        total_count - len(selected_candidates),
        duplicate_count,
        strong_jsonl_total,
        len(reserved_jsonl_main),
        len(reserved_vl_page),
    )
    return selected_candidates


def candidate_document_order_key(candidate: Dict[str, Any], fallback_index: int = 0) -> Tuple[int, float, int]:
    """按文档阅读位置排序候选，缺少版面位置时回退到原始候选顺序。"""
    try:
        sort_index = float(candidate.get("sort_index"))  # type: ignore[arg-type]
        return 0, sort_index, fallback_index
    except (TypeError, ValueError):
        pass
    page_number = safe_int(candidate.get("page_number"), 0)
    if page_number > 0:
        return 1, float(page_number * 10000), fallback_index
    return 2, float(fallback_index), fallback_index


def visual_font_group_key(font_size: object, font_name: object = "") -> Optional[Tuple[float, str]]:
    """把 PDF 视觉标题字号归入稳定分组。"""
    try:
        value = float(font_size or 0)
    except (TypeError, ValueError):
        return None
    if value <= 0:
        return None
    return round(value, 1), str(font_name or "").strip()


def _candidates_by_title(candidates: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    result: Dict[str, List[Dict[str, Any]]] = {}
    for candidate in candidates:
        title = str(candidate.get("title", "")).strip()
        if title:
            result.setdefault(normalize_title_text(title), []).append(candidate)
    return result


def normalize_visual_heading_levels(
    titles: List[Dict[str, Union[str, int]]],
    candidates: List[Dict[str, Any]],
    doc_uuid: str = "",
    file_name: str = "",
) -> List[Dict[str, Union[str, int]]]:
    """对同视觉样式的 PDF layout 标题做层级一致性修正。"""
    if not titles or not candidates:
        return titles

    candidates_by_title = _candidates_by_title(candidates)
    title_items = []
    for index, item in enumerate(titles):
        title = str(item.get("title", "")).strip()
        if not title:
            continue
        matches = candidates_by_title.get(normalize_title_text(title), [])
        candidate = matches[0] if matches else None
        if not candidate or is_jsonl_heading_candidate(candidate):
            continue
        source_type = str(candidate.get("source_type", ""))
        if source_type not in {"pdf_layout_visual", "pdf_layout_semantic_heading"}:
            continue
        try:
            visual_score = float(candidate.get("visual_heading_score", 0) or 0)
        except (TypeError, ValueError):
            visual_score = 0
        if visual_score < PDF_VISUAL_LEVEL_NORMALIZE_SCORE_THRESHOLD:
            continue
        font_key = visual_font_group_key(candidate.get("font_size_max", 0), candidate.get("font_name_main", ""))
        if font_key is None:
            continue
        try:
            level = int(item.get("level", 1))
        except (TypeError, ValueError):
            level = 1
        title_items.append({
            "index": index,
            "font_key": font_key,
            "group_key": (font_key, source_type, candidate.get("page_number"), candidate.get("logical_page"), candidate.get("zone_id")),
            "level": max(1, min(level, MAX_HEADING_LEVEL)),
        })

    groups: Dict[Tuple[Any, ...], List[Dict[str, Any]]] = {}
    for item in title_items:
        groups.setdefault(item["group_key"], []).append(item)

    normalized = [dict(item) for item in titles]
    adjusted_count = 0
    normalized_group_count = 0
    for _, group in groups.items():
        if len(group) < 2:
            continue
        levels = [int(item["level"]) for item in group]
        font_size = float(group[0]["font_key"][0])
        if font_size >= 22.0 and 1 in levels:
            target_level = 1
        else:
            target_level = min(levels)
            if font_size < 22.0 and target_level <= 1:
                target_level = 2
        normalized_group_count += 1
        for item in group:
            index = int(item["index"])
            current_level = int(normalized[index].get("level", 1))
            if current_level != target_level:
                normalized[index]["level"] = target_level
                adjusted_count += 1

    if normalized_group_count:
        logger.info(
            "task-[%s] %s visual heading level normalize: groups=%s adjusted=%s",
            doc_uuid,
            file_name,
            normalized_group_count,
            adjusted_count,
        )
    return normalized


def is_layout_heading_candidate(candidate: Optional[Dict[str, Any]]) -> bool:
    """判断候选是否来自 PDF/JSONL 版面标题。"""
    if not candidate:
        return False
    source_type = str(candidate.get("source_type", ""))
    if source_type == "docx_jsonl_heading":
        return False
    if source_type.startswith("pdf_layout") or source_type == "jsonl_heading":
        return True
    return str(candidate.get("jsonl_type", "")) == "heading"


def visual_sibling_heading_key(candidate: Optional[Dict[str, Any]]) -> Optional[Tuple[Any, ...]]:
    """生成保守的同视觉兄弟标题分组键。"""
    if not candidate or not is_layout_heading_candidate(candidate):
        return None
    source_type = str(candidate.get("source_type", "") or "")
    if source_type not in {"pdf_layout_visual", "pdf_layout_semantic_heading", "jsonl_heading"}:
        return None
    if str(candidate.get("section_scope_hint", "") or "") in {"local", "parallel_topic"}:
        return None
    try:
        visual_score = float(candidate.get("visual_heading_score", 0) or 0)
    except (TypeError, ValueError):
        visual_score = 0
    if visual_score < PDF_VISUAL_LEVEL_NORMALIZE_SCORE_THRESHOLD:
        return None
    font_key = visual_font_group_key(candidate.get("font_size_max", 0), candidate.get("font_name_main", ""))
    if font_key is None:
        return None
    try:
        layout_level_hint = int(candidate.get("layout_level_hint", 0) or 0)
    except (TypeError, ValueError):
        layout_level_hint = 0
    return source_type, font_key, layout_level_hint or 0


def constrain_local_heading_levels(
    titles: List[Dict[str, Union[str, int]]],
    candidates: List[Dict[str, Any]],
    doc_uuid: str = "",
    file_name: str = "",
) -> List[Dict[str, Union[str, int]]]:
    """约束局部标题误升，并保护明确编号的正文一级标题。"""
    if not titles or not candidates:
        return titles
    candidates_by_title: Dict[str, Dict[str, Any]] = {}
    for candidate in candidates:
        normalized = normalize_title_text(str(candidate.get("title", "")))
        if normalized and normalized not in candidates_by_title:
            candidates_by_title[normalized] = candidate

    constrained: List[Dict[str, Union[str, int]]] = []
    promoted_main = 0
    demoted_local = 0
    demoted_parallel = 0
    aligned_visual_sibling = 0
    title_candidates = [
        candidates_by_title.get(normalize_title_text(str(item.get("title", "") or "")))
        for item in titles
    ]
    for index, item in enumerate(titles):
        title = str(item.get("title", "") or "")
        normalized = normalize_title_text(title)
        candidate = title_candidates[index]
        result = dict(item)
        try:
            level = int(result.get("level", 1))
        except (TypeError, ValueError):
            level = 1
        is_primary_numbered = bool(
            re.match(
                r"^\s*(?:[一二三四五六七八九十百]+、|第[一二三四五六七八九十百0-9]+[章节篇部])",
                title,
            )
        )
        try:
            rule_level = int(candidate.get("rule_level", 0) or 0) if candidate else 0
        except (TypeError, ValueError):
            rule_level = 0
        try:
            layout_level_hint = int(candidate.get("layout_level_hint", 0) or 0) if candidate else 0
        except (TypeError, ValueError):
            layout_level_hint = 0
        scope = str(candidate.get("section_scope_hint", "") or "") if candidate else ""
        if (
            candidate
            and is_layout_heading_candidate(candidate)
            and rule_level == 1
            and is_primary_numbered
            and level != 1
        ):
            result["level"] = 1
            level = 1
            promoted_main += 1
        has_explicit_marker = is_strong_title_candidate(title) or bool(re.match(r"^\s*\d+[\.)）、]\s*", title))
        if candidate and is_structural_vl_heading_candidate(candidate) and level != 1:
            result["level"] = 1
            level = 1
            promoted_main += 1
        if (
            candidate
            and str(candidate.get("source_type", "") or "") == "vl_page"
            and not is_structural_vl_heading_candidate(candidate)
            and not is_primary_numbered
            and level <= 1
        ):
            result["level"] = 2
            level = 2
            demoted_local += 1
        has_child_structure = False
        if scope == "main" and level == 2:
            for next_index in range(index + 1, len(titles)):
                next_candidate = title_candidates[next_index]
                if next_candidate and str(next_candidate.get("section_scope_hint", "") or "") == "main":
                    break
                try:
                    next_level = int(titles[next_index].get("level", 1))
                except (TypeError, ValueError):
                    next_level = 1
                if next_level > level:
                    has_child_structure = True
                    break
        is_structural_anchor = bool(re.search(r"(篇|章|部分|专题)$", normalized))
        if (
            candidate
            and is_layout_heading_candidate(candidate)
            and scope == "main"
            and layout_level_hint == 1
            and rule_level <= 1
            and level == 2
            and (index == 0 or is_structural_anchor or has_child_structure)
        ):
            result["level"] = 1
            level = 1
            promoted_main += 1
        if (
            candidate
            and scope == "local"
            and is_layout_heading_candidate(candidate)
            and not has_explicit_marker
            and level <= 1
        ):
            result["level"] = 2
            level = 2
            demoted_local += 1
        if (
            candidate
            and scope == "parallel_topic"
            and is_layout_heading_candidate(candidate)
            and level <= 1
        ):
            result["level"] = 2
            demoted_parallel += 1
        constrained.append(result)

    def align_visual_siblings(segment_indexes: List[int]) -> None:
        nonlocal aligned_visual_sibling
        groups: Dict[Tuple[Any, ...], List[int]] = {}
        for item_index in segment_indexes:
            item = constrained[item_index]
            title = str(item.get("title", "") or "")
            if is_strong_title_candidate(title) or re.match(r"^\s*\d+[\.)）、]\s*", title):
                continue
            candidate = title_candidates[item_index]
            key = visual_sibling_heading_key(candidate)
            if key is None:
                continue
            groups.setdefault(key, []).append(item_index)
        for group in groups.values():
            if len(group) < 2:
                continue
            levels = []
            for item_index in group:
                try:
                    levels.append(int(constrained[item_index].get("level", 1)))
                except (TypeError, ValueError):
                    levels.append(1)
            target_level = max(2, min(levels))
            for item_index, current_level in zip(group, levels):
                if current_level > target_level:
                    constrained[item_index]["level"] = target_level
                    aligned_visual_sibling += 1

    current_segment: List[int] = []
    for index, item in enumerate(constrained):
        try:
            level = int(item.get("level", 1))
        except (TypeError, ValueError):
            level = 1
        if level <= 1:
            align_visual_siblings(current_segment)
            current_segment = []
            continue
        current_segment.append(index)
    align_visual_siblings(current_segment)

    if promoted_main or demoted_local or demoted_parallel or aligned_visual_sibling:
        logger.info(
            "task-[%s] %s layout heading level constrain: promoted_main=%s demoted_local=%s demoted_parallel=%s aligned_visual_sibling=%s",
            doc_uuid,
            file_name,
            promoted_main,
            demoted_local,
            demoted_parallel,
            aligned_visual_sibling,
        )
    return constrained


def is_preservable_weak_visual_candidate(candidate: Dict[str, Any]) -> bool:
    """判断弱视觉标题候选是否可在 LLM 丢弃后保守补回。"""
    if is_strong_jsonl_heading_candidate(candidate):
        return True
    source_type = str(candidate.get("source_type", ""))
    if source_type == "vl_page":
        return is_reserved_vl_page_candidate(candidate)
    if source_type not in {"jsonl_heading", "pdf_layout_weak_visual", "pdf_layout_visual", "pdf_layout_semantic_heading"}:
        return False
    title = str(candidate.get("title", "")).strip()
    normalized = normalize_title_text(title)
    if not normalized or len(normalized) > 36:
        return False
    if re.search(r"[。！？!?；;]", title):
        return False
    if is_likely_body_sentence(title):
        return False
    try:
        score = float(candidate.get("visual_heading_score", 0) or 0)
    except (TypeError, ValueError):
        score = 0
    if source_type == "pdf_layout_semantic_heading":
        return score >= 1.5
    if source_type == "pdf_layout_visual":
        try:
            font_size = float(candidate.get("font_size_max", 0) or 0)
        except (TypeError, ValueError):
            font_size = 0
        return score >= PDF_VISUAL_LEVEL_NORMALIZE_SCORE_THRESHOLD and font_size >= 14
    return score >= 1.5


def default_preserved_visual_level(candidate: Dict[str, Any]) -> int:
    """给被模型漏掉的 PDF 视觉标题一个保守默认层级。"""
    if str(candidate.get("source_type", "") or "") == "vl_page":
        try:
            rule_level = int(candidate.get("rule_level", 0) or 0)
        except (TypeError, ValueError):
            rule_level = 0
        return max(2, min(rule_level or 2, MAX_HEADING_LEVEL))
    try:
        layout_level = int(candidate.get("layout_level_hint", 0) or 0)
    except (TypeError, ValueError):
        layout_level = 0
    if 1 <= layout_level <= MAX_HEADING_LEVEL:
        return layout_level
    try:
        font_size = float(candidate.get("font_size_max", 0) or 0)
    except (TypeError, ValueError):
        font_size = 0
    if font_size >= 22:
        return 1
    return 2


def preserve_weak_visual_titles(
    titles: List[Dict[str, Union[str, int]]],
    candidates: List[Dict[str, Any]],
    doc_uuid: str = "",
    file_name: str = "",
) -> List[Dict[str, Union[str, int]]]:
    """把被 LLM 丢掉但版式明确的弱视觉短标题补回。"""
    if not titles or not candidates:
        return titles
    confirmed_by_title: Dict[str, List[Dict[str, Union[str, int]]]] = {}
    for item in titles:
        normalized = normalize_title_text(str(item.get("title", "")))
        if normalized:
            confirmed_by_title.setdefault(normalized, []).append(item)

    used = set()
    merged: List[Dict[str, Union[str, int]]] = []
    preserved_count = 0
    for candidate in candidates:
        title = str(candidate.get("title", "")).strip()
        normalized = normalize_title_text(title)
        if not normalized:
            continue
        confirmed_items = confirmed_by_title.get(normalized, [])
        if confirmed_items and normalized not in used:
            merged.append(dict(confirmed_items[0]))
            used.add(normalized)
            continue
        if is_preservable_weak_visual_candidate(candidate) and normalized not in used:
            level = default_preserved_visual_level(candidate)
            merged.append({"title": title, "level": max(1, min(level, MAX_HEADING_LEVEL))})
            used.add(normalized)
            preserved_count += 1

    for item in titles:
        normalized = normalize_title_text(str(item.get("title", "")))
        if normalized and normalized not in used:
            merged.append(dict(item))
            used.add(normalized)

    if preserved_count:
        logger.info("task-[%s] %s preserved visual titles: count=%s", doc_uuid, file_name, preserved_count)
    return merged
