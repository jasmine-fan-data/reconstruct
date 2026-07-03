from __future__ import annotations

import copy
import difflib
import json
import logging
import re
import sys
import time
import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from log import init_logger


logger = init_logger(name="reconstruct_quality_eval")

SCRIPT_DIR = Path(__file__).resolve().parent
SUPPORTED_RAW_SUFFIXES = {".pdf", ".docx", ".txt"}
DEFAULT_COVERAGE_SEGMENT_LEN = 80
DEFAULT_SHORT_CONTENT_LIMIT = 20
EXCEL_ILLEGAL_CHAR_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

RECONSTRUCT_QUALITY_EVAL_DEFAULTS: Dict[str, Any] = {
    "content_limit": 384,
    "corpus_limit": 1365,
    "content_warning_limit": 300,
    "similarity_threshold": 0.90,
    "extreme_content_limit": 512,
    "extreme_corpus_limit": 2048,
    "content_oversized_ratio_threshold": 0.05,
    "direct_pass_similarity_threshold": 0.85,
    "conditional_pass_similarity_threshold": 0.80,
    "manual_check_similarity_threshold": 0.70,
    "order_score_pass_threshold": 0.80,
    "order_score_warning_threshold": 0.70,
    "duplicate_content_ratio_threshold": 0.30,
    "short_content_ratio_threshold": 0.50,
}


QUALITY_SUMMARY_FIELDS = [
    "pass",
    "manual_check",
    "decision_level",
    "grade",
    "decision_reason",
    "reference_source",
    "preferred_reference_source",
    "chunk_count",
    "similarity",
    "raw_file_similarity",
    "parsed_reference_similarity",
    "coverage_ratio",
    "order_score",
    "length_pass",
]


def load_json(path: Path) -> Any:
    """读取 JSON 文件并兼容 UTF-8 BOM，返回解析后的 Python 对象。"""
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data: Any) -> None:
    """将评估结果或中间数据按 UTF-8 JSON 格式写入指定路径。"""
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def sanitize_excel_text(text: object) -> str:
    """清洗 Excel 单元格不支持的 XML 控制字符。"""
    if text is None:
        return ""
    return EXCEL_ILLEGAL_CHAR_PATTERN.sub("", str(text))


def annotate_result_to_text(annotate_result_path: Path) -> str:
    """从标注结果 JSON 中提取 content 字段，拼成重构后的纯文本。"""
    data = load_json(annotate_result_path)
    if not isinstance(data, list):
        raise ValueError(f"annotate result must be a JSON list: {annotate_result_path}")

    lines: List[str] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        content = str(item.get("content", "")).strip()
        if content:
            lines.append(content)

    if not lines:
        raise ValueError(f"annotate result contains no content: {annotate_result_path}")
    return "\n".join(lines)


def load_annotate_contents(annotate_result_path: Path) -> List[str]:
    """读取 annotate_result.json 中的 content 列表，用于超限切片定位。"""
    data = load_json(annotate_result_path)
    if not isinstance(data, list):
        return []

    contents: List[str] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        content = str(item.get("content", "") or "").strip()
        if content:
            contents.append(content)
    return contents


def read_txt(path: Path) -> str:
    """读取 TXT 原始文件，优先尝试 UTF-8，再兼容常见中文编码。"""
    for encoding in ("utf-8", "gb18030"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="ignore")


def extract_pdf_text(path: Path) -> str:
    """使用 PyMuPDF 从 PDF 原始文件中抽取按页拼接的文本。"""
    try:
        import fitz  # type: ignore
    except ImportError as exc:
        raise RuntimeError("PyMuPDF is required to extract text from PDF files") from exc

    doc = fitz.open(str(path))
    try:
        return "\n".join(page.get_text("text") for page in doc)
    finally:
        doc.close()


def extract_docx_text(path: Path) -> str:
    """使用 python-docx 从 DOCX 原始文件中抽取非空段落文本。"""
    try:
        from docx import Document  # type: ignore
    except ImportError as exc:
        raise RuntimeError("python-docx is required to extract text from DOCX files") from exc

    doc = Document(str(path))
    return "\n".join(paragraph.text.strip() for paragraph in doc.paragraphs if paragraph.text.strip())


def extract_raw_text(path: Path) -> str:
    """根据原始文件后缀选择对应的文本抽取方式，并校验支持范围。"""
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return read_txt(path)
    if suffix == ".pdf":
        return extract_pdf_text(path)
    if suffix == ".docx":
        return extract_docx_text(path)
    if suffix == ".doc":
        raise ValueError("raw .doc is not supported; please convert it to .docx first")
    raise ValueError(f"unsupported raw file suffix: {suffix}. Supported: {sorted(SUPPORTED_RAW_SUFFIXES)}")


