"""标题规则与本地文档落盘工具。

这个模块只负责“规则侧”的能力，不处理远端请求，也不承担主流程编排。
它的核心价值是把标题识别、标题匹配、层级初判和 docx 写回这些高频规则集中到一处，
这样后续排查“为什么这一行被识别成标题 / 为什么这一层级被判错”时，维护者可以只看这里。

主要职责：
1. 识别各种中文/英文编号标题前缀；
2. 判断一行更像标题还是正文；
3. 清洗标题文本，用于更稳定地比较两个标题；
4. 给标题做规则初判层级和重编号辅助；
5. 将统一结构写回 docx。

注意：
- 这里的层级判断是“规则初判”，不是最终真值；
- 最终结果仍会受到主链上下文、TOC 直提、LLM 判级等上游逻辑影响。
"""

import re
from typing import Dict, List, Optional, Tuple, Union

from docx import Document
from docx.shared import Pt


# 规则相关常量统一收口在这里，方便后续单独维护和测试。
# 这一层的设计目标偏“保守”：
# - 尽量先抓住结构性非常强的标题特征；
# - 尽量避免把正文误判成标题；
# - 宁可少抓一点候选，也尽量不把整段正文错误抬成标题。
MAX_HEADING_LEVEL = 6
XML_ILLEGAL_CHAR_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def sanitize_xml_text(text: object) -> str:
    """清理 Word XML 不允许的控制字符，保留正常换行和制表符。"""
    if text is None:
        return ""
    return XML_ILLEGAL_CHAR_PATTERN.sub("", str(text))


def _split_markdown_table_row(line: str) -> List[str]:
    """拆分一行 Markdown 表格，保留简单单元格文本。"""
    stripped = line.strip()
    if not stripped.startswith("|") or not stripped.endswith("|"):
        return []
    return [sanitize_xml_text(cell.strip().replace("\\|", "|")) for cell in stripped.strip("|").split("|")]


def _is_markdown_separator_row(cells: List[str]) -> bool:
    """判断 Markdown 表格第二行是否为分隔符。"""
    if not cells:
        return False
    return all(re.fullmatch(r":?-{3,}:?", cell.strip()) for cell in cells)


def parse_markdown_table(text: str) -> Optional[List[List[str]]]:
    """将简单 Markdown 表格解析为二维数组；不符合时返回 None。"""
    lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
    if len(lines) < 3:
        return None
    rows = [_split_markdown_table_row(line) for line in lines]
    if any(not row for row in rows) or not _is_markdown_separator_row(rows[1]):
        return None
    column_count = len(rows[0])
    if column_count == 0 or any(len(row) != column_count for row in rows):
        return None
    return [rows[0], *rows[2:]]


def parse_captioned_inline_markdown_table(text: str) -> Tuple[str, Optional[List[List[str]]]]:
    """识别“标题 + 被压平的 Markdown 表格”，返回标题和表格行。"""
    value = str(text or "").strip()
    if "\n" in value or "||" not in value:
        return "", None
    first_pipe = value.find("|")
    if first_pipe <= 0:
        return "", None
    caption = sanitize_xml_text(value[:first_pipe].strip())
    parts = [part.strip() for part in re.split(r"\s*\|\|\s*", value[first_pipe:]) if part.strip()]
    if len(parts) < 3:
        return "", None

    lines: List[str] = []
    for part in parts:
        line = part.strip()
        if not line.startswith("|"):
            line = f"| {line}"
        if not line.endswith("|"):
            line = f"{line} |"
        lines.append(line)

    rows = [_split_markdown_table_row(line) for line in lines]
    if any(not row for row in rows) or not _is_markdown_separator_row(rows[1]):
        return "", None
    column_count = max(len(row) for row in rows)
    if column_count == 0:
        return "", None
    normalized_rows = [row + [""] * (column_count - len(row)) for row in rows]
    return caption, [normalized_rows[0], *normalized_rows[2:]]


