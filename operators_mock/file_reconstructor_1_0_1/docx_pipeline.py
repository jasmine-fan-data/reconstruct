"""无层级 DOCX 的原生段落提取与 JSONL 标题融合。"""

from collections import defaultdict
import re
from typing import Any, Dict, List, Tuple

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH

from annotator_rules import (
    infer_title_level,
    is_likely_body_sentence,
    is_title_line,
    normalize_title_text,
)


def extract_docx_paragraphs(docx_path: str) -> List[Dict[str, Any]]:
    """一次性提取非空段落及标题判断需要的格式特征。"""
    document = Document(docx_path)
    paragraphs: List[Dict[str, Any]] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        runs = [run for run in paragraph.runs if run.text.strip()]
        font_sizes = [run.font.size.pt for run in runs if run.font.size]
        paragraphs.append({
            "text": text,
            "style_name": paragraph.style.name or "",
            "bold": any(run.bold for run in runs),
            "font_size": max(font_sizes) if font_sizes else None,
            "alignment": paragraph.alignment,
            "sort_index": len(paragraphs),
        })
    return paragraphs


def build_docx_structured_lines(paragraphs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """按 DOCX 原始段落顺序构造正文结构行。"""
    return [
        {
            "text": str(paragraph.get("text", "")).strip(),
            "kind": paragraph.get("kind", "body"),
            "sort_index": paragraph.get("sort_index", index),
            "source_type": "docx_native",
        }
        for index, paragraph in enumerate(paragraphs)
        if str(paragraph.get("text", "")).strip() and paragraph.get("kind") != "cover_title"
    ]


def extract_document_title(paragraphs: List[Dict[str, Any]]) -> str:
    """从已提取段落中读取 Word Title/标题样式的文章总标题。"""
    for paragraph in paragraphs:
        style_name = str(paragraph.get("style_name", "")).strip().lower()
        if style_name in {"title", "标题", "标题 title"}:
            paragraph["kind"] = "cover_title"
            return str(paragraph.get("text", "")).strip()
    return extract_opening_multiline_document_title(paragraphs)


def extract_opening_multiline_document_title(paragraphs: List[Dict[str, Any]]) -> str:
    """识别 DOCX 开头连续多行总标题，并将对应段落标记为 cover_title。"""
    if not paragraphs:
        return ""
    font_sizes = [paragraph.get("font_size") for paragraph in paragraphs if paragraph.get("font_size")]
    avg_font_size = sum(font_sizes) / len(font_sizes) if font_sizes else None
    first_section_index = next(
        (
            index
            for index, paragraph in enumerate(paragraphs)
            if infer_title_level(str(paragraph.get("text", "")).strip()) > 0
        ),
        len(paragraphs),
    )
    scan_limit = min(5, first_section_index, len(paragraphs))
    title_indexes: List[int] = []
    for index in range(scan_limit):
        paragraph = paragraphs[index]
        text = str(paragraph.get("text", "")).strip()
        if not is_opening_document_title_line(text, paragraph, avg_font_size):
            break
        title_indexes.append(index)
        if len(title_indexes) >= 3:
            break

    if not title_indexes:
        return ""
    for index in title_indexes:
        paragraphs[index]["kind"] = "cover_title"
    return "\n".join(str(paragraphs[index].get("text", "")).strip() for index in title_indexes)


def is_opening_document_title_line(text: str, paragraph: Dict[str, Any], avg_font_size: float | None) -> bool:
    compact = re.sub(r"\s+", "", text or "")
    if len(compact) < 2 or len(compact) > 40:
        return False
    if infer_title_level(text) > 0 or is_likely_body_sentence(text):
        return False
    style_name = str(paragraph.get("style_name", "")).strip().lower()
    style_signal = style_name not in {"", "normal", "正文"}
    size = paragraph.get("font_size")
    size_signal = bool(avg_font_size and size and size >= avg_font_size + 1)
    alignment_signal = paragraph.get("alignment") == WD_ALIGN_PARAGRAPH.CENTER
    return bool(paragraph.get("bold") or style_signal or size_signal or alignment_signal)


def extract_heading_toc(paragraphs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """从已提取段落的 Heading 样式构造标题层级列表。"""
    heading_patterns = [
        (r"(heading|标题)[ _]1", 1),
        (r"(heading|标题)[ _]2", 2),
        (r"(heading|标题)[ _]3", 3),
        (r"(heading|标题)[ _]4", 4),
        (r"(heading|标题)[ _]5", 5),
        (r"(heading|标题)[ _]6", 6),
    ]
    toc: List[Dict[str, Any]] = []
    for paragraph in paragraphs:
        text = str(paragraph.get("text", "")).strip()
        if not text or re.search(r".*\t.*\d+$", text) or re.fullmatch(r"\d+", text):
            continue
        style_name = str(paragraph.get("style_name", "")).lower()
        for pattern, level in heading_patterns:
            if re.search(pattern, style_name):
                toc.append({"title": text, "level": level})
                break
    return toc


def build_native_title_candidates(paragraphs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """复用通用标题规则，从 DOCX 原生段落召回标题候选。"""
    texts = [str(paragraph.get("text", "")).strip() for paragraph in paragraphs]
    font_sizes = [paragraph.get("font_size") for paragraph in paragraphs if paragraph.get("font_size")]
    avg_font_size = sum(font_sizes) / len(font_sizes) if font_sizes else None
    has_primary_markers = any(
        re.match(r"^[一二三四五六七八九十百]+[、.]", text)
        for text in texts
    )
    candidates: List[Dict[str, Any]] = []

    for index, paragraph in enumerate(paragraphs):
        if paragraph.get("kind") == "cover_title":
            continue
        text = texts[index]
        prev_line = texts[index - 1] if index > 0 else ""
        next_line = texts[index + 1] if index + 1 < len(texts) else ""
        rule_level = infer_title_level(text, prefer_nested_numeric=has_primary_markers)
        style_name = str(paragraph.get("style_name", ""))
        normalized_style = style_name.lower()
        style_signal = normalized_style not in {"normal", "正文", ""}
        font_size = paragraph.get("font_size")
        size_signal = bool(avg_font_size and font_size and font_size >= avg_font_size + 1)

        if is_likely_body_sentence(text):
            continue
        if rule_level <= 0 and not (
            is_title_line(text, prev_line, next_line)
            or paragraph.get("bold")
            or style_signal
            or size_signal
        ):
            continue
        if normalized_style in {"normal", "正文", ""} and not (
            paragraph.get("bold") or style_signal or size_signal
        ) and rule_level <= 0:
            continue

        candidates.append(_candidate_from_paragraph(
            paragraphs,
            texts,
            index,
            rule_level=rule_level or 1,
            source_type="docx_native",
        ))
    return candidates


def merge_jsonl_heading_candidates(
    paragraphs: List[Dict[str, Any]],
    native_candidates: List[Dict[str, Any]],
    jsonl_candidates: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """将 JSONL heading 作为证据合并到唯一匹配的 DOCX 段落。"""
    paragraph_indexes: Dict[str, List[int]] = defaultdict(list)
    for index, paragraph in enumerate(paragraphs):
        if paragraph.get("kind") == "cover_title":
            continue
        normalized = normalize_title_text(str(paragraph.get("text", "")))
        if normalized:
            paragraph_indexes[normalized].append(index)

    candidates_by_index: Dict[int, Dict[str, Any]] = {}
    texts = [str(paragraph.get("text", "")).strip() for paragraph in paragraphs]
    for candidate in native_candidates:
        try:
            index = int(candidate.get("sort_index"))
        except (TypeError, ValueError):
            continue
        candidates_by_index[index] = dict(candidate)

    stats = {"matched": 0, "added": 0, "merged": 0, "unmatched": 0, "ambiguous": 0}
    for jsonl_candidate in jsonl_candidates:
        normalized = normalize_title_text(str(jsonl_candidate.get("title", "")))
        matches = paragraph_indexes.get(normalized, [])
        if not matches:
            stats["unmatched"] += 1
            continue
        if len(matches) != 1:
            stats["ambiguous"] += 1
            continue

        index = matches[0]
        stats["matched"] += 1
        if index in candidates_by_index:
            candidate = candidates_by_index[index]
            candidate["source_type"] = "docx_jsonl_heading"
            candidate["jsonl_type"] = "heading"
            stats["merged"] += 1
        else:
            candidate = _candidate_from_paragraph(
                paragraphs,
                texts,
                index,
                rule_level=infer_title_level(texts[index]),
                source_type="docx_jsonl_heading",
            )
            candidate["jsonl_type"] = "heading"
            candidates_by_index[index] = candidate
            stats["added"] += 1

    return [candidates_by_index[index] for index in sorted(candidates_by_index)], stats


def _candidate_from_paragraph(
    paragraphs: List[Dict[str, Any]],
    texts: List[str],
    index: int,
    *,
    rule_level: int,
    source_type: str,
) -> Dict[str, Any]:
    return {
        "title": texts[index],
        "rule_level": rule_level,
        "context_before": texts[index - 1] if index > 0 else "",
        "context_after": texts[index + 1] if index + 1 < len(texts) else "",
        "source_type": source_type,
        "page_number": None,
        "bbox": None,
        "style_name": paragraphs[index].get("style_name", ""),
        "font_size_max": paragraphs[index].get("font_size"),
        "bold_signal": bool(paragraphs[index].get("bold")),
        "sort_index": paragraphs[index].get("sort_index", index),
    }