def normalize_for_similarity(text: str) -> str:
    """将文本转为适合相似度比较的形式，去除空白和全角空格差异。"""
    text = str(text or "").replace("\u3000", " ")
    return re.sub(r"\s+", "", text)


def preview_text(text: object, limit: int) -> str:
    """生成报告中使用的短文本预览。"""
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    return value[:limit]


def find_annotate_index(chunk: Dict[str, str], annotate_contents: List[str]) -> int:
    """在重构结果段落中定位 chunk 来源，找不到返回 -1。"""
    candidates = [chunk.get("content", ""), extract_corpus_body(chunk.get("corpus", ""))]
    normalized_contents = [normalize_for_similarity(content) for content in annotate_contents]
    for candidate in candidates:
        normalized = normalize_for_similarity(candidate)
        if not normalized:
            continue
        for index, content in enumerate(normalized_contents):
            if normalized in content or content in normalized:
                return index
    return -1


def find_normalized_char_pos(text: str, snippet: str, min_len: int = 20) -> int:
    """在归一化文本中搜索片段位置，找不到返回 -1。"""
    normalized_chars: List[str] = []
    raw_offsets: List[int] = []
    for index, char in enumerate(str(text or "")):
        if re.match(r"\s", char) or char == "\u3000":
            continue
        normalized_chars.append(char)
        raw_offsets.append(index)
    normalized_text = "".join(normalized_chars)
    normalized_snippet = normalize_for_similarity(snippet)
    if len(normalized_snippet) < min_len:
        return -1
    for size in (120, 80, 50):
        probe = normalized_snippet[:size]
        if len(probe) >= min_len:
            pos = normalized_text.find(probe)
            if pos >= 0:
                return raw_offsets[pos] if pos < len(raw_offsets) else -1
    return -1


def find_raw_char_pos(chunk: Dict[str, str], raw_text: str) -> int:
    """在原文抽取文本中定位 chunk，找不到返回 -1。"""
    for candidate in (chunk.get("content", ""), extract_corpus_body(chunk.get("corpus", ""))):
        pos = find_normalized_char_pos(raw_text, candidate)
        if pos >= 0:
            return pos
    return -1


def import_chunker():
    """动态导入重构评估所需的切片函数，并处理运行环境兼容性。"""
    if not hasattr(time, "tzset"):
        setattr(time, "tzset", lambda: None)

    warnings.filterwarnings("ignore", message=".*doesn't match a supported version.*")

    if str(SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPT_DIR))
    try:
        from gen_cc_chunk_nozd import gen_chunk_with_list  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "failed to import gen_cc_chunk_nozd.gen_chunk_with_list. "
            "Make sure gen_cc_chunk_nozd.py and its dependencies are available. "
            f"Original import error: {exc}"
        ) from exc
    return gen_chunk_with_list


def normalize_chunks(raw_chunks: Any) -> List[Dict[str, str]]:
    """将切片函数返回的不同结构统一转换为 content/corpus/content_no 字典列表。"""
    if not isinstance(raw_chunks, list):
        raise ValueError("gen_chunk_with_list must return a list")

    chunks: List[Dict[str, str]] = []
    for index, item in enumerate(raw_chunks):
        if isinstance(item, dict):
            content = str(item.get("content", "") or "")
            corpus = str(item.get("corpus", "") or "")
            content_no = str(item.get("content_no", "") or index)
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            content = str(item[0] or "")
            corpus = str(item[1] or "")
            content_no = str(item[2] if len(item) >= 3 else index)
        else:
            raise ValueError(f"unsupported chunk item at index {index}: {type(item).__name__}")
        chunks.append({"content": content, "corpus": corpus, "content_no": content_no})
    return chunks