def add_word_table(doc: Document, rows: List[List[str]]) -> None:
    """把二维数组写为 Word 原生表格。"""
    if not rows:
        return
    table = doc.add_table(rows=len(rows), cols=len(rows[0]))
    try:
        table.style = "Table Grid"
    except Exception:
        pass
    for row_index, row in enumerate(rows):
        for col_index, cell_text in enumerate(row):
            table.cell(row_index, col_index).text = sanitize_xml_text(cell_text)

# 显式标题前缀规则。
# 这组正则主要服务两个场景：
# 1. 快速判断一行是否带明显的标题编号；
# 2. 在后续做标题归一化时，把编号前缀剥掉，只留下标题正文。
#
# 规则覆盖顺序从“结构最强”到“结构较弱”：
TITLE_PATTERNS = [
    r"^第[一二三四五六七八九十百0-9]+[章节条]", # - 第...章 / 第...节 / 第...条
    r"^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+[\s]*", # - 1.1.1.1 这类多级数字编号
    r"^[0-9]+\.[0-9]+\.[0-9]+[\s]*", # - 1.1.1
    r"^[0-9]+\.[0-9]+[\s]*", # - 1.1 
    r"^[一二三四五六七八九十百0-9a-zA-Z]+[、,，\.\)）]\s*", # - 一、 / 1. / A) / a. 这类单层编号
    r"^[（\(][一二三四五六七八九十百0-9a-zA-Z]+[\)）][\s]*", # - （一） / (1) 这类带括号编号
    r"^[\u2460-\u2473]", # - ① ② ③ 这类圈号编号
]

LEVEL_ONE_MAP = {
    "": "0", "一": "1", "二": "2", "三": "3", "四": "4", "五": "5",
    "六": "6", "七": "7", "八": "8", "九": "9", "十": "10", "十一": "11",
    "十二": "12", "十三": "13", "十四": "14", "十五": "15", "十六": "16",
    "十七": "17", "十八": "18", "十九": "19", "二十": "20",
}

CHINESE_NUMS = {
    1: "一", 2: "二", 3: "三", 4: "四", 5: "五",
    6: "六", 7: "七", 8: "八", 9: "九", 10: "十",
}

# 语义弱信号关键词。
# 当一行没有明确编号前缀时，才会把这些关键词拿出来辅助判断。
# 这组词本身不够强，因此只在“文本很短、上下文很弱”的场景下才参与加分。
TITLE_KEYWORDS = (
    "功能", "板块", "专区", "动态", "资讯", 
    "页面", "客户", "问题", "收益", "区域",
    "列表", "投资", "日期", "产品", "公告", 
    "提示", "计划", "信息", "范围", "要求",
    "概况", "说明", "风险", "揭示", "背景", 
)

# 常见标题结尾词。
# 例如“功能说明”“风险揭示”“页面概况”这类短词标题，虽然不一定带编号，
# 但结尾形态比较稳定，因此可以作为一个弱信号参与判断。
TITLE_END_WORDS = (
    "功能", "说明", "页面", "区域", "列表", "信息", "动态", "专区", "提示",
    "范围", "概况", "揭示", "风险", "背景", "要求",
)


def has_sentence_punctuation(text: str) -> bool:
    """判断文本是否带明显的句子终止标点。

    这里的目的是快速识别“更像一句完整陈述”的文本。
    一旦出现句号、问号、感叹号、分号，通常说明这行更接近正文句，而不是标题。
    这条规则是保守过滤，不保证 100% 准确，但能有效压掉大量正文误判。
    """
    return bool(re.search(r"[。！？!?；;]", text))


def has_inline_clause_punctuation(text: str) -> bool:
    """判断文本内部是否有逗号、冒号这类分句标点。

    这类标点不像句号那样几乎直接指向正文，但会显著增加“这是一句展开说明”的概率。
    后续 `is_likely_body_sentence()` 和 `is_title_line()` 会把它当作正文弱信号。
    """
    return bool(re.search(r"[，,：:]", text))


