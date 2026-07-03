"""面向文本层 PDF 的轻量版面抽取能力。

本模块不接 OCR，也不调用远端模型。它通过 PyMuPDF 读取 PDF 自带文本层，
保留文本块坐标信息，过滤研报/年报中常见的页眉页脚、页码和装饰噪声，
并为宽页、双页展开等复杂版式输出更接近阅读顺序的纯文本。
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any, Dict, Iterable, List, Tuple


WIDE_PAGE_RATIO = 1.30
COMPLEX_WIDE_PAGE_RATIO = 0.30
MIN_COMPLEX_WIDE_PAGES = 3
MIN_TEXT_BLOCK_CHARS = 2
HEADER_FOOTER_SCAN_FRACTION = 0.10
REPEATED_EDGE_MIN_PAGES = 3
REPEATED_EDGE_MIN_RATIO = 0.30
ZONE_MERGE_HEIGHT_MULTIPLIER = 0.8
ZONE_MIN_MERGE_THRESHOLD = 4.0
ZONE_MAX_MERGE_THRESHOLD = 28.0
COLUMN_MIN_BLOCKS = 3
MAX_LOCAL_COLUMNS = 4
MULTI_COLUMN_MIN_BLOCKS = 2
COLUMN_BOUNDARY_MIN_RATIO = 0.12
CROSS_COLUMN_WIDTH_RATIO = 0.72
CATALOG_SCAN_PAGE_LIMIT = 10
CATALOG_MIN_ITEM_COUNT = 3
CATALOG_MIN_ITEM_RATIO = 0.45
VISUAL_HEADING_FONT_DELTA = 2.0
VISUAL_HEADING_SCORE_THRESHOLD = 3.0
WEAK_VISUAL_HEADING_SCORE = 1.5
COVER_TITLE_SCAN_PAGE_LIMIT = 2
COVER_TITLE_MIN_FONT_SIZE = 18.0
CATALOG_HEADING_KEYS = {"\u76ee\u5f55", "contents", "content"}
CATALOG_LEADER_RE = re.compile(r"(?:\.{2,}|\u2026{2,}|\u00b7{2,}|-{2,}|_{2,}|\t)\s*\d{1,4}\s*$")
SENTENCE_MARK_RE = re.compile(r"[\u3002\uff01\uff1f!?]")
SENTENCE_END_CHARS = "。！？；：.!?;:"
STRUCTURAL_START_PATTERN = re.compile(
    r"^\s*(?:"
    r"第[一二三四五六七八九十百千万0-9]+[章节篇部]|"
    r"[一二三四五六七八九十百千万]+、|"
    r"[（(][一二三四五六七八九十百千万0-9]+[）)]|"
    r"\d+(?:\.\d+){0,4}[、.．]\s*|"
    r"[A-Z][、.．]\s*"
    r")"
)
FIGURE_TABLE_START_PATTERN = re.compile(r"^\s*(?:图|表|注[:：]|资料来源[:：]|数据来源[:：]|来源[:：])")
METRIC_LIKE_PATTERN = re.compile(
    r"(?:\d|%|％|亿元|万元|元|亿|万|bp|BP|pct|同比|环比|CAGR|ROE|ROA|EPS|PE|PB)"
)
INLINE_SPACE_PATTERN = re.compile(r"[ \t]+")
SHORT_HEADING_KEYWORDS = (
    "\u81f4\u8f9e",
    "\u8bf4\u660e",
    "\u7b80\u4ecb",
    "\u6982\u51b5",
    "\u539f\u5219",
    "\u8303\u56f4",
    "\u65b9\u9488",
    "\u6307\u6807",
    "\u76ee\u6807",
    "\u7ba1\u7406",
    "\u6cbb\u7406",
    "\u67b6\u6784",
    "\u6218\u7565",
    "\u7b56\u7565",
    "\u5173\u4e8e\u6211\u4eec",
    "ESG",
)
SHORT_HEADING_BODY_VERBS = (
    "\u5305\u62ec",
    "\u8986\u76d6",
    "\u5efa\u7acb",
    "\u63a8\u8fdb",
    "\u52a0\u5f3a",
    "\u63d0\u5347",
    "\u5f00\u5c55",
    "\u5236\u5b9a",
    "\u8d1f\u8d23",
    "\u627f\u62c5",
    "\u6301\u7eed",
    "\u63a8\u52a8",
    "\u805a\u7126",
    "\u63d0\u4f9b",
    "\u5f62\u6210",
)
SEMANTIC_HEADING_KEYWORDS = SHORT_HEADING_KEYWORDS + (
    "\u76d1\u7763",
    "\u7ba1\u6cbb",
    "\u58f0\u660e",
    "\u4f9d\u636e",
    "\u8bed\u8a00",
    "\u8463\u4e8b\u4f1a",
    "\u8463\u4e8b\u957f",
    "\u884c\u957f",
)
BODY_CONTINUATION_START_PATTERN = re.compile(
    r"(?:"
    r"\u672c\u884c|\u516c\u53f8|\u672c\u516c\u53f8|\u672c\u96c6\u56e2|\u94f6\u884c|"
    r"\u901a\u8fc7|\u56f4\u7ed5|\u805a\u7126|\u575a\u6301|\u6301\u7eed|"
    r"\u5236\u5b9a|\u5efa\u7acb|\u5b8c\u5584|\u63a8\u8fdb|\u52a0\u5f3a|\u63d0\u5347|"
    r"\u5f00\u5c55|\u6253\u9020|\u6784\u5efa|\u52a0\u5927|\u79ef\u6781|\u59cb\u7ec8|"
    r"\u622a\u81f3|\u62a5\u544a\u671f|\u4e3a|\u4ee5|\u5728|\u6839\u636e|\u4f9d\u636e"
    r")"
)


def normalize_text_key(text: str) -> str:
    """归一化文本，便于做重复内容和噪声判断。"""
    value = re.sub(r"\s+", "", str(text or ""))
    value = re.sub(r"[-_—–·•.。]+", "", value)
    return value


def is_page_number_text(text: str) -> bool:
    """判断文本是否是常见的纯页码。"""
    value = normalize_text_key(text)
    if not value:
        return False
    patterns = [
        r"^\d{1,4}$",
        r"^第\d{1,4}页$",
        r"^\d{1,4}/\d{1,4}$",
        r"^P(?:age)?\d{1,4}$",
    ]
    return any(re.match(pattern, value, re.I) for pattern in patterns)


def is_vertical_decoration_text(text: str) -> bool:
    """识别 PyMuPDF 常见的一字一行竖排装饰文本。"""
    raw_lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
    if len(raw_lines) < 3:
        return False
    compact = normalize_text_key(text)
    if len(compact) < 4:
        return False
    short_lines = sum(1 for line in raw_lines if len(normalize_text_key(line)) <= 1)
    very_short_lines = sum(1 for line in raw_lines if len(normalize_text_key(line)) <= 3)
    if very_short_lines == len(raw_lines):
        return True
    return short_lines / max(len(raw_lines), 1) >= 0.75


def block_text_from_dict(block: Dict[str, Any]) -> str:
    """从 PyMuPDF 的 dict 结构中拼出文本块，并保留行边界。"""
    lines: List[str] = []
    for line in block.get("lines") or []:
        spans = line.get("spans") or []
        text = "".join(str(span.get("text", "")) for span in spans).strip()
        if text:
            lines.append(text)
    return "\n".join(lines).strip()


def span_features_from_block(block: Dict[str, Any]) -> Dict[str, Any]:
    """从 PyMuPDF block 中提取字号、字体、flags 和颜色等视觉特征。"""
    sizes: List[float] = []
    fonts: List[str] = []
    flags: List[int] = []
    colors: List[int] = []
    for line in block.get("lines") or []:
        for span in line.get("spans") or []:
            text = str(span.get("text", "") or "").strip()
            if not text:
                continue
            try:
                sizes.append(float(span.get("size", 0) or 0))
            except (TypeError, ValueError):
                pass
            font_name = str(span.get("font", "") or "")
            if font_name:
                fonts.append(font_name)
            try:
                flags.append(int(span.get("flags", 0) or 0))
            except (TypeError, ValueError):
                pass
            try:
                colors.append(int(span.get("color", 0) or 0))
            except (TypeError, ValueError):
                pass

    font_name_main = Counter(fonts).most_common(1)[0][0] if fonts else ""
    font_flags = Counter(flags).most_common(1)[0][0] if flags else 0
    color = Counter(colors).most_common(1)[0][0] if colors else None
    lowered_font = font_name_main.lower()
    bold_signal = bool(
        any(flag & 16 for flag in flags)
        or "bold" in lowered_font
        or "\u9ed1" in font_name_main
        or "\u7c97" in font_name_main
    )
    return {
        "font_size_max": round(max(sizes), 3) if sizes else 0.0,
        "font_size_avg": round(sum(sizes) / len(sizes), 3) if sizes else 0.0,
        "font_name_main": font_name_main,
        "font_flags": font_flags,
        "bold_signal": bold_signal,
        "color": color,
    }


def compact_inline_spaces(text: str) -> str:
    """压缩行内空白，保留换行边界给后续段落判断使用。"""
    return INLINE_SPACE_PATTERN.sub(" ", str(text or "")).strip()


def is_structural_line(text: str) -> bool:
    """识别标题、编号、图表注释等结构性行。"""
    value = compact_inline_spaces(text)
    if not value:
        return False
    return bool(STRUCTURAL_START_PATTERN.match(value) or FIGURE_TABLE_START_PATTERN.match(value))


def is_sentence_end(text: str) -> bool:
    """判断文本是否以自然句末符号结束。"""
    value = compact_inline_spaces(text)
    return bool(value and value[-1] in SENTENCE_END_CHARS)


def is_short_label_text(text: str) -> bool:
    """识别指标卡、表格里的短标签，避免被误拼成正文。"""
    value = normalize_text_key(text)
    if not value:
        return False
    return len(value) <= 8 and not is_sentence_end(value)


def is_metric_like_text(text: str) -> bool:
    """识别金额、百分比、指标值等表格/指标块文本。"""
    value = compact_inline_spaces(text)
    compact = normalize_text_key(value)
    if not compact:
        return False
    digit_count = sum(1 for char in compact if char.isdigit())
    if digit_count >= 2 and METRIC_LIKE_PATTERN.search(value):
        return True
    separators = sum(value.count(char) for char in [",", "，", "%", "％", "/", "：", ":"])
    return digit_count >= 3 and separators >= 1


def is_visual_heading_text(text: str) -> bool:
    """过滤不适合作为视觉标题候选的短块。"""
    value = compact_inline_spaces(text)
    compact = normalize_text_key(value)
    if not compact:
        return False
    if len(compact) > 36:
        return False
    if SENTENCE_MARK_RE.search(value):
        return False
    if is_metric_like_text(value) or is_page_number_text(value):
        return False
    if FIGURE_TABLE_START_PATTERN.match(value):
        return False
    return True


def is_short_heading_like_text(text: str) -> bool:
    """识别适合阻止误合并的短标题文本。"""
    value = compact_inline_spaces(text)
    compact = normalize_text_key(value)
    if not compact or len(compact) > 14:
        return False
    if not is_visual_heading_text(value):
        return False
    if any(token in value for token in SHORT_HEADING_BODY_VERBS):
        return False
    return any(token in value for token in SHORT_HEADING_KEYWORDS)


def is_semantic_heading_text(text: str) -> bool:
    """用轻量语义规则识别字号不明显但像章节标题的短文本。"""
    value = compact_inline_spaces(text)
    compact = normalize_text_key(value)
    if not compact or len(compact) < 3 or len(compact) > 32:
        return False
    if not is_visual_heading_text(value):
        return False
    if any(token in value for token in SHORT_HEADING_BODY_VERBS):
        return False
    if is_metric_like_text(value) or FIGURE_TABLE_START_PATTERN.match(value):
        return False
    return any(token in value for token in SEMANTIC_HEADING_KEYWORDS)


def is_slogan_heading_text(text: str) -> bool:
    """识别“科技金融,赋能创新”这类短语式标题。"""
    value = compact_inline_spaces(text)
    compact = normalize_text_key(value)
    if not compact or len(compact) < 4 or len(compact) > 24:
        return False
    if not is_visual_heading_text(value):
        return False
    if not re.search(r"[,，、]", value):
        return False
    parts = [normalize_text_key(part) for part in re.split(r"[,，、]", value) if normalize_text_key(part)]
    if len(parts) < 2 or len(parts) > 3:
        return False
    return all(2 <= len(part) <= 10 for part in parts)


def is_heading_boundary_text(text: str) -> bool:
    """判断文本是否像一个应独立保留的短标题边界。"""
    return is_short_heading_like_text(text) or is_semantic_heading_text(text) or is_slogan_heading_text(text)


def is_body_continuation(text: str) -> bool:
    """判断一段文本是否像标题后的正文延续。"""
    value = compact_inline_spaces(text)
    compact = normalize_text_key(value)
    if len(compact) < 16:
        return False
    if is_visual_heading_text(value) and len(compact) <= 32:
        return False
    if FIGURE_TABLE_START_PATTERN.match(value):
        return False
    return True


def is_weak_visual_heading_block(block: Dict[str, Any]) -> bool:
    """识别字号信号较弱但版式上像小标题的 PDF block。"""
    text = compact_inline_spaces(str(block.get("text", "") or ""))
    compact = normalize_text_key(text)
    if not is_visual_heading_text(text):
        return False
    if len(compact) < 3 or len(compact) > 28:
        return False
    if is_short_label_text(text) and len(compact) <= 4:
        return False
    if is_metric_like_text(text) or FIGURE_TABLE_START_PATTERN.match(text):
        return False
    font_size = float(block.get("font_size_max", 0) or 0)
    body_size = float(block.get("body_font_size", 0) or 0)
    score = float(block.get("visual_heading_score", 0) or 0)
    if score >= VISUAL_HEADING_SCORE_THRESHOLD:
        return False
    if score < WEAK_VISUAL_HEADING_SCORE:
        return False
    if body_size > 0 and font_size < body_size:
        return False
    return True


def is_cover_title_block(block: Dict[str, Any]) -> bool:
    """识别封面/报告总标题，避免其压低正文标题层级。"""
    page_number = int(block.get("page_number", 0) or 0)
    if page_number > COVER_TITLE_SCAN_PAGE_LIMIT:
        return False
    text = compact_inline_spaces(str(block.get("text", "") or ""))
    compact = normalize_text_key(text)
    if not compact or len(compact) < 6 or len(compact) > 40:
        return False
    if is_page_number_text(text) or FIGURE_TABLE_START_PATTERN.match(text):
        return False
    font_size = float(block.get("font_size_max", 0) or 0)
    body_size = float(block.get("body_font_size", 0) or 0)
    page_height = float(block.get("page_height", 0) or 0)
    y0 = float(block.get("y0", 0) or 0)
    block_index = int(block.get("block_index", 0) or 0)
    if (
        str(block.get("jsonl_type", "") or "") == "heading"
        and block_index <= 2
        and page_height > 0
        and y0 <= page_height * 0.25
        and not STRUCTURAL_START_PATTERN.match(text)
    ):
        return True
    if font_size < COVER_TITLE_MIN_FONT_SIZE and not (body_size > 0 and font_size >= body_size + 8):
        return False
    cover_keywords = [
        "\u62a5\u544a",
        "\u793e\u4f1a\u8d23\u4efb",
        "\u73af\u5883",
        "\u6cbb\u7406",
        "\u5e74\u62a5",
        "ESG",
    ]
    return any(keyword.lower() in text.lower() for keyword in cover_keywords)


def body_font_size_key(block: Dict[str, Any]) -> str:
    """返回页面/逻辑页级字号基准的 key。"""
    return f"{int(block.get('page_number', 0) or 0)}:{int(block.get('logical_page', 0) or 0)}"


def estimate_body_font_sizes(blocks: List[Dict[str, Any]]) -> Dict[str, float]:
    """按页面/逻辑页估算正文基准字号。"""
    grouped: Dict[str, List[float]] = defaultdict(list)
    for block in blocks:
        size = float(block.get("font_size_avg", 0) or block.get("font_size_max", 0) or 0)
        text = str(block.get("text", "") or "")
        compact = normalize_text_key(text)
        if size <= 0 or len(compact) < 8 or is_metric_like_text(text):
            continue
        grouped[body_font_size_key(block)].append(round(size, 1))

    body_sizes: Dict[str, float] = {}
    for key, sizes in grouped.items():
        if not sizes:
            continue
        counter = Counter(sizes)
        body_sizes[key] = float(counter.most_common(1)[0][0])
    return body_sizes


def score_visual_heading(block: Dict[str, Any], body_font_size: float) -> float:
    """基于字号、粗体、长度和位置给 PDF block 一个保守的视觉标题分。"""
    text = str(block.get("text", "") or "")
    if not is_visual_heading_text(text):
        return 0.0
    score = 0.0
    font_size = float(block.get("font_size_max", 0) or 0)
    if body_font_size > 0 and font_size >= body_font_size + VISUAL_HEADING_FONT_DELTA:
        score += 2.0
        score += min((font_size - body_font_size) / 2.0, 2.0)
    if bool(block.get("bold_signal")):
        score += 1.0
    compact_len = len(normalize_text_key(text))
    if compact_len <= 12:
        score += 1.0
    elif compact_len <= 24:
        score += 0.5
    page_height = float(block.get("page_height", 0) or 0)
    y0 = float(block.get("y0", 0) or 0)
    if page_height > 0 and y0 <= page_height * 0.35:
        score += 0.5
    if is_structural_line(text):
        score += 1.0
    return round(score, 3)


def add_visual_heading_scores(blocks: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """补充视觉标题分，并返回诊断统计。"""
    body_sizes = estimate_body_font_sizes(blocks)
    enriched: List[Dict[str, Any]] = []
    visual_count = 0
    for block in blocks:
        item = dict(block)
        key = body_font_size_key(item)
        body_size = float(body_sizes.get(key, 0) or 0)
        score = score_visual_heading(item, body_size)
        item["body_font_size"] = round(body_size, 3) if body_size else 0.0
        item["visual_heading_score"] = score
        if score >= VISUAL_HEADING_SCORE_THRESHOLD:
            visual_count += 1
        enriched.append(item)
    return enriched, {
        "visual_heading_candidate_count": visual_count,
        "body_font_size_by_page": body_sizes,
    }


def join_text_fragments(left: str, right: str) -> str:
    """按中英文边界合并文本片段。"""
    left_value = compact_inline_spaces(left)
    right_value = compact_inline_spaces(right)
    if not left_value:
        return right_value
    if not right_value:
        return left_value
    if left_value.endswith("-"):
        return left_value[:-1] + right_value
    if re.search(r"[A-Za-z0-9]$", left_value) and re.search(r"^[A-Za-z0-9]", right_value):
        return f"{left_value} {right_value}"
    return left_value + right_value


def should_merge_text_fragments(left: str, right: str) -> bool:
    """保守判断两段文本是否应修复为同一自然段。"""
    left_value = compact_inline_spaces(left)
    right_value = compact_inline_spaces(right)
    if not left_value or not right_value:
        return False
    if is_heading_boundary_text(left_value) and is_body_continuation(right_value):
        return False
    if is_heading_boundary_text(right_value):
        return False
    if is_short_heading_like_text(left_value) and is_short_heading_like_text(right_value):
        return False
    if is_sentence_end(left_value):
        return False
    if is_structural_line(left_value) or is_structural_line(right_value):
        return False
    if FIGURE_TABLE_START_PATTERN.match(left_value) or FIGURE_TABLE_START_PATTERN.match(right_value):
        return False
    if (is_short_label_text(left_value) and is_metric_like_text(right_value)) or (
        is_metric_like_text(left_value) and is_short_label_text(right_value)
    ):
        return False
    if is_metric_like_text(left_value) and is_metric_like_text(right_value):
        return False
    return True


def repair_internal_line_breaks(text: str) -> Tuple[str, int]:
    """修复同一 PDF block 内部的误换行。"""
    lines = [compact_inline_spaces(line) for line in str(text or "").splitlines() if compact_inline_spaces(line)]
    if not lines:
        return "", 0
    repaired: List[str] = [lines[0]]
    merged_count = 0
    for line in lines[1:]:
        previous = repaired[-1]
        if should_merge_text_fragments(previous, line):
            repaired[-1] = join_text_fragments(previous, line)
            merged_count += 1
        else:
            repaired.append(line)
    return "\n".join(repaired), merged_count


def should_split_heading_body_lines(first_line: str, remaining_lines: List[str]) -> bool:
    """判断同一 block 第一行是否应作为标题从正文中拆出。"""
    first = compact_inline_spaces(first_line)
    if not remaining_lines or not (is_visual_heading_text(first) or is_semantic_heading_text(first)):
        return False
    compact = normalize_text_key(first)
    if len(compact) < 3 or len(compact) > 28:
        return False
    if is_metric_like_text(first) or FIGURE_TABLE_START_PATTERN.match(first):
        return False
    body_text = "".join(compact_inline_spaces(line) for line in remaining_lines)
    body_compact = normalize_text_key(body_text)
    if not is_body_continuation(body_text):
        return False
    return bool(SENTENCE_MARK_RE.search(body_text) or len(body_compact) >= 24)


def split_single_line_heading_body(text: str) -> Tuple[str, str]:
    """拆分被 PDF 文本层粘在同一行里的“短标题 + 正文”。"""
    value = compact_inline_spaces(text)
    compact = normalize_text_key(value)
    if len(compact) < 20:
        return "", ""
    if FIGURE_TABLE_START_PATTERN.match(value):
        return "", ""
    for match in BODY_CONTINUATION_START_PATTERN.finditer(value):
        start = match.start()
        if start < 4:
            continue
        heading = value[:start].strip()
        body = value[start:].strip()
        if not heading or not body:
            continue
        if not is_heading_boundary_text(heading):
            continue
        if not is_body_continuation(body):
            continue
        if len(normalize_text_key(heading)) > 28:
            continue
        return heading, body
    return "", ""


def split_heading_body_block(block: Dict[str, Any]) -> List[Dict[str, Any]]:
    """把同一 block 中的“短标题 + 正文”拆成两个 block。"""
    if str(block.get("kind", "") or "") == "table_text":
        return [block]
    raw_text = str(block.get("raw_text", block.get("text", "")) or "")
    raw_lines = [compact_inline_spaces(line) for line in raw_text.splitlines() if compact_inline_spaces(line)]
    if len(raw_lines) == 1:
        heading_text, body_text = split_single_line_heading_body(raw_lines[0])
        if heading_text and body_text:
            raw_lines = [heading_text, body_text]
    if (
        len(raw_lines) >= 2
        and str(block.get("jsonl_type", "") or "") == "paragraph"
        and not (
            STRUCTURAL_START_PATTERN.match(raw_lines[0])
            or is_semantic_heading_text(raw_lines[0])
            or (
                is_slogan_heading_text(raw_lines[0])
                and len(normalize_text_key(raw_lines[0])) <= 14
            )
        )
    ):
        return [block]
    if len(raw_lines) < 2 or not should_split_heading_body_lines(raw_lines[0], raw_lines[1:]):
        return [block]

    heading = dict(block)
    heading["raw_text"] = raw_lines[0]
    heading["text"] = raw_lines[0]
    heading["split_from_block"] = True
    heading["split_part"] = "heading"
    heading["visual_heading_score"] = max(
        float(heading.get("visual_heading_score", 0) or 0),
        WEAK_VISUAL_HEADING_SCORE,
    )

    body = dict(block)
    body_raw = "\n".join(raw_lines[1:])
    body["raw_text"] = body_raw
    body["text"] = body_raw
    body["split_from_block"] = True
    body["split_part"] = "body"
    body["visual_heading_score"] = 0.0
    return [heading, body]


def same_text_flow(left: Dict[str, Any], right: Dict[str, Any]) -> bool:
    """仅允许同一页、同一逻辑页、同一 zone、同一局部列里的 block 合并。"""
    keys = ["page_number", "logical_page", "zone_id", "local_column_id"]
    return all(int(left.get(key, 0) or 0) == int(right.get(key, 0) or 0) for key in keys)


def should_merge_adjacent_blocks(left: Dict[str, Any], right: Dict[str, Any]) -> bool:
    """保守判断相邻文本块是否属于同一自然段。"""
    if not same_text_flow(left, right):
        return False
    if float(left.get("visual_heading_score", 0) or 0) >= VISUAL_HEADING_SCORE_THRESHOLD:
        return False
    if float(right.get("visual_heading_score", 0) or 0) >= VISUAL_HEADING_SCORE_THRESHOLD:
        return False
    left_text = str(left.get("text", ""))
    right_text = str(right.get("text", ""))
    if is_heading_boundary_text(left_text) and is_body_continuation(right_text):
        return False
    if is_heading_boundary_text(right_text):
        return False
    if "\n" in left_text or "\n" in right_text:
        return False
    if not should_merge_text_fragments(left_text, right_text):
        return False

    left_y1 = float(left.get("y1", 0) or 0)
    right_y0 = float(right.get("y0", 0) or 0)
    y_gap = right_y0 - left_y1
    left_height = float(left.get("block_height", 0) or 0)
    right_height = float(right.get("block_height", 0) or 0)
    height = max(left_height, right_height, 8.0)
    if y_gap < -2.0 or y_gap > max(6.0, min(22.0, height * 1.6)):
        return False

    x_gap = abs(float(left.get("x0", 0) or 0) - float(right.get("x0", 0) or 0))
    width = max(min(float(left.get("block_width", 0) or 0), float(right.get("block_width", 0) or 0)), 1.0)
    return x_gap <= max(24.0, width * 0.25)


def is_parallel_section_heading(block: Dict[str, Any]) -> bool:
    """识别版面里的并列短标题。"""
    if float(block.get("visual_heading_score", 0) or 0) >= VISUAL_HEADING_SCORE_THRESHOLD:
        return True
    text = compact_inline_spaces(str(block.get("text", "")))
    compact = normalize_text_key(text)
    if not compact or len(compact) > 12:
        return False
    if is_page_number_text(text) or is_metric_like_text(text):
        return False
    if re.search(r"[。，；！？=,.!?;:=]", text):
        return False
    return True


def is_parallel_heading_text(text: str) -> bool:
    """识别版面里的并列短标题文本。"""
    value = compact_inline_spaces(text)
    compact = normalize_text_key(value)
    if not compact or len(compact) > 12:
        return False
    if is_page_number_text(value) or is_metric_like_text(value):
        return False
    if re.search(r"[銆傦紝锛涳紒锛?,.!?;:=]", value):
        return False
    return True


def split_parallel_heading_blocks(sorted_blocks: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """把同一 block 中的多行并列标题拆成多个标题 block，便于后续和分栏正文配对。"""
    expanded: List[Dict[str, Any]] = []
    split_block_count = 0
    split_heading_count = 0
    for block in sorted_blocks:
        if str(block.get("kind", "") or "") == "table_text":
            expanded.append(block)
            continue
        raw_text = str(block.get("raw_text", block.get("text", "")) or "")
        lines = [compact_inline_spaces(line) for line in raw_text.splitlines() if compact_inline_spaces(line)]
        if (
            2 <= len(lines) <= 4
            and all(is_parallel_heading_text(line) for line in lines)
            and float(block.get("visual_heading_score", 0) or 0) >= VISUAL_HEADING_SCORE_THRESHOLD
        ):
            page_width = float(block.get("page_width", 0) or 0)
            page_ratio = float(block.get("page_ratio", 0) or 0)
            logical_page = int(block.get("logical_page", 0) or 0)
            logical_width = page_width / 2 if page_ratio > WIDE_PAGE_RATIO and page_width else page_width
            logical_left = logical_page * logical_width if page_ratio > WIDE_PAGE_RATIO else 0.0
            if logical_width <= 0:
                logical_left = float(block.get("x0", 0) or 0)
                logical_width = max(float(block.get("x1", 0) or 0) - logical_left, 1.0)
            slot_width = logical_width / len(lines)
            for line_index, line in enumerate(lines):
                item = dict(block)
                item["raw_text"] = line
                item["text"] = line
                item["x0"] = logical_left + slot_width * line_index
                item["x1"] = logical_left + slot_width * (line_index + 1)
                item["block_width"] = float(item["x1"]) - float(item["x0"])
                item["block_index"] = int(block.get("block_index", 0) or 0) * 10 + line_index
                item["local_column_id"] = line_index
                item["line_count"] = 1
                item["split_from_block"] = True
                item["split_part"] = "parallel_heading"
                expanded.append(item)
                split_heading_count += 1
            split_block_count += 1
            continue
        expanded.append(block)
    for sort_index, item in enumerate(expanded):
        item["sort_index"] = sort_index
    return expanded, {
        "split_parallel_heading_block_count": split_block_count,
        "split_parallel_heading_count": split_heading_count,
    }


def strip_catalog_marker(text: str) -> str:
    """去掉目录项常见的点线、制表符和行末页码。"""
    value = compact_inline_spaces(text)
    value = CATALOG_LEADER_RE.sub("", value).strip()
    value = re.sub(r"\s+\d{1,4}\s*$", "", value).strip()
    return value


def is_catalog_heading_text(text: str) -> bool:
    """识别目录页标题。"""
    value = normalize_text_key(text).lower()
    return value in CATALOG_HEADING_KEYS


def has_catalog_page_feature(text: str) -> bool:
    """识别目录项常见的页码连接特征。"""
    value = str(text or "").strip()
    if not value:
        return False
    return bool(
        CATALOG_LEADER_RE.search(value)
        or re.search(r"\S+\s+\d{1,4}\s*$", value)
    )


def is_catalog_item_text(text: str) -> bool:
    """判断单行文本是否像目录项。"""
    value = compact_inline_spaces(text)
    cleaned = strip_catalog_marker(value)
    compact = normalize_text_key(cleaned)
    if not compact or is_catalog_heading_text(value) or is_page_number_text(value):
        return False
    if len(compact) > 40:
        return False
    if SENTENCE_MARK_RE.search(cleaned):
        return False
    return has_catalog_page_feature(value) or is_structural_line(cleaned)


def is_catalog_short_title_text(text: str) -> bool:
    """识别研报/PPT 式目录页中的短标题块。"""
    value = strip_catalog_marker(text)
    compact = normalize_text_key(value)
    if not compact or is_catalog_heading_text(value) or is_page_number_text(value):
        return False
    if len(compact) > 18:
        return False
    if SENTENCE_MARK_RE.search(value):
        return False
    if is_metric_like_text(value):
        return False
    return True


def split_block_lines(block: Dict[str, Any]) -> List[str]:
    """把 block 文本拆成非空行。"""
    if str(block.get("kind", "") or "") == "table_text":
        text = str(block.get("text", "") or "").strip()
        return [text] if text else []
    return [compact_inline_spaces(line) for line in str(block.get("text", "")).splitlines() if compact_inline_spaces(line)]


def detect_catalog_pages(blocks: List[Dict[str, Any]]) -> Tuple[set[Tuple[int, int]], Dict[str, Any]]:
    """按页识别整页目录，返回 page/logical_page 键和诊断信息。"""
    grouped: Dict[Tuple[int, int], List[Dict[str, Any]]] = defaultdict(list)
    for block in blocks:
        page_number = int(block.get("page_number", 0) or 0)
        if page_number > CATALOG_SCAN_PAGE_LIMIT:
            continue
        grouped[(page_number, int(block.get("logical_page", 0) or 0))].append(block)

    catalog_keys: set[Tuple[int, int]] = set()
    page_numbers: set[int] = set()
    for key, group in grouped.items():
        lines: List[str] = []
        for block in group:
            lines.extend(split_block_lines(block))
        if len(lines) < CATALOG_MIN_ITEM_COUNT:
            continue

        has_heading = any(is_catalog_heading_text(line) for line in lines[:5])
        item_count = sum(1 for line in lines if is_catalog_item_text(line))
        short_title_count = sum(1 for line in lines if is_catalog_short_title_text(line))
        body_sentence_count = sum(1 for line in lines if SENTENCE_MARK_RE.search(line))
        item_ratio = item_count / max(len(lines), 1)
        short_title_ratio = short_title_count / max(len(lines), 1)
        if (
            (has_heading and item_count >= 2)
            or (has_heading and short_title_count >= 5 and short_title_ratio >= 0.45 and body_sentence_count <= 1)
            or (item_count >= CATALOG_MIN_ITEM_COUNT and item_ratio >= CATALOG_MIN_ITEM_RATIO and body_sentence_count <= 1)
        ):
            catalog_keys.add(key)
            page_numbers.add(key[0])

    catalog_block_count = sum(
        1
        for block in blocks
        if int(block.get("page_number", 0) or 0) in page_numbers
    )
    return catalog_keys, {
        "catalog_page_count": len(page_numbers),
        "catalog_page_numbers": sorted(page_numbers),
        "catalog_block_count": catalog_block_count,
    }


def mark_catalog_blocks(blocks: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """给目录页 block 标记 kind=catalog。"""
    catalog_keys, catalog_stats = detect_catalog_pages(blocks)
    marked: List[Dict[str, Any]] = []
    for block in blocks:
        item = dict(block)
        page_number = int(item.get("page_number", 0) or 0)
        if page_number in set(catalog_stats.get("catalog_page_numbers", [])):
            item["kind"] = "catalog"
        else:
            item["kind"] = str(item.get("kind", "body") or "body")
        marked.append(item)
    return marked, catalog_stats


def mark_cover_title_blocks(blocks: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """标记封面/报告总标题，避免参与正文层级。"""
    marked: List[Dict[str, Any]] = []
    cover_count = 0
    cover_titles: List[str] = []
    for block in blocks:
        item = dict(block)
        if (
            str(item.get("kind", "body") or "body") in {"body", "semantic_heading"}
            and is_cover_title_block(item)
        ):
            item["kind"] = "cover_title"
            cover_count += 1
            cover_titles.append(str(item.get("text", "")))
        marked.append(item)
    return marked, {
        "cover_title_count": cover_count,
        "cover_titles": cover_titles[:20],
    }


def mark_weak_visual_heading_blocks(blocks: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """标记弱视觉短标题候选，交给后续 LLM/规则判断。"""
    marked: List[Dict[str, Any]] = []
    weak_count = 0
    for block in blocks:
        item = dict(block)
        if str(item.get("kind", "body") or "body") == "body" and is_weak_visual_heading_block(item):
            item["kind"] = "weak_visual_heading"
            item["visual_heading_score"] = max(
                float(item.get("visual_heading_score", 0) or 0),
                WEAK_VISUAL_HEADING_SCORE,
            )
            weak_count += 1
        marked.append(item)
    return marked, {"weak_visual_heading_count": weak_count}


def mark_semantic_heading_blocks(blocks: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """标记字号弱但语义和上下文都像章节标题的 block。"""
    marked: List[Dict[str, Any]] = []
    semantic_count = 0
    for index, block in enumerate(blocks):
        item = dict(block)
        kind = str(item.get("kind", "body") or "body")
        if kind != "body":
            marked.append(item)
            continue
        text = compact_inline_spaces(str(item.get("text", "") or ""))
        next_text = ""
        if index + 1 < len(blocks):
            next_block = blocks[index + 1]
            same_page = int(next_block.get("page_number", 0) or 0) == int(item.get("page_number", 0) or 0)
            if same_page:
                next_text = str(next_block.get("text", "") or "")
        is_split_heading = str(item.get("split_part", "")) == "heading"
        if is_semantic_heading_text(text) and (is_split_heading or is_body_continuation(next_text)):
            item["kind"] = "semantic_heading"
            item["visual_heading_score"] = max(
                float(item.get("visual_heading_score", 0) or 0),
                WEAK_VISUAL_HEADING_SCORE,
            )
            semantic_count += 1
        marked.append(item)
    return marked, {"semantic_heading_count": semantic_count}


def build_structured_lines(blocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """从 layout block 生成带 kind 的结构化文本行。"""
    structured: List[Dict[str, str]] = []
    for block in blocks:
        kind = str(block.get("kind", "body") or "body")
        for line in split_block_lines(block):
            structured.append({
                "text": line,
                "kind": kind,
                "visual_heading_score": float(block.get("visual_heading_score", 0) or 0),
                "font_size_max": float(block.get("font_size_max", 0) or 0),
                "font_name_main": str(block.get("font_name_main", "")),
                "bold_signal": bool(block.get("bold_signal")),
                "page_number": int(block.get("page_number", 0) or 0),
                "logical_page": int(block.get("logical_page", 0) or 0),
                "zone_id": int(block.get("zone_id", 0) or 0),
                "local_column_id": int(block.get("local_column_id", 0) or 0),
                "x0": float(block.get("x0", 0) or 0),
                "x1": float(block.get("x1", 0) or 0),
                "y0": float(block.get("y0", 0) or 0),
                "y1": float(block.get("y1", 0) or 0),
                "sort_index": int(block.get("sort_index", 0) or 0),
                "jsonl_type": str(block.get("jsonl_type", "") or ""),
                "jsonl_level": int(block.get("jsonl_level", 0) or 0),
            })
    return structured


def is_parallel_heading_group(group: List[Dict[str, Any]]) -> bool:
    """判断一个 zone 是否像并列小节标题行。"""
    if len(group) < 2 or len(group) > 4:
        return False
    if not all(is_parallel_section_heading(item) for item in group):
        return False
    y_values = [float(item.get("y0", 0) or 0) for item in group]
    if max(y_values) - min(y_values) > 8.0:
        return False
    x_values = sorted(float(item.get("x0", 0) or 0) for item in group)
    page_width = max(float(item.get("page_width", 0) or 0) for item in group)
    page_ratio = max(float(item.get("page_ratio", 0) or 0) for item in group)
    logical_width = page_width / 2 if page_ratio > WIDE_PAGE_RATIO else page_width
    min_spread = max(80.0, logical_width * 0.25)
    return x_values[-1] - x_values[0] >= min_spread


def reorder_parallel_heading_sections(sorted_blocks: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """把并列标题行与下一 zone 的分栏正文交织成自然阅读顺序。"""
    grouped: Dict[Tuple[int, int, int], List[Dict[str, Any]]] = defaultdict(list)
    for block in sorted_blocks:
        grouped[(
            int(block.get("page_number", 0) or 0),
            int(block.get("logical_page", 0) or 0),
            int(block.get("zone_id", 0) or 0),
        )].append(block)

    consumed: set[int] = set()
    reordered: List[Dict[str, Any]] = []
    parallel_count = 0
    index = 0
    while index < len(sorted_blocks):
        block = sorted_blocks[index]
        block_id = id(block)
        if block_id in consumed:
            index += 1
            continue

        key = (
            int(block.get("page_number", 0) or 0),
            int(block.get("logical_page", 0) or 0),
            int(block.get("zone_id", 0) or 0),
        )
        heading_group = grouped.get(key, [])
        if heading_group and id(heading_group[0]) == block_id and is_parallel_heading_group(heading_group):
            next_key = (key[0], key[1], key[2] + 1)
            next_zone = grouped.get(next_key, [])
            headings = sorted(heading_group, key=lambda item: float(item.get("x0", 0) or 0))
            if next_zone and all(str(item.get("split_part", "")) == "parallel_heading" for item in headings):
                reordered.append(headings[0])
                reordered.extend(next_zone)
                reordered.extend(headings[1:])
                consumed.update(id(item) for item in heading_group)
                consumed.update(id(item) for item in next_zone)
                parallel_count += 1
                index += 1
                continue
            columns = sorted({int(item.get("local_column_id", 0) or 0) for item in next_zone})
            if len(columns) >= len(heading_group):
                for heading, column_id in zip(headings, columns):
                    reordered.append(heading)
                    reordered.extend(
                        item for item in next_zone if int(item.get("local_column_id", 0) or 0) == column_id
                    )
                consumed.update(id(item) for item in heading_group)
                consumed.update(id(item) for item in next_zone)
                parallel_count += 1
                index += 1
                continue

        reordered.append(block)
        consumed.add(block_id)
        index += 1

    for sort_index, item in enumerate(reordered):
        item["sort_index"] = sort_index
    return reordered, {"parallel_heading_section_count": parallel_count}


def repair_layout_paragraphs(sorted_blocks: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """修复 block 内和相邻 block 之间的误换行。"""
    internal_count = 0
    split_count = 0
    normalized_blocks: List[Dict[str, Any]] = []
    for block in sorted_blocks:
        split_blocks = split_heading_body_block(dict(block))
        if len(split_blocks) > 1:
            split_count += 1
        for split_block in split_blocks:
            item = dict(split_block)
            raw_text = str(item.get("raw_text", item.get("text", "")))
            item["raw_text"] = raw_text
            repaired_text, merged = repair_internal_line_breaks(raw_text)
            item["text"] = repaired_text
            item["merged_internal_line_break_count"] = merged
            internal_count += merged
            if repaired_text:
                normalized_blocks.append(item)

    merged_blocks: List[Dict[str, Any]] = []
    adjacent_count = 0
    for block in normalized_blocks:
        if merged_blocks and should_merge_adjacent_blocks(merged_blocks[-1], block):
            previous = merged_blocks[-1]
            previous["text"] = join_text_fragments(str(previous.get("text", "")), str(block.get("text", "")))
            previous["raw_text"] = f"{previous.get('raw_text', '')}\n{block.get('raw_text', '')}".strip()
            previous["x0"] = min(float(previous.get("x0", 0) or 0), float(block.get("x0", 0) or 0))
            previous["y0"] = min(float(previous.get("y0", 0) or 0), float(block.get("y0", 0) or 0))
            previous["x1"] = max(float(previous.get("x1", 0) or 0), float(block.get("x1", 0) or 0))
            previous["y1"] = max(float(previous.get("y1", 0) or 0), float(block.get("y1", 0) or 0))
            previous["block_width"] = float(previous["x1"]) - float(previous["x0"])
            previous["block_height"] = float(previous["y1"]) - float(previous["y0"])
            previous["font_size_max"] = max(float(previous.get("font_size_max", 0) or 0), float(block.get("font_size_max", 0) or 0))
            previous["font_size_avg"] = max(float(previous.get("font_size_avg", 0) or 0), float(block.get("font_size_avg", 0) or 0))
            previous["bold_signal"] = bool(previous.get("bold_signal")) or bool(block.get("bold_signal"))
            previous["visual_heading_score"] = max(
                float(previous.get("visual_heading_score", 0) or 0),
                float(block.get("visual_heading_score", 0) or 0),
            )
            previous["merged_adjacent_block_count"] = int(previous.get("merged_adjacent_block_count", 0) or 0) + 1
            adjacent_count += 1
        else:
            item = dict(block)
            item["merged_adjacent_block_count"] = int(item.get("merged_adjacent_block_count", 0) or 0)
            merged_blocks.append(item)

    for index, item in enumerate(merged_blocks):
        item["sort_index"] = index

    return merged_blocks, {
        "merged_internal_line_break_count": internal_count,
        "merged_adjacent_block_count": adjacent_count,
        "paragraph_join_count": internal_count + adjacent_count,
        "split_heading_body_block_count": split_count,
    }


def extract_pdf_blocks_with_geometry(pdf_path: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """从 PDF 文本层抽取文本块坐标和基础页面统计信息。"""
    try:
        import fitz  # type: ignore
    except ImportError as exc:
        raise RuntimeError("PDF 版面抽取需要安装 PyMuPDF") from exc

    blocks: List[Dict[str, Any]] = []
    page_stats: List[Dict[str, Any]] = []
    doc = fitz.open(pdf_path)
    try:
        for page_index in range(doc.page_count):
            page = doc.load_page(page_index)
            width = float(page.rect.width)
            height = float(page.rect.height)
            ratio = width / height if height else 0.0
            page_dict = page.get_text("dict") or {}
            text_blocks = 0
            for block_index, block in enumerate(page_dict.get("blocks") or []):
                if block.get("type", 0) != 0:
                    continue
                text = block_text_from_dict(block)
                compact = normalize_text_key(text)
                if len(compact) < MIN_TEXT_BLOCK_CHARS:
                    continue
                visual_features = span_features_from_block(block)
                bbox = block.get("bbox") or (0, 0, 0, 0)
                x0, y0, x1, y1 = [float(value) for value in bbox]
                blocks.append({
                    "page_number": page_index + 1,
                    "block_index": block_index,
                    "page_width": width,
                    "page_height": height,
                    "page_ratio": ratio,
                    "x0": x0,
                    "y0": y0,
                    "x1": x1,
                    "y1": y1,
                    "block_width": x1 - x0,
                    "block_height": y1 - y0,
                    "text": text,
                    "normalized": compact,
                    "line_count": len([line for line in text.splitlines() if line.strip()]),
                    **visual_features,
                })
                text_blocks += 1
            page_stats.append({
                "page_number": page_index + 1,
                "width": width,
                "height": height,
                "ratio": ratio,
                "wide": ratio > WIDE_PAGE_RATIO,
                "text_block_count": text_blocks,
            })
    finally:
        doc.close()

    diagnostics = {
        "page_count": len(page_stats),
        "wide_page_count": sum(1 for item in page_stats if item["wide"]),
        "block_count": len(blocks),
        "page_stats": page_stats,
    }
    return blocks, diagnostics


def analyze_pdf_layout(pdf_path: str) -> Dict[str, Any]:
    """只返回轻量版面诊断信息，不生成最终重排文本。"""
    blocks, diagnostics = extract_pdf_blocks_with_geometry(pdf_path)
    keyed_blocks = enrich_sort_keys(blocks)
    _, visual_stats = add_visual_heading_scores(keyed_blocks)
    page_count = int(diagnostics.get("page_count", 0) or 0)
    wide_page_count = int(diagnostics.get("wide_page_count", 0) or 0)
    vertical_count = sum(1 for block in blocks if is_vertical_decoration_text(str(block.get("text", ""))))
    avg_blocks = len(blocks) / max(page_count, 1)
    complex_layout = (
        wide_page_count >= MIN_COMPLEX_WIDE_PAGES
        and (wide_page_count / max(page_count, 1)) >= COMPLEX_WIDE_PAGE_RATIO
    ) or avg_blocks >= 50 or vertical_count >= 10
    diagnostics.update({
        "complex_layout": bool(complex_layout),
        "avg_text_block_count": round(avg_blocks, 3),
        "vertical_decoration_candidate_count": vertical_count,
        **visual_stats,
    })
    return diagnostics


def repeated_edge_texts(blocks: Iterable[Dict[str, Any]]) -> set[str]:
    """找出页面顶部/底部反复出现、疑似页眉页脚的短文本。"""
    by_text_pages: Dict[str, set[int]] = defaultdict(set)
    total_pages = 0
    for block in blocks:
        page_number = int(block.get("page_number", 0) or 0)
        total_pages = max(total_pages, page_number)
        text = str(block.get("text", ""))
        normalized = str(block.get("normalized", "")) or normalize_text_key(text)
        if not normalized or len(normalized) > 80:
            continue
        page_height = float(block.get("page_height", 0) or 0)
        if page_height <= 0:
            continue
        y0 = float(block.get("y0", 0) or 0)
        y1 = float(block.get("y1", 0) or 0)
        is_edge = y0 <= page_height * HEADER_FOOTER_SCAN_FRACTION or y1 >= page_height * (1 - HEADER_FOOTER_SCAN_FRACTION)
        if is_edge:
            by_text_pages[normalized].add(page_number)

    repeated = set()
    for text, pages in by_text_pages.items():
        if len(pages) >= REPEATED_EDGE_MIN_PAGES and len(pages) / max(total_pages, 1) >= REPEATED_EDGE_MIN_RATIO:
            repeated.add(text)
    return repeated


def assign_logical_pages(blocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """为宽页 PDF 补充左右逻辑页编号。"""
    enriched: List[Dict[str, Any]] = []
    for block in blocks:
        page_width = float(block.get("page_width", 0) or 0)
        page_height = float(block.get("page_height", 0) or 0)
        page_ratio = page_width / page_height if page_height else 0.0
        x_center = (float(block.get("x0", 0) or 0) + float(block.get("x1", 0) or 0)) / 2
        item = dict(block)
        item["logical_page"] = 1 if page_ratio > WIDE_PAGE_RATIO and x_center > page_width / 2 else 0
        item.setdefault("zone_id", 0)
        item.setdefault("local_column_id", 0)
        enriched.append(item)
    return enriched


def estimate_zone_merge_threshold(blocks: List[Dict[str, Any]]) -> float:
    """根据文本块高度估算纵向区块合并阈值。"""
    heights = sorted(
        float(block.get("block_height", 0) or 0)
        for block in blocks
        if 3 <= float(block.get("block_height", 0) or 0) <= 80
    )
    if not heights:
        return 12.0
    median = heights[len(heights) // 2]
    threshold = median * ZONE_MERGE_HEIGHT_MULTIPLIER
    return max(ZONE_MIN_MERGE_THRESHOLD, min(ZONE_MAX_MERGE_THRESHOLD, threshold))


def assign_zone_ids(blocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """在每个物理页/逻辑页内按 y 区间合并生成 zone_id。"""
    grouped: Dict[Tuple[int, int], List[Dict[str, Any]]] = defaultdict(list)
    for block in blocks:
        grouped[(int(block.get("page_number", 0) or 0), int(block.get("logical_page", 0) or 0))].append(block)

    enriched: List[Dict[str, Any]] = []
    for (_, _), group in grouped.items():
        sorted_group = sorted(
            group,
            key=lambda item: (
                round(float(item.get("y0", 0) or 0), 1),
                round(float(item.get("x0", 0) or 0), 1),
                int(item.get("block_index", 0) or 0),
            ),
        )
        if not sorted_group:
            continue
        merge_threshold = estimate_zone_merge_threshold(sorted_group)
        current_end = float(sorted_group[0].get("y1", 0) or 0)
        zone_id = 0
        for block in sorted_group:
            y0 = float(block.get("y0", 0) or 0)
            y1 = float(block.get("y1", 0) or 0)
            if y0 > current_end + merge_threshold:
                zone_id += 1
                current_end = y1
            else:
                current_end = max(current_end, y1)
            item = dict(block)
            item["zone_id"] = zone_id
            item["zone_merge_threshold"] = round(merge_threshold, 3)
            enriched.append(item)
    return enriched


def block_x_center(block: Dict[str, Any]) -> float:
    """返回 block 的水平中心点。"""
    return (float(block.get("x0", 0) or 0) + float(block.get("x1", 0) or 0)) / 2


def median_number(values: List[float], default: float = 0.0) -> float:
    """返回数字列表中位数。"""
    if not values:
        return default
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


def is_column_boundary_gap(gap: float, median_gap: float, median_width: float, logical_width: float) -> bool:
    """判断相邻 block 中心点间距是否足以作为列边界。"""
    if gap <= 0 or logical_width <= 0:
        return False
    min_gap = max(logical_width * COLUMN_BOUNDARY_MIN_RATIO, median_width * 1.25, 24.0)
    if median_gap > 0:
        min_gap = max(min_gap, median_gap * 2.2)
    return gap >= min_gap


def is_column_detection_candidate(block: Dict[str, Any]) -> bool:
    """过滤不适合参与列边界计算的跨栏标题、短标签和噪声块。"""
    text = str(block.get("text", "") or "")
    compact = normalize_text_key(text)
    if len(compact) < MIN_TEXT_BLOCK_CHARS:
        return False
    if is_page_number_text(text) or FIGURE_TABLE_START_PATTERN.match(text):
        return False
    if float(block.get("visual_heading_score", 0) or 0) >= VISUAL_HEADING_SCORE_THRESHOLD:
        return False
    if is_short_label_text(text) and len(compact) <= 6:
        return False
    return True


def fallback_two_column_ranges(group: List[Dict[str, Any]]) -> List[Tuple[float, float]]:
    """当多栏边界不明显时，保留原有中线双栏回退能力。"""
    if len(group) < COLUMN_MIN_BLOCKS * 2:
        return []
    min_x = min(float(item.get("x0", 0) or 0) for item in group)
    max_x = max(float(item.get("x1", 0) or 0) for item in group)
    mid = (min_x + max_x) / 2
    left_count = sum(1 for item in group if block_x_center(item) <= mid)
    right_count = len(group) - left_count
    if left_count >= COLUMN_MIN_BLOCKS and right_count >= COLUMN_MIN_BLOCKS:
        return [(min_x, mid), (mid, max_x)]
    return []


def detect_column_ranges(group: List[Dict[str, Any]]) -> List[Tuple[float, float]]:
    """在单个 zone 内自动识别 1-4 栏的水平范围。"""
    candidates = [item for item in group if is_column_detection_candidate(item)]
    if len(candidates) < MULTI_COLUMN_MIN_BLOCKS * 2:
        return []

    min_x = min(float(item.get("x0", 0) or 0) for item in group)
    max_x = max(float(item.get("x1", 0) or 0) for item in group)
    logical_width = max_x - min_x
    if logical_width <= 0:
        return []

    ordered = sorted(candidates, key=block_x_center)
    centers = [block_x_center(item) for item in ordered]
    widths = [float(item.get("block_width", 0) or 0) for item in ordered if float(item.get("block_width", 0) or 0) > 0]
    gaps = [centers[index + 1] - centers[index] for index in range(len(centers) - 1)]
    median_gap = median_number(gaps, 0.0)
    median_width = median_number(widths, max(logical_width / 4, 1.0))

    boundary_indexes = [
        index + 1
        for index, gap in enumerate(gaps)
        if is_column_boundary_gap(gap, median_gap, median_width, logical_width)
    ]
    if len(boundary_indexes) + 1 > MAX_LOCAL_COLUMNS:
        ranked = sorted(
            boundary_indexes,
            key=lambda value: gaps[value - 1],
            reverse=True,
        )[: MAX_LOCAL_COLUMNS - 1]
        boundary_indexes = sorted(ranked)

    groups: List[List[Dict[str, Any]]] = []
    start = 0
    for boundary in boundary_indexes:
        groups.append(ordered[start:boundary])
        start = boundary
    groups.append(ordered[start:])

    if len(groups) < 2:
        return fallback_two_column_ranges(group)
    if any(len(items) < MULTI_COLUMN_MIN_BLOCKS for items in groups):
        return fallback_two_column_ranges(group)

    ranges: List[Tuple[float, float]] = []
    previous_end = min_x
    for index, items in enumerate(groups):
        group_min = min(float(item.get("x0", 0) or 0) for item in items)
        group_max = max(float(item.get("x1", 0) or 0) for item in items)
        if index == 0:
            start_x = min_x
        else:
            start_x = (previous_end + group_min) / 2
        if index == len(groups) - 1:
            end_x = max_x
        else:
            next_min = min(float(item.get("x0", 0) or 0) for item in groups[index + 1])
            end_x = (group_max + next_min) / 2
        ranges.append((start_x, end_x))
        previous_end = group_max
    return ranges


def assign_column_id_by_ranges(block: Dict[str, Any], ranges: List[Tuple[float, float]]) -> int:
    """根据列范围给 block 分配局部列号。"""
    if not ranges:
        return 0
    center = block_x_center(block)
    distances = []
    for index, (start_x, end_x) in enumerate(ranges):
        if start_x <= center <= end_x:
            return index
        range_center = (start_x + end_x) / 2
        distances.append((abs(center - range_center), index))
    return min(distances)[1] if distances else 0


def overlaps_multiple_column_ranges(block: Dict[str, Any], ranges: List[Tuple[float, float]]) -> bool:
    x0 = float(block.get("x0", 0) or 0)
    x1 = float(block.get("x1", 0) or 0)
    overlap_count = 0
    for start_x, end_x in ranges:
        overlap = min(x1, end_x) - max(x0, start_x)
        if overlap >= max(8.0, (end_x - start_x) * 0.25):
            overlap_count += 1
    return overlap_count >= 2


def is_cross_column_block(block: Dict[str, Any], ranges: List[Tuple[float, float]], group_min_x: float, group_max_x: float) -> bool:
    if len(ranges) < 2:
        return False
    zone_width = max(group_max_x - group_min_x, 1.0)
    width = max(
        float(block.get("block_width", 0) or 0),
        float(block.get("x1", 0) or 0) - float(block.get("x0", 0) or 0),
    )
    if width >= zone_width * CROSS_COLUMN_WIDTH_RATIO:
        return True
    return overlaps_multiple_column_ranges(block, ranges)


def assign_column_ids_in_zones(blocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """在每个 zone 内判断局部列编号，避免全页分栏干扰跨栏标题。"""
    grouped: Dict[Tuple[int, int, int], List[Dict[str, Any]]] = defaultdict(list)
    for block in blocks:
        grouped[(
            int(block.get("page_number", 0) or 0),
            int(block.get("logical_page", 0) or 0),
            int(block.get("zone_id", 0) or 0),
        )].append(block)

    enriched: List[Dict[str, Any]] = []
    for (_, _, _), group in grouped.items():
        ranges = detect_column_ranges(group)
        column_count = len(ranges) if ranges else 1
        group_min_x = min((float(item.get("x0", 0) or 0) for item in group), default=0.0)
        group_max_x = max((float(item.get("x1", 0) or 0) for item in group), default=0.0)
        copied_group: List[Dict[str, Any]] = []
        for item in group:
            copied = dict(item)
            cross_column = is_cross_column_block(item, ranges, group_min_x, group_max_x)
            copied["cross_column_block"] = cross_column
            copied["local_column_id"] = 0 if cross_column else assign_column_id_by_ranges(item, ranges)
            copied["local_column_count"] = column_count
            copied_group.append(copied)
        cross_y_values = sorted(float(item.get("y0", 0) or 0) for item in copied_group if item.get("cross_column_block"))
        for copied in copied_group:
            y0 = float(copied.get("y0", 0) or 0)
            copied["column_segment_id"] = sum(1 for value in cross_y_values if value < y0 - 0.1)
            enriched.append(copied)
    return enriched


def enrich_sort_keys(blocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """补充逻辑页、zone 和局部列编号，用于阅读顺序排序。"""
    logical_blocks = assign_logical_pages(blocks)
    zoned_blocks = assign_zone_ids(logical_blocks)
    return assign_column_ids_in_zones(zoned_blocks)


def detect_filter_reason(block: Dict[str, Any], repeated: set[str]) -> str:
    """返回当前文本块的过滤原因，空字符串表示保留。"""
    text = str(block.get("text", ""))
    normalized = str(block.get("normalized", "")) or normalize_text_key(text)
    if is_page_number_text(text):
        return "page_number"
    if normalized in repeated:
        return "repeated_header_footer"
    if is_vertical_decoration_text(text):
        return "vertical_decoration"
    return ""


def filter_pdf_layout_noise(
    blocks: List[Dict[str, Any]],
    include_details: bool = False,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]] | Tuple[List[Dict[str, Any]], Dict[str, int], List[Dict[str, Any]]]:
    """过滤页码、重复页眉页脚和竖排装饰文本块。"""
    repeated = repeated_edge_texts(blocks)
    counters = Counter()
    kept: List[Dict[str, Any]] = []
    details: List[Dict[str, Any]] = []
    reason_counter_map = {
        "page_number": "filtered_page_number_count",
        "repeated_header_footer": "filtered_header_footer_count",
        "vertical_decoration": "filtered_vertical_decoration_count",
    }
    for block in blocks:
        reason = detect_filter_reason(block, repeated)
        if reason:
            counters[reason_counter_map.get(reason, f"filtered_{reason}_count")] += 1
            if include_details:
                item = dict(block)
                item["filter_reason"] = reason
                item.setdefault("logical_page", 0)
                item.setdefault("zone_id", None)
                item.setdefault("local_column_id", None)
                item["sort_index"] = None
                details.append(item)
            continue
        item = dict(block)
        item["filter_reason"] = ""
        kept.append(item)
    if include_details:
        return kept, dict(counters), details
    return kept, dict(counters)


def sort_pdf_layout_blocks(blocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """按 page -> logical_page -> zone -> column -> y -> x 排序文本块。"""
    enriched = enrich_sort_keys(blocks)
    sorted_blocks = sorted(
        enriched,
        key=lambda item: (
            int(item.get("page_number", 0) or 0),
            int(item.get("logical_page", 0) or 0),
            int(item.get("zone_id", 0) or 0),
            int(item.get("column_segment_id", 0) or 0),
            1 if item.get("cross_column_block") else 0,
            int(item.get("local_column_id", 0) or 0),
            round(float(item.get("y0", 0) or 0), 1),
            round(float(item.get("x0", 0) or 0), 1),
            int(item.get("block_index", 0) or 0),
        ),
    )
    for index, item in enumerate(sorted_blocks):
        item["sort_index"] = index
    return sorted_blocks


def build_layout_block_details(
    sorted_blocks: List[Dict[str, Any]],
    filtered_details: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """生成用于排查排序和过滤问题的 block 明细。"""
    details: List[Dict[str, Any]] = []
    for block in sorted_blocks:
        details.append({
            "page_number": int(block.get("page_number", 0) or 0),
            "logical_page": int(block.get("logical_page", 0) or 0),
            "zone_id": int(block.get("zone_id", 0) or 0),
            "local_column_id": int(block.get("local_column_id", 0) or 0),
            "local_column_count": int(block.get("local_column_count", 1) or 1),
            "x0": round(float(block.get("x0", 0) or 0), 3),
            "y0": round(float(block.get("y0", 0) or 0), 3),
            "x1": round(float(block.get("x1", 0) or 0), 3),
            "y1": round(float(block.get("y1", 0) or 0), 3),
            "raw_text": str(block.get("raw_text", block.get("text", ""))),
            "text": str(block.get("text", "")),
            "kind": str(block.get("kind", "body") or "body"),
            "font_size_max": round(float(block.get("font_size_max", 0) or 0), 3),
            "font_size_avg": round(float(block.get("font_size_avg", 0) or 0), 3),
            "body_font_size": round(float(block.get("body_font_size", 0) or 0), 3),
            "font_name_main": str(block.get("font_name_main", "")),
            "font_flags": int(block.get("font_flags", 0) or 0),
            "bold_signal": bool(block.get("bold_signal")),
            "color": block.get("color"),
            "visual_heading_score": round(float(block.get("visual_heading_score", 0) or 0), 3),
            "split_from_block": bool(block.get("split_from_block")),
            "split_part": str(block.get("split_part", "")),
            "filter_reason": str(block.get("filter_reason", "")),
            "sort_index": int(block.get("sort_index", 0) or 0),
        })
    for block in filtered_details:
        details.append({
            "page_number": int(block.get("page_number", 0) or 0),
            "logical_page": block.get("logical_page"),
            "zone_id": block.get("zone_id"),
            "local_column_id": block.get("local_column_id"),
            "local_column_count": block.get("local_column_count"),
            "x0": round(float(block.get("x0", 0) or 0), 3),
            "y0": round(float(block.get("y0", 0) or 0), 3),
            "x1": round(float(block.get("x1", 0) or 0), 3),
            "y1": round(float(block.get("y1", 0) or 0), 3),
            "raw_text": str(block.get("raw_text", block.get("text", ""))),
            "text": str(block.get("text", "")),
            "kind": str(block.get("kind", "body") or "body"),
            "font_size_max": round(float(block.get("font_size_max", 0) or 0), 3),
            "font_size_avg": round(float(block.get("font_size_avg", 0) or 0), 3),
            "body_font_size": round(float(block.get("body_font_size", 0) or 0), 3),
            "font_name_main": str(block.get("font_name_main", "")),
            "font_flags": int(block.get("font_flags", 0) or 0),
            "bold_signal": bool(block.get("bold_signal")),
            "color": block.get("color"),
            "visual_heading_score": round(float(block.get("visual_heading_score", 0) or 0), 3),
            "split_from_block": bool(block.get("split_from_block")),
            "split_part": str(block.get("split_part", "")),
            "filter_reason": str(block.get("filter_reason", "")),
            "sort_index": None,
        })
    return sorted(
        details,
        key=lambda item: (
            int(item.get("page_number", 0) or 0),
            1 if item.get("sort_index") is None else 0,
            int(item.get("sort_index") if item.get("sort_index") is not None else 10**9),
            round(float(item.get("y0", 0) or 0), 1),
            round(float(item.get("x0", 0) or 0), 1),
        ),
    )


def summarize_zones(sorted_blocks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """汇总 zone 数量，用于 layout 诊断报告。"""
    zones_by_page: Dict[int, set[Tuple[int, int]]] = defaultdict(set)
    column_count_by_zone: Dict[str, int] = {}
    for block in sorted_blocks:
        page_number = int(block.get("page_number", 0) or 0)
        logical_page = int(block.get("logical_page", 0) or 0)
        zone_id = int(block.get("zone_id", 0) or 0)
        zones_by_page[page_number].add((logical_page, zone_id))
        zone_key = f"{page_number}:{logical_page}:{zone_id}"
        column_count = int(block.get("local_column_count", 1) or 1)
        column_count_by_zone[zone_key] = max(column_count_by_zone.get(zone_key, 1), column_count)
    zone_counts = [len(values) for values in zones_by_page.values()]
    zone_count = sum(zone_counts)
    column_counts = list(column_count_by_zone.values())
    return {
        "zone_count": zone_count,
        "max_zone_count_per_page": max(zone_counts) if zone_counts else 0,
        "avg_zone_count_per_page": round(zone_count / max(len(zones_by_page), 1), 3),
        "max_column_count_per_zone": max(column_counts) if column_counts else 1,
        "multi_column_zone_count": sum(1 for value in column_counts if value > 1),
        "column_count_by_zone": column_count_by_zone,
    }


def extract_pdf_layout_text(pdf_path: str, return_blocks: bool = False, return_structured: bool = False):
    """抽取版面感知的纯文本，并返回诊断信息。"""
    blocks, diagnostics = extract_pdf_blocks_with_geometry(pdf_path)
    page_count = int(diagnostics.get("page_count", 0) or 0)
    wide_page_count = int(diagnostics.get("wide_page_count", 0) or 0)
    keyed_blocks = enrich_sort_keys(blocks)
    keyed_blocks, visual_stats = add_visual_heading_scores(keyed_blocks)
    filtered_blocks, filter_stats, filtered_details = filter_pdf_layout_noise(keyed_blocks, include_details=True)
    sorted_blocks = sort_pdf_layout_blocks(filtered_blocks)
    sorted_blocks, parallel_split_stats = split_parallel_heading_blocks(sorted_blocks)
    ordered_blocks, parallel_stats = reorder_parallel_heading_sections(sorted_blocks)
    repaired_blocks, paragraph_stats = repair_layout_paragraphs(ordered_blocks)
    repaired_blocks, catalog_stats = mark_catalog_blocks(repaired_blocks)
    repaired_blocks, cover_stats = mark_cover_title_blocks(repaired_blocks)
    repaired_blocks, semantic_stats = mark_semantic_heading_blocks(repaired_blocks)
    repaired_blocks, weak_visual_stats = mark_weak_visual_heading_blocks(repaired_blocks)
    catalog_page_numbers = set(catalog_stats.get("catalog_page_numbers", []))
    for item in filtered_details:
        if int(item.get("page_number", 0) or 0) in catalog_page_numbers:
            item["kind"] = "catalog"
    visual_stats["visual_heading_candidate_count"] = sum(
        1
        for block in repaired_blocks
        if str(block.get("kind", "body") or "body") not in {"catalog", "cover_title"}
        and float(block.get("visual_heading_score", 0) or 0) >= VISUAL_HEADING_SCORE_THRESHOLD
    )
    block_details = build_layout_block_details(repaired_blocks, filtered_details)
    structured_lines = build_structured_lines(repaired_blocks)
    lines = [
        str(block.get("text", "")).strip()
        for block in repaired_blocks
        if str(block.get("text", "")).strip()
        and str(block.get("kind", "body") or "body") != "cover_title"
    ]
    text = "\n".join(lines)
    complex_layout = (
        wide_page_count >= MIN_COMPLEX_WIDE_PAGES
        and (wide_page_count / max(page_count, 1)) >= COMPLEX_WIDE_PAGE_RATIO
    )
    diagnostics.update({
        "complex_layout": bool(complex_layout),
        "strategy": "pdf_layout",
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