def write_chunks_excel(
    path: Path,
    chunks: List[Dict[str, str]],
    content_limit: int,
    corpus_limit: int,
    content_warning_limit: int,
) -> None:
    """导出切片明细 Excel，并用颜色标记长度预警和超限切片。"""
    try:
        from openpyxl import Workbook  # type: ignore
        from openpyxl.styles import Font, PatternFill
    except ImportError:
        logger.warning("openpyxl is not installed, skip chunk Excel output: %s", path)
        return

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "chunks"
    headers = [
        "index",
        "content_no",
        "content_len",
        "corpus_len",
        "content_warning",
        "content_over_limit",
        "corpus_over_limit",
        "content",
        "corpus",
    ]
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="D9EAF7")

    hard_fill = PatternFill("solid", fgColor="FCE4D6")
    warning_fill = PatternFill("solid", fgColor="FFF2CC")
    sanitized_cell_count = 0
    for index, chunk in enumerate(chunks):
        content = chunk["content"]
        corpus = chunk["corpus"]
        content_no = chunk.get("content_no", "")
        excel_content = sanitize_excel_text(content)
        excel_corpus = sanitize_excel_text(corpus)
        excel_content_no = sanitize_excel_text(content_no)
        sanitized_cell_count += int(excel_content != content)
        sanitized_cell_count += int(excel_corpus != corpus)
        sanitized_cell_count += int(excel_content_no != str(content_no))
        content_len = len(content)
        corpus_len = len(corpus)
        content_warning = content_len >= content_warning_limit
        content_over_limit = content_len >= content_limit
        corpus_over_limit = corpus_len >= corpus_limit
        sheet.append(
            [
                index,
                excel_content_no,
                content_len,
                corpus_len,
                content_warning,
                content_over_limit,
                corpus_over_limit,
                excel_content,
                excel_corpus,
            ]
        )
        if content_over_limit or corpus_over_limit:
            fill = hard_fill
        elif content_warning:
            fill = warning_fill
        else:
            fill = None
        if fill:
            for cell in sheet[sheet.max_row]:
                cell.fill = fill

    sheet.freeze_panes = "A2"
    widths = {"A": 8, "B": 32, "C": 12, "D": 12, "E": 16, "F": 18, "G": 18, "H": 80, "I": 100}
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            alignment = copy.copy(cell.alignment)
            alignment.wrap_text = True
            alignment.vertical = "top"
            cell.alignment = alignment

    if sanitized_cell_count:
        logger.warning("sanitized %s Excel cells with illegal XML chars before writing %s", sanitized_cell_count, path)
    workbook.save(path)


def median_number(values: List[int]) -> float:
    """计算整数列表的中位数，空列表返回 0.0。"""
    if not values:
        return 0.0
    ordered = sorted(values)
    midpoint = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[midpoint])
    return (ordered[midpoint - 1] + ordered[midpoint]) / 2


def count_duplicates(values: List[str]) -> int:
    """按相似度归一化后的文本统计重复项数量。"""
    counts: Dict[str, int] = {}
    for value in values:
        normalized = normalize_for_similarity(value)
        if not normalized:
            continue
        counts[normalized] = counts.get(normalized, 0) + 1
    return sum(count - 1 for count in counts.values() if count > 1)


def unique_texts_in_order(values: List[str]) -> List[str]:
    """按原始顺序保留归一化后首次出现的非空文本。"""
    seen = set()
    unique_values = []
    for value in values:
        normalized = normalize_for_similarity(value)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        unique_values.append(value)
    return unique_values


def extract_corpus_body(corpus: str) -> str:
    """从 corpus 字段中取最后一段正文内容，去除前缀元信息影响。"""
    corpus = str(corpus or "")
    return corpus.split("|")[-1] if "|" in corpus else corpus