def split_known_title_prefix(line: str, known_titles: List[str]) -> Tuple[Optional[str], str]:
    """把“标题 + 同行正文”的一整行拆成两部分。

    例如：
    - `一、分析思路  本节主要...`
    会尽量拆成：
    - 标题：`一、分析思路`
    - 剩余正文：`本节主要...`

    这条规则依赖“已知标题列表”，因此特别适合 TOC 已知场景：
    - 如果 Word 已经给了 TOC；
    - 或 LLM 已经确认了标题列表；
    那么我们优先把一整行里与已知标题前缀对齐的那一段抠出来。

    当前实现是保守策略：
    - 先尝试原文前缀匹配；
    - 再尝试归一化后的前缀匹配；
    - 最后对短残缺标题做一次唯一尾部匹配；
    - 一旦匹配成功，就把余下部分视为同一行里的正文。

    它的局限也很明显：
    - 如果 `line` 里的段落边界已经被外部解析打平；
    - 或标题文本本身被改写、截断；
    就可能拆不出来，后续会影响标题匹配率。
    """
    raw_line = (line or "").strip().strip("$")
    normalized_line = normalize_title_text(raw_line)
    sorted_titles = sorted(
        known_titles,
        key=lambda value: len(normalize_title_text(value)),
        reverse=True,
    )
    for title in sorted_titles:
        title = str(title or "").strip()
        if not title:
            continue
        if raw_line == title:
            return title, ""
        if raw_line.startswith(title):
            trailing = raw_line[len(title):]
            if not trailing:
                return title, ""
            if re.match(r"^[\s:：,，;；。.!?！？、）)]", trailing):
                return title, trailing.strip()
        normalized_title = normalize_title_text(title)
        if normalized_title and normalized_line == normalized_title:
            return title, ""

    if 2 <= len(normalized_line) <= 16 and not has_sentence_punctuation(raw_line):
        suffix_matches: List[str] = []
        for title in sorted_titles:
            title = str(title or "").strip()
            if not re.search(r"[,，、:：]", title):
                continue
            suffix = re.split(r"[,，、:：]", title)[-1].strip()
            normalized_suffix = normalize_title_text(suffix)
            if normalized_suffix and normalized_suffix == normalized_line:
                suffix_matches.append(title)
        if len(set(suffix_matches)) == 1:
            return suffix_matches[0], ""
    return None, raw_line


def extract_title_marker(text: str) -> Tuple[str, str]:
    """从标题行里抽取编号标记及其类型。

    返回值示例：
    - ("chinese", "一")
    - ("numeric", "1")
    - ("nested_numeric", "1.1.2")
    - ("alpha", "a")

    这里抽取的是“编号标记”，不是最终标题正文。
    这个函数主要服务于两件事：
    - 给 `infer_title_level()` 提供编号形态依据；
    - 给 `get_rank()` 提供重编号时可复用的标记类型。

    返回的 `marker_type` 表示编号的结构类别，而不是层级本身。
    例如：
    - `1.1.2` 是 nested_numeric，但它具体映射到几级标题，要交给 `infer_title_level()` 决定。
    """
    raw = str(text or "").strip().strip("$")
    if not raw:
        return "", ""
    patterns = [
        ("chapter", r"^(第[\u4e00-\u9fff0-9]+[章节条])\s*"),
        ("nested_numeric", r"^((?:\d+\.){1,5}\d+)\.?\s*"),
        ("numeric", r"^(\d+)[\.\)\uff09]\s*"),
        ("alpha", r"^([A-Za-z])[\.\)\uff09]\s*"),
        ("bracketed", r"^[\(\uff08]([0-9A-Za-z\u4e00-\u9fff]+)[\)\uff09]\s*"),
        ("chinese", r"^([\u4e00-\u9fff]+)[、,，.]\s*"),
        ("circled", r"^([\u2460-\u2473])\s*"),
    ]
    for marker_type, pattern in patterns:
        match = re.match(pattern, raw)
        if match:
            return marker_type, match.group(1)
    return "", ""


