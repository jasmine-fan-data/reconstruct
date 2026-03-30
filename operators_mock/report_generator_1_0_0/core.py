# -*- coding: utf-8 -*-

import json
import re
from typing import Any, Dict, List


def clean_raw_text(raw_text: str) -> str:
    """清洗原始文本，移除 thinking 标签及多余空行。

    Args:
        raw_text: 上游传入的原始富文本。

    Returns:
        清洗后的纯文本。
    """
    if not raw_text:
        return ""

    # 移除 <thinking>...</thinking> 标签及其内容（支持多行）
    text = re.sub(r"<thinking>.*?</thinking>", "", raw_text, flags=re.DOTALL | re.IGNORECASE)

    # 移除其他常见标签（如 <think />）
    text = re.sub(r"<think\s*/?>", "", text, flags=re.IGNORECASE)

    # 合并连续多个空行为最多两个换行
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def build_image_markdown(image: Dict[str, Any]) -> str:
    """将图片元信息转为 Markdown 图片语法。

    Args:
        image: 包含 url、alt、action 的图片元信息。

    Returns:
        Markdown 图片块。
    """
    if not image or not isinstance(image, dict):
        return ""

    url = image.get("url", "")
    alt = image.get("alt", "")

    if not url:
        return ""

    return f"![{alt}]({url})"


def build_card_markdown(card: Dict[str, Any]) -> str:
    """将卡片数据转为 Markdown 格式。

    Args:
        card: 包含 title、desc、action_payload 的卡片元信息。

    Returns:
        Markdown 卡片块。
    """
    if not card or not isinstance(card, dict):
        return ""

    title = card.get("title", "")
    desc = card.get("desc", "")
    action_payload = card.get("action_payload")

    parts = []
    if title:
        parts.append(f"**{title}**")
    if desc:
        parts.append(desc)
    if action_payload and isinstance(action_payload, dict):
        action_json = json.dumps(action_payload, ensure_ascii=False, indent=2)
        parts.append(f"<details>\n<summary>操作详情</summary>\n\n```json\n{action_json}\n```\n\n</details>")

    return "\n\n".join(parts)


def build_table_markdown(table: Dict[str, Any]) -> str:
    """将结构化表格数据转为 Markdown 表格。

    Args:
        table: 包含 headers 和 rows 的表格数据。

    Returns:
        Markdown 表格字符串。
    """
    if not table or not isinstance(table, dict):
        return ""

    headers = table.get("headers", [])
    rows = table.get("rows", [])

    if not headers or not rows:
        return ""

    # 提取表头
    header_names = [h.get("column", "") for h in headers]
    header_line = "| " + " | ".join(header_names) + " |"
    separator = "| " + " | ".join("---" for _ in header_names) + " |"

    # 提取数据行
    data_lines: List[str] = []
    for row_item in rows:
        cells = row_item.get("row", [])
        cell_values = [cell.get("data", "") for cell in cells]
        data_lines.append("| " + " | ".join(str(v) for v in cell_values) + " |")

    return "\n".join([header_line, separator] + data_lines)


def build_code_markdown(code: Dict[str, Any]) -> str:
    """将代码数据转为 Markdown 代码块。

    Args:
        code: 包含 language 和 content 的代码数据。

    Returns:
        Markdown 代码块。
    """
    if not code or not isinstance(code, dict):
        return ""

    language = code.get("language", "")
    content = code.get("content", "")

    if not content:
        return ""

    return f"```{language}\n{content}\n```"


def generate_report(raw_text: str, metadata: Dict[str, Any]) -> str:
    """将原始文本与各节点元信息聚合为 Markdown 富文本。

    Args:
        raw_text: 上游大模型的富文本输出。
        metadata: 富文本元信息，可能包含 image、card、table、code 字段。

    Returns:
        生成的 Markdown 富文本字符串。
    """
    parts: List[str] = []

    # 1. 清洗后的原始文本
    cleaned_text = clean_raw_text(raw_text)
    if cleaned_text:
        parts.append(cleaned_text)

    if not metadata or not isinstance(metadata, dict):
        # 无 metadata 时直接返回清洗后的文本
        return cleaned_text

    # 2. 图片
    image = metadata.get("image")
    image_md = build_image_markdown(image)
    if image_md:
        parts.append(image_md)

    # 3. 表格
    table = metadata.get("table")
    table_md = build_table_markdown(table)
    if table_md:
        parts.append(table_md)

    # 4. 代码块
    code = metadata.get("code")
    code_md = build_code_markdown(code)
    if code_md:
        parts.append(code_md)

    # 5. 卡片
    card = metadata.get("card")
    card_md = build_card_markdown(card)
    if card_md:
        parts.append(card_md)

    return "\n\n".join(parts)