def build_raw_segments(normalized_text: str, segment_len: int = DEFAULT_COVERAGE_SEGMENT_LEN) -> List[str]:
    """将归一化后的原文切成固定长度片段，用于覆盖率和顺序检查。"""
    if not normalized_text:
        return []
    min_tail_len = max(1, min(20, segment_len // 4))
    segments = []
    for start in range(0, len(normalized_text), segment_len):
        segment = normalized_text[start:start + segment_len]
        if len(segment) >= min_tail_len or not segments:
            segments.append(segment)
    return segments


def calculate_coverage_and_order(normalized_raw_text: str, normalized_chunk_text: str) -> Dict[str, Any]:
    """计算原文片段在切片文本中的覆盖比例和相对顺序评分。"""
    segments = build_raw_segments(normalized_raw_text)
    positions: List[int] = []
    last_position = -1

    for segment in segments:
        position = normalized_chunk_text.find(segment, last_position + 1)
        if position < 0:
            position = normalized_chunk_text.find(segment)
        if position >= 0:
            positions.append(position)
            last_position = position

    inversion_count = sum(1 for index in range(1, len(positions)) if positions[index] < positions[index - 1])
    comparable_count = max(len(positions) - 1, 0)
    if comparable_count:
        order_score = max(0.0, 1.0 - inversion_count / comparable_count)
    elif segments and not positions:
        order_score = 0.0
    else:
        order_score = 1.0

    return {
        "raw_segment_count": len(segments),
        "covered_segment_count": len(positions),
        "coverage_ratio": round(len(positions) / len(segments), 6) if segments else 0.0,
        "order_score": round(order_score, 6),
        "order_inversion_count": inversion_count,
    }


def is_table_like_chunk(text: str) -> bool:
    """通过关键词、数字、百分号和分隔符粗略判断切片是否像表格内容。"""
    text = str(text or "")
    if not text.strip():
        return False

    table_keywords = (
        "项目", "内容", "金额", "比例", "风险等级", "期限", "费率", "收益",
        "净值", "资产", "投资", "产品", "单位", "日期", "代码", "名称",
    )
    keyword_hits = sum(1 for keyword in table_keywords if keyword in text)
    digit_count = len(re.findall(r"\d", text))
    percent_count = text.count("%") + text.count("％")
    delimiter_count = sum(text.count(char) for char in ("|", "\t", "：", ":", "，", ",", ";", "；"))
    has_table_separator = "|" in text or "\t" in text
    has_percent_value = bool(re.search(r"\d+(?:\.\d+)?\s*[%％]", text))

    return (
        has_table_separator
        or percent_count >= 2
        or delimiter_count >= 8
        or (keyword_hits >= 2 and digit_count >= 2)
        or (keyword_hits >= 1 and has_percent_value)
    )


def build_oversized_chunks(
    chunks: List[Dict[str, str]],
    content_limit: int,
    corpus_limit: int,
    extreme_content_limit: int,
    extreme_corpus_limit: int,
    annotate_contents: Optional[List[str]] = None,
    raw_text: str = "",
) -> List[Dict[str, Any]]:
    """收集 content 或 corpus 超过普通/极端长度阈值的切片信息。"""
    oversized: List[Dict[str, Any]] = []
    annotate_contents = annotate_contents or []
    for index, chunk in enumerate(chunks):
        content_len = len(chunk["content"])
        corpus_len = len(chunk["corpus"])
        if content_len >= content_limit or corpus_len >= corpus_limit:
            oversized.append(
                {
                    "index": index,
                    "content_no": chunk.get("content_no", ""),
                    "content_len": content_len,
                    "corpus_len": corpus_len,
                    "content_over_limit": content_len >= content_limit,
                    "corpus_over_limit": corpus_len >= corpus_limit,
                    "extreme_content_over_limit": content_len >= extreme_content_limit,
                    "extreme_corpus_over_limit": corpus_len >= extreme_corpus_limit,
                    "content_preview": preview_text(chunk.get("content", ""), 120),
                    "corpus_preview": preview_text(chunk.get("corpus", ""), 200),
                    "matched_annotate_index": find_annotate_index(chunk, annotate_contents),
                    "matched_raw_char_pos": find_raw_char_pos(chunk, raw_text),
                }
            )
    return oversized


def build_content_warning_chunks(
    chunks: List[Dict[str, str]],
    content_warning_limit: int,
    content_limit: int,
) -> List[Dict[str, Any]]:
    """收集达到 content 预警阈值但尚未超过硬限制的切片信息。"""
    warnings_: List[Dict[str, Any]] = []
    for index, chunk in enumerate(chunks):
        content_len = len(chunk["content"])
        if content_warning_limit <= content_len < content_limit:
            warnings_.append({"index": index, "content_no": chunk.get("content_no", ""), "content_len": content_len})
    return warnings_


def build_chunk_diagnostics(
    chunks: List[Dict[str, str]],
    content_warning_count: int,
    content_limit: int,
    corpus_limit: int,
    extreme_content_limit: int,
    extreme_corpus_limit: int,
) -> Dict[str, Any]:
    """汇总切片长度、重复、空 corpus、短文本和表格化内容等诊断指标。"""
    content_lengths = [len(chunk["content"]) for chunk in chunks]
    corpus_lengths = [len(chunk["corpus"]) for chunk in chunks]
    chunk_count = len(chunks)
    short_content_count = sum(1 for length in content_lengths if 0 < length < DEFAULT_SHORT_CONTENT_LIMIT)
    empty_corpus_count = sum(1 for chunk in chunks if not chunk["corpus"].strip())
    content_oversized_count = sum(1 for length in content_lengths if length >= content_limit)
    corpus_oversized_count = sum(1 for length in corpus_lengths if length >= corpus_limit)
    oversized_count = sum(
        1
        for content_len, corpus_len in zip(content_lengths, corpus_lengths)
        if content_len >= content_limit or corpus_len >= corpus_limit
    )
    extreme_content_oversized_count = sum(1 for length in content_lengths if length >= extreme_content_limit)
    extreme_corpus_oversized_count = sum(1 for length in corpus_lengths if length >= extreme_corpus_limit)
    duplicate_content_count = count_duplicates([chunk["content"] for chunk in chunks])
    duplicate_corpus_count = count_duplicates([chunk["corpus"] for chunk in chunks])
    table_like_count = sum(1 for chunk in chunks if is_table_like_chunk(chunk["content"]) or is_table_like_chunk(chunk["corpus"]))

    return {
        "avg_content_len": round(sum(content_lengths) / chunk_count, 6) if chunk_count else 0.0,
        "median_content_len": round(median_number(content_lengths), 6),
        "avg_corpus_len": round(sum(corpus_lengths) / chunk_count, 6) if chunk_count else 0.0,
        "median_corpus_len": round(median_number(corpus_lengths), 6),
        "short_content_count": short_content_count,
        "short_content_limit": DEFAULT_SHORT_CONTENT_LIMIT,
        "short_content_ratio": round(short_content_count / chunk_count, 6) if chunk_count else 0.0,
        "duplicate_content_count": duplicate_content_count,
        "duplicate_content_ratio": round(duplicate_content_count / chunk_count, 6) if chunk_count else 0.0,
        "duplicate_corpus_count": duplicate_corpus_count,
        "duplicate_corpus_ratio": round(duplicate_corpus_count / chunk_count, 6) if chunk_count else 0.0,
        "empty_corpus_count": empty_corpus_count,
        "empty_corpus_ratio": round(empty_corpus_count / chunk_count, 6) if chunk_count else 0.0,
        "content_oversized_count": content_oversized_count,
        "content_oversized_ratio": round(content_oversized_count / chunk_count, 6) if chunk_count else 0.0,
        "corpus_oversized_count": corpus_oversized_count,
        "corpus_oversized_ratio": round(corpus_oversized_count / chunk_count, 6) if chunk_count else 0.0,
        "oversized_ratio": round(oversized_count / chunk_count, 6) if chunk_count else 0.0,
        "extreme_content_oversized_count": extreme_content_oversized_count,
        "extreme_corpus_oversized_count": extreme_corpus_oversized_count,
        "content_warning_ratio": round(content_warning_count / chunk_count, 6) if chunk_count else 0.0,
        "table_like_chunk_count": table_like_count,
        "table_like_chunk_ratio": round(table_like_count / chunk_count, 6) if chunk_count else 0.0,
    }


def grade_report(structural_hard_fail: bool, chunk_content_similarity: float) -> str:
    """根据结构性硬失败和切片内容相似度生成 A-F 质量等级。"""
    if structural_hard_fail:
        return "F"
    if chunk_content_similarity >= 0.90:
        return "A"
    if chunk_content_similarity >= 0.80:
        return "B"
    if chunk_content_similarity >= 0.70:
        return "C"
    return "D"


def build_decision(
    chunks: List[Dict[str, str]],
    chunk_content_similarity: float,
    coverage_ratio: float,
    order_score: float,
    diagnostics: Dict[str, Any],
    config: Dict[str, Any],
) -> Dict[str, Any]:
    """综合长度、结构、相似度、覆盖率和顺序评分生成通过/失败/人工复核决策。"""
    length_hard_fail_reasons = []
    structural_hard_fail_reasons = []
    similarity_hard_fail_reasons = []
    manual_check_reasons = []

    if not chunks:
        structural_hard_fail_reasons.append("未生成任何切片")

    if diagnostics["content_oversized_ratio"] > config["content_oversized_ratio_threshold"]:
        length_hard_fail_reasons.append(
            f"content 普通超限占比 {diagnostics['content_oversized_ratio']:.6f} "
            f"超过阈值 {config['content_oversized_ratio_threshold']:.2f}"
        )
    if diagnostics["extreme_content_oversized_count"] > 0:
        length_hard_fail_reasons.append(f"存在 {diagnostics['extreme_content_oversized_count']} 个 content 极端超限切片")
    if diagnostics["corpus_oversized_count"] > 0:
        length_hard_fail_reasons.append(f"存在 {diagnostics['corpus_oversized_count']} 个 corpus 超限切片")

    if diagnostics["duplicate_content_ratio"] > config["duplicate_content_ratio_threshold"]:
        structural_hard_fail_reasons.append(
            f"重复 content 占比 {diagnostics['duplicate_content_ratio']:.6f} "
            f"超过阈值 {config['duplicate_content_ratio_threshold']:.2f}"
        )
    if diagnostics["short_content_ratio"] > config["short_content_ratio_threshold"]:
        structural_hard_fail_reasons.append(
            f"过短 content 占比 {diagnostics['short_content_ratio']:.6f} "
            f"超过阈值 {config['short_content_ratio_threshold']:.2f}"
        )
    if chunk_content_similarity < config["manual_check_similarity_threshold"]:
        similarity_hard_fail_reasons.append(
            f"切片内容相似度 {chunk_content_similarity:.6f} "
            f"低于复核底线 {config['manual_check_similarity_threshold']:.2f}"
        )

    hard_fail_reasons = length_hard_fail_reasons + structural_hard_fail_reasons + similarity_hard_fail_reasons
    if hard_fail_reasons:
        return {
            "pass": False,
            "manual_check": False,
            "decision_level": "fail",
            "length_pass": not length_hard_fail_reasons,
            "structural_hard_fail": bool(length_hard_fail_reasons or structural_hard_fail_reasons),
            "hard_fail_reasons": hard_fail_reasons,
            "manual_check_reasons": [],
            "decision_reason": "不通过：" + "；".join(hard_fail_reasons) + "。",
        }

    if chunk_content_similarity >= config["conditional_pass_similarity_threshold"] and coverage_ratio == 0:
        manual_check_reasons.append("切片内容相似度达到可用区间，但原文片段覆盖率为 0")
    if chunk_content_similarity >= config["conditional_pass_similarity_threshold"] and order_score < config["order_score_warning_threshold"]:
        manual_check_reasons.append(
            f"切片内容相似度达到可用区间，但顺序评分 {order_score:.6f} "
            f"低于预警阈值 {config['order_score_warning_threshold']:.2f}"
        )

    if not manual_check_reasons and chunk_content_similarity >= config["direct_pass_similarity_threshold"]:
        return {
            "pass": True,
            "manual_check": False,
            "decision_level": "direct_pass",
            "length_pass": True,
            "structural_hard_fail": False,
            "hard_fail_reasons": [],
            "manual_check_reasons": [],
            "decision_reason": (
                f"通过：无硬失败项，切片内容相似度 {chunk_content_similarity:.6f} "
                f"达到直接通过阈值 {config['direct_pass_similarity_threshold']:.2f}。"
            ),
        }

    if (
        not manual_check_reasons
        and chunk_content_similarity >= config["conditional_pass_similarity_threshold"]
        and order_score >= config["order_score_pass_threshold"]
    ):
        return {
            "pass": True,
            "manual_check": False,
            "decision_level": "direct_pass",
            "length_pass": True,
            "structural_hard_fail": False,
            "hard_fail_reasons": [],
            "manual_check_reasons": [],
            "decision_reason": (
                f"通过：无硬失败项，切片内容相似度 {chunk_content_similarity:.6f} "
                f"达到条件通过阈值 {config['conditional_pass_similarity_threshold']:.2f}，"
                f"顺序评分 {order_score:.6f} 达到阈值 {config['order_score_pass_threshold']:.2f}。"
            ),
        }

    if chunk_content_similarity >= config["manual_check_similarity_threshold"]:
        if not manual_check_reasons:
            if chunk_content_similarity < config["conditional_pass_similarity_threshold"]:
                manual_check_reasons.append(f"切片内容相似度 {chunk_content_similarity:.6f} 处于人工复核区间")
            else:
                manual_check_reasons.append(
                    f"切片内容相似度 {chunk_content_similarity:.6f} 达到可用区间，但顺序评分未达到直接通过阈值"
                )
        return {
            "pass": False,
            "manual_check": True,
            "decision_level": "manual_check",
            "length_pass": True,
            "structural_hard_fail": False,
            "hard_fail_reasons": [],
            "manual_check_reasons": manual_check_reasons,
            "decision_reason": "人工复核：" + "；".join(manual_check_reasons) + "。",
        }

    fallback_reason = "未命中直接通过或人工复核规则"
    return {
        "pass": False,
        "manual_check": False,
        "decision_level": "fail",
        "length_pass": True,
        "structural_hard_fail": False,
        "hard_fail_reasons": [fallback_reason],
        "manual_check_reasons": [],
        "decision_reason": "不通过：" + fallback_reason + "。",
    }


def evaluate_reconstruct_quality(
    annotate_result_path: Path,
    raw_file_path: Path,
    output_dir: Path,
    config: Dict[str, Any],
    fallback_reference_text: str = "",
    preferred_reference_source: str = "raw_file",
) -> Dict[str, Any]:
    """执行完整质量评估，生成切片、相似度指标、诊断结果和评估报告。"""
    reconstructed_text = annotate_result_to_text(annotate_result_path)
    annotate_contents = load_annotate_contents(annotate_result_path)
    raw_file_text = extract_raw_text(raw_file_path).strip()
    parsed_reference_text = str(fallback_reference_text or "").strip()
    preferred_reference_source = (
        preferred_reference_source
        if preferred_reference_source in {"raw_file", "parsed_text"}
        else "raw_file"
    )
    if preferred_reference_source == "parsed_text" and parsed_reference_text:
        reference_source = "parsed_text"
        reference_text = parsed_reference_text
    elif raw_file_text:
        reference_source = "raw_file"
        reference_text = raw_file_text
    elif parsed_reference_text:
        reference_source = "parsed_text"
        reference_text = parsed_reference_text
    else:
        raise ValueError(
            f"raw file and parsed reference text are both empty: {raw_file_path}"
        )
    logger.info(
        "quality evaluation reference selected: source=%s preferred=%s text_len=%s raw_file=%s",
        reference_source,
        preferred_reference_source,
        len(reference_text),
        raw_file_path,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    stem = annotate_result_path.stem
    report_path = output_dir / f"{stem}_chunk_eval.json"

    gen_chunk_with_list = import_chunker()
    raw_chunks = gen_chunk_with_list(reconstructed_text.splitlines(), raw_file_path.name)
    chunks = normalize_chunks(raw_chunks)

    chunk_content_text = "\n".join(chunk["content"] for chunk in chunks if chunk["content"])
    normalized_chunk_text = normalize_for_similarity(chunk_content_text)
    normalized_reconstructed_text = normalize_for_similarity(reconstructed_text)
    unique_corpus_text = "\n".join(
        extract_corpus_body(corpus)
        for corpus in unique_texts_in_order([chunk["corpus"] for chunk in chunks])
    )
    normalized_unique_corpus_text = normalize_for_similarity(unique_corpus_text)

    def build_reference_metrics(text: str) -> Optional[Dict[str, float]]:
        normalized_reference_text = normalize_for_similarity(text)
        if not normalized_reference_text:
            return None
        return {
            "chunk_content_similarity": difflib.SequenceMatcher(
                None,
                normalized_chunk_text,
                normalized_reference_text,
            ).ratio(),
            "reconstructed_similarity": difflib.SequenceMatcher(
                None,
                normalized_reconstructed_text,
                normalized_reference_text,
            ).ratio(),
            "unique_corpus_similarity": difflib.SequenceMatcher(
                None,
                normalized_unique_corpus_text,
                normalized_reference_text,
            ).ratio(),
            **calculate_coverage_and_order(normalized_reference_text, normalized_chunk_text),
        }

    active_metrics = build_reference_metrics(reference_text) or {
        "chunk_content_similarity": 0.0,
        "reconstructed_similarity": 0.0,
        "unique_corpus_similarity": 0.0,
        "coverage_ratio": 0.0,
        "order_score": 0.0,
        "raw_segment_count": 0.0,
        "covered_segment_count": 0.0,
        "order_inversion_count": 0.0,
    }
    raw_file_metrics = build_reference_metrics(raw_file_text)
    parsed_reference_metrics = build_reference_metrics(parsed_reference_text)
    chunk_content_similarity = active_metrics["chunk_content_similarity"]
    reconstructed_similarity = active_metrics["reconstructed_similarity"]
    unique_corpus_similarity = active_metrics["unique_corpus_similarity"]
    coverage_and_order = {
        key: active_metrics[key]
        for key in (
            "raw_segment_count",
            "covered_segment_count",
            "coverage_ratio",
            "order_score",
            "order_inversion_count",
        )
    }

    content_warning_chunks = build_content_warning_chunks(
        chunks,
        int(config["content_warning_limit"]),
        int(config["content_limit"]),
    )
    oversized_chunks = build_oversized_chunks(
        chunks,
        int(config["content_limit"]),
        int(config["corpus_limit"]),
        int(config["extreme_content_limit"]),
        int(config["extreme_corpus_limit"]),
        annotate_contents=annotate_contents,
        raw_text=reference_text,
    )
    diagnostics = build_chunk_diagnostics(
        chunks,
        content_warning_count=len(content_warning_chunks),
        content_limit=int(config["content_limit"]),
        corpus_limit=int(config["corpus_limit"]),
        extreme_content_limit=int(config["extreme_content_limit"]),
        extreme_corpus_limit=int(config["extreme_corpus_limit"]),
    )
    decision = build_decision(
        chunks=chunks,
        chunk_content_similarity=chunk_content_similarity,
        coverage_ratio=coverage_and_order["coverage_ratio"],
        order_score=coverage_and_order["order_score"],
        diagnostics=diagnostics,
        config=config,
    )

    report: Dict[str, Any] = {
        "pass": decision["pass"],
        "manual_check": decision["manual_check"],
        "decision_level": decision["decision_level"],
        "grade": grade_report(decision["structural_hard_fail"], chunk_content_similarity),
        "length_pass": decision["length_pass"],
        "reference_source": reference_source,
        "preferred_reference_source": preferred_reference_source,
        "reference_text_length": len(reference_text),
        "chunk_count": len(chunks),
        "max_content_len": max((len(chunk["content"]) for chunk in chunks), default=0),
        "max_corpus_len": max((len(chunk["corpus"]) for chunk in chunks), default=0),
        "oversized_chunks": oversized_chunks,
        "content_warning_count": len(content_warning_chunks),
        "content_warning_chunks": content_warning_chunks,
        "similarity": round(chunk_content_similarity, 6),
        "chunk_content_similarity": round(chunk_content_similarity, 6),
        "reconstructed_similarity": round(reconstructed_similarity, 6),
        "unique_corpus_similarity": round(unique_corpus_similarity, 6),
        "raw_file_similarity": (
            round(raw_file_metrics["chunk_content_similarity"], 6)
            if raw_file_metrics else None
        ),
        "parsed_reference_similarity": (
            round(parsed_reference_metrics["chunk_content_similarity"], 6)
            if parsed_reference_metrics else None
        ),
        **coverage_and_order,
        **diagnostics,
        "hard_fail_reasons": decision["hard_fail_reasons"],
        "manual_check_reasons": decision["manual_check_reasons"],
        "decision_reason": decision["decision_reason"],
        "thresholds": dict(config),
        "paths": {
            "annotate_result": str(annotate_result_path),
            "raw_file": str(raw_file_path),
            "reconstructed_text": "",
            "chunks": "",
            "chunks_excel": "",
            "report": str(report_path),
        },
    }
    write_json(report_path, report)
    return report


def summarize_quality_report(report: Dict[str, Any]) -> Dict[str, Any]:
    """从完整评估报告中提取运行方关心的摘要字段。"""
    summary: Dict[str, Any] = {"enabled": True, "success": True, "error": ""}
    for field in QUALITY_SUMMARY_FIELDS:
        summary[field] = report.get(field)
    paths = report.get("paths") if isinstance(report.get("paths"), dict) else {}
    summary["report_path"] = str(paths.get("report") or "")
    return summary


def build_failure_summary(error: Exception) -> Dict[str, Any]:
    """在质量评估异常时构造统一的失败摘要，供重构流程返回。"""
    return {
        "enabled": True,
        "success": False,
        "pass": False,
        "manual_check": False,
        "decision_level": "eval_failed",
        "grade": "F",
        "decision_reason": f"质量评估执行失败：{error}",
        "chunk_count": 0,
        "similarity": 0.0,
        "coverage_ratio": 0.0,
        "order_score": 0.0,
        "length_pass": False,
        "report_path": "",
        "error": str(error),
    }


def run_quality_eval_for_reconstruct(
    annotate_result_path: Union[str, Path],
    raw_file_path: Union[str, Path],
    output_dir: Union[str, Path],
    overrides: Optional[Dict[str, Any]] = None,
    fallback_reference_text: str = "",
    preferred_reference_source: str = "raw_file",
    manual_check_reason: str = "",
) -> Dict[str, Any]:
    """质量评估对外入口，合并默认配置并返回摘要或异常失败信息。"""
    try:
        config = dict(RECONSTRUCT_QUALITY_EVAL_DEFAULTS)
        if overrides:
            config.update({key: value for key, value in overrides.items() if value is not None})
        report = evaluate_reconstruct_quality(
            annotate_result_path=Path(annotate_result_path),
            raw_file_path=Path(raw_file_path),
            output_dir=Path(output_dir),
            config=config,
            fallback_reference_text=fallback_reference_text,
            preferred_reference_source=preferred_reference_source,
        )
        reason = str(manual_check_reason or "").strip()
        if reason and report.get("decision_level") != "fail" and not report.get("hard_fail_reasons"):
            reasons = list(report.get("manual_check_reasons") or [])
            if reason not in reasons:
                reasons.append(reason)
            report["pass"] = False
            report["manual_check"] = True
            report["decision_level"] = "manual_check"
            report["manual_check_reasons"] = reasons
            report["decision_reason"] = "人工复核：" + "；".join(reasons) + "。"
            paths = report.get("paths") if isinstance(report.get("paths"), dict) else {}
            report_path = str(paths.get("report") or "")
            if report_path:
                write_json(Path(report_path), report)
        return summarize_quality_report(report)
    except Exception as exc:
        logger.exception("reconstruct quality evaluation failed")
        return build_failure_summary(exc)