def remove_title_patterns(text: str, patterns: List[str]) -> str:
    """去掉标题前缀，只保留真正的标题文本。

    这一步是标题归一化的基础：
    - `一、行业概况`
    - `1. 行业概况`
    - `（一）行业概况`
    经过这里都会尽量被清洗成 `行业概况`。

    这里故意只做“前缀剥离”，不做模糊改写：
    - 不改正文内容；
    - 不猜同义词；
    - 不补字；
    这样做的好处是结构稳定，坏处是容错有限。
    """
    raw = str(text or "").strip().strip("$")
    match = re.match(
        r"^(?:第[\u4e00-\u9fff0-9]+[章节条]|(?:\d+\.){1,5}\d+\.?|\d+[\.\)\uff09]|[A-Za-z][\.\)\uff09]|[\u2460-\u2473])\s*",
        raw,
    )
    if match:
        raw = raw[match.end():]
    else:
        chinese_match = re.match(r"^([\u4e00-\u9fff]+)[、,，.]\s*", raw)
        bracketed_match = re.match(r"^[\(\uff08]([0-9A-Za-z\u4e00-\u9fff]+)[\)\uff09]\s*", raw)
        if chinese_match and chinese_match.group(1) in LEVEL_ONE_MAP:
            raw = raw[chinese_match.end():]
        elif bracketed_match:
            marker = bracketed_match.group(1)
            if marker.isdigit() or len(marker) == 1 and marker.isalpha() or marker in LEVEL_ONE_MAP:
                raw = raw[bracketed_match.end():]
    return raw.lstrip("、,，. )）").strip("$").strip()


def normalize_title_text(text: str) -> str:
    """规范化标题文本，用于更稳地做标题匹配。

    当前归一化链只有三步：
    1. 去标题编号前缀；
    2. 去多余空白；
    3. 去尾部常见标点和括号。

    这里不会做模糊相似度比较，只做“规则化后尽量变成同一个字符串”。
    因此它适合：
    - 编号形式不同但正文相同的标题；
    不适合：
    - 标题被改写；
    - 标题有 OCR 缺字；
    - 标题被拼接了大量正文。
    """
    text = remove_title_patterns(str(text or ""), TITLE_PATTERNS)
    text = re.sub(r"\s+", "", text)
    return text.strip("，,。；;：:、()（）[]【】")


def titles_match(left: str, right: str) -> bool:
    """比较两个标题是否视为同一个标题。

    名字叫“match”，但当前实现并不是模糊匹配，而是：
    - 左右两边分别做 `normalize_title_text()`；
    - 归一化后做严格全等比较。

    这种做法的优点是：
    - 规则稳定；
    - 几乎不会把两个不同标题误判成同一个；
    缺点是：
    - 对 OCR 噪声、外部解析改写、断行拼接的容错比较弱。
    """
    left_norm = normalize_title_text(left)
    right_norm = normalize_title_text(right)
    return bool(left_norm and right_norm and left_norm == right_norm)


def strip_catalog_page_marker(text: str) -> str:
    """去掉目录页行末常见的点线和页码标记。"""
    cleaned = str(text or "").strip()
    cleaned = re.sub(r"(?:\.{2,}|…{2,}|·{2,}|-{2,}|_{2,}|\t)\s*\d+\s*$", "", cleaned).strip()
    cleaned = re.sub(r"\s+\d+\s*$", "", cleaned).strip()
    return cleaned


def is_catalog_heading_line(text: str) -> bool:
    """判断一行是否是“目录 / contents”标题。"""
    normalized = normalize_title_text(text)
    lowered = str(text or "").strip().lower()
    return normalized == "目录" or lowered == "contents"


def line_matches_toc_title(text: str, toc_titles: List[str]) -> bool:
    """判断一行文本是否匹配 TOC 中的任一标题。"""
    cleaned = strip_catalog_page_marker(text)
    return any(titles_match(cleaned, title) for title in toc_titles if title)


def mark_catalog_lines(
    parsed_text: str,
    toc_titles: List[str],
    scan_limit: int = 120,
) -> Tuple[List[Dict[str, str]], Dict[str, Union[int, str]]]:
    """识别文档开头目录页，并把目录项标记为 catalog。"""
    raw_lines = parsed_text.splitlines()
    structured_lines = [{"text": line.strip().strip("$"), "kind": "body"} for line in raw_lines]
    meta: Dict[str, Union[int, str]] = {"catalog_count": 0, "start_reason": ""}
    if not raw_lines or not toc_titles:
        return structured_lines, meta

    effective_scan_limit = min(len(raw_lines), scan_limit)
    line_infos: List[Dict[str, Union[str, bool]]] = []
    for raw_line in raw_lines[:effective_scan_limit]:
        line = raw_line.strip().strip("$")
        has_leader = bool(re.search(r"(?:\.{2,}|\u2026{2,}|\u00b7{2,}|-{2,}|_{2,}|\t)\s*\d+\s*$", raw_line))
        has_trailing_page = bool(re.search(r"\s+\d+\s*$", raw_line))
        is_heading = is_catalog_heading_line(line)
        matches_toc = line_matches_toc_title(line, toc_titles)
        line_infos.append(
            {
                "text": line,
                "is_heading": is_heading,
                "matches_toc": matches_toc,
                "has_page_feature": has_leader or (matches_toc and has_trailing_page),
            }
        )

    catalog_start: Optional[int] = None
    catalog_start_reason = ""
    for index, item in enumerate(line_infos):
        if bool(item["is_heading"]):
            catalog_start = index
            catalog_start_reason = "catalog_heading"
            break
        if bool(item["matches_toc"]) and bool(item["has_page_feature"]):
            catalog_start = index
            catalog_start_reason = "toc_match_with_page_feature"
            break

    if catalog_start is None:
        return structured_lines, meta

    matched_catalog_lines = 0
    non_catalog_streak = 0
    catalog_indexes = set()
    for index in range(catalog_start, len(line_infos)):
        item = line_infos[index]
        line = str(item["text"]).strip()
        if not line:
            if matched_catalog_lines > 0 and non_catalog_streak == 0:
                catalog_indexes.add(index)
            continue

        is_catalog_line = bool(item["is_heading"]) or (
            bool(item["matches_toc"])
            and bool(item["has_page_feature"])
        )

        if is_catalog_line:
            catalog_indexes.add(index)
            matched_catalog_lines += 1
            non_catalog_streak = 0
            continue

        if matched_catalog_lines == 0:
            continue

        non_catalog_streak += 1
        if non_catalog_streak >= 2:
            break

    for index in catalog_indexes:
        if index < len(structured_lines):
            structured_lines[index]["kind"] = "catalog"

    meta["catalog_count"] = len(catalog_indexes)
    meta["start_reason"] = catalog_start_reason
    return structured_lines, meta


def matches_title_pattern(line: str) -> bool:
    """判断一行是否命中了任意显式标题前缀规则。

    这是“标题强信号”判断：
    - 只要显式命中编号模式，就倾向把它视为标题候选；
    - 不依赖上下文；
    - 也不关心这行语义上讲了什么。
    """
    return any(re.match(pattern, line) for pattern in TITLE_PATTERNS) or bool(extract_title_marker(line)[0])


def is_likely_body_sentence(line: str) -> bool:
    """判断一行是否更像正文句，而不是标题。

    这是正文过滤器，设计目标非常明确：
    - 尽量保守地把正文压回正文；
    - 避免大段陈述句误判成标题。

    当前主要把以下特征当成正文信号：
    - 行很长；
    - 有句末标点；
    - 有明显分句标点且整体长度不短。

    编号只作为结构信号。判断正文特征时会先移除编号，避免长条款正文绕过过滤。
    """
    line = (line or "").strip().strip("$")
    if not line:
        return False
    content = remove_title_patterns(line, TITLE_PATTERNS) if extract_title_marker(line)[0] else line
    if not content:
        return False
    if has_sentence_punctuation(content):
        return True
    if has_inline_clause_punctuation(content) and len(content) > 12:
        return True
    return False


def is_title_line(line: str, prev_line: str = "", next_line: str = "") -> bool:
    """基于规则和上下文，保守判断一行是不是标题。

    这是“没有稳定 TOC 时”的规则兜底判断器，优先级大致是：
    1. 明显编号前缀 -> 倾向标题；
    2. 明显正文句特征 -> 倾向正文；
    3. 日期、页码、纯数字等噪声 -> 倾向正文；
    4. 极短的结构化短句 + 边界位置 -> 可作为标题弱信号。

    `prev_line` / `next_line` 的作用是帮助判断“这一行是不是独立的小标题”：
    - 如果一行很短，又恰好位于段落边界，更可能是标题；
    - 如果前后都是正文，且本行自身也像句子，就更可能是正文。

    这条规则本质上是保守启发式，不追求抓全所有标题，
    而是尽量在无模型或模型不可用时维持一个可接受的候选集合。
    """
    line = (line or "").strip().strip("$")
    prev_line = (prev_line or "").strip().strip("$")
    next_line = (next_line or "").strip().strip("$")
    if not line:
        return False
    if is_likely_body_sentence(line):
        return False
    if matches_title_pattern(line):
        return True
    if len(line) > 30:
        return False
    if re.search(r"[。，；！？=]", line) or re.search(r".*\t.*\d+$", line) or re.fullmatch(r"\d+", line):
        return False
    date_patterns = [
        r"\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日",
        r"\d{4}\s*年\s*\d{1,2}\s*月",
        r"\d{1,2}\s*月\s*\d{1,2}\s*日",
        r"\d{4}\s*[-/\.]\s*\d{1,2}\s*[-/\.]\s*\d{1,2}",
    ]
    if any(re.search(pattern, line) for pattern in date_patterns):
        return False
    if any(line.endswith(word) for word in TITLE_END_WORDS) and len(line) <= 20:
        return True
    if any(keyword in line for keyword in TITLE_KEYWORDS) and len(line) <= 15 and (not prev_line or not next_line):
        return True
    if len(line) <= 15 and (not prev_line or not next_line) and not has_inline_clause_punctuation(line):
        return True
    return False


def arabic_to_chinese(num: int) -> str:
    """把阿拉伯数字转成中文一级标题编号。

    这里服务于最终导出阶段的一级标题重编号，
    例如把 `1` 转成 `一`，再由上游拼成 `一、标题`。
    它不是通用中文数字库，只覆盖当前文档标题场景需要的范围。
    """
    if num <= 10:
        return CHINESE_NUMS[num]
    if num < 20:
        return "十" + CHINESE_NUMS[num % 10]
    if num < 100:
        tens = CHINESE_NUMS[num // 10] + "十"
        return tens + (CHINESE_NUMS[num % 10] if num % 10 else "")
    hundreds = CHINESE_NUMS[num // 100] + "百"
    return hundreds + (arabic_to_chinese(num % 100) if num % 100 else "")


def json_to_docx(data: List[Dict[str, Union[str, int]]], output_path: str) -> None:
    """把统一的 `annotate_result` 结构写回 docx。

    输入要求：
    - 每条记录至少包含 `content` 和 `level`；
    - `level` 可以是：
      - `"para"`：普通正文；
      - `"title"`：未明确层级、但需要以标题样式输出；
      - `1..MAX_HEADING_LEVEL`：明确的标题层级。

    当前映射规则：
    - `para` -> 普通段落，字号固定 12pt；
    - `title` -> `add_heading(..., level=0)`；
    - 整数层级 -> `add_heading(..., level=int(level))`。

    注意：
    - 这里不会重新判断标题真假；
    - 也不会重新推断层级；
    - 它只负责忠实地把上游已经确定好的结构写回 Word。
    """
    doc = Document()
    for record in data:
        content = sanitize_xml_text(record["content"])
        if not content:
            continue
        level = record["level"]
        if level == "title":
            doc.add_heading(content, level=0)
        elif level == "para":
            table_rows = parse_markdown_table(content)
            if table_rows:
                add_word_table(doc, table_rows)
            else:
                table_caption, inline_table_rows = parse_captioned_inline_markdown_table(content)
                if inline_table_rows:
                    if table_caption:
                        para = doc.add_paragraph(table_caption)
                        for run in para.runs:
                            run.font.size = Pt(12)
                    add_word_table(doc, inline_table_rows)
                else:
                    para = doc.add_paragraph(content)
                    for run in para.runs:
                        run.font.size = Pt(12)
        else:
            doc.add_heading(content, level=int(level))
    doc.save(output_path)


def get_rank(content: str) -> Tuple[str, str]:
    """从标题文本里提取当前编号和父编号。

    这个函数主要服务于重编号和层级识别，便于后面统一格式。

    它不是通用标题解析器，只关心“当前标题前缀里能不能抽出一个可比较的编号”。
    返回的两个值分别表示：
    - 当前编号；
    - 父级编号（如果存在）。

    对多级数字标题如 `1.2.3`，这里会把：
    - 当前编号视为 `3`
    - 父级编号视为 `2`
    这样后面做层级和排序时更容易复用。
    """
    marker_type, marker_value = extract_title_marker(content)
    if not marker_type:
        return "0", "0"
    if marker_type == "nested_numeric":
        parts = marker_value.split(".")
        if len(parts) >= 2:
            return parts[-1], parts[-2]
        return parts[-1], "0"
    if marker_type == "numeric":
        return marker_value, "0"
    if marker_type == "alpha":
        return marker_value.lower(), "0"
    if marker_type == "circled":
        rank_char = marker_value.encode("unicode_escape").decode("ascii")[2:]
        return str(int(rank_char, 16) - int("2460", 16) + 1), "0"
    rank = marker_value if re.match(r"[A-Za-z0-9]+", marker_value) else LEVEL_ONE_MAP.get(marker_value, "0")
    return rank, "0"


def infer_title_level(title: str, prefer_nested_numeric: bool = False) -> int:
    """基于规则对标题做一个初始层级判断。

    这里的层级只是“规则初判”，后面仍可能被上下文或 LLM 调整。

    规则优先级大致是：
    - `第...章 / 第...节` -> 一级；
    - `1.1 / 1.1.1 / 1.1.1.1` -> 按嵌套层数推断；
    - `一、` -> 一级；
    - `1.` -> 默认一级，但在 `prefer_nested_numeric=True` 时会更偏向二级；
    - `（一）`、`a.`、`①` -> 通常视为二级；
    - 没有明确编号时，再退回语义短词规则。

    `prefer_nested_numeric` 的存在，是为了适配一种常见文档风格：
    - 一级标题用中文编号，如 `一、二、三、`
    - 二级标题才开始用 `1. 2. 3.`
    这时单独出现的 `1.` 更可能是二级标题，而不是一级标题。
    """
    title = title.strip().strip("$")
    if not title:
        return 0
    if is_likely_body_sentence(title):
        return 0
    marker_type, marker_value = extract_title_marker(title)
    if marker_type == "chapter":
        return 1
    if marker_type == "nested_numeric":
        return min(len(marker_value.split(".")) + 1, MAX_HEADING_LEVEL)
    if marker_type == "chinese":
        return 1
    if marker_type == "numeric":
        return 2 if prefer_nested_numeric else 1
    if marker_type == "bracketed":
        return 2
    if marker_type in {"alpha", "circled"}:
        return 2
    return 0
