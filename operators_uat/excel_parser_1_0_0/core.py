# -*- coding: utf-8 -*-
"""Excel(.xlsx) 解析：使用 openpyxl 读取 Sheet 和单元格内容，输出统一内容块结构。"""

from __future__ import annotations

import uuid
from io import BytesIO
from typing import Any, Dict, List, Sequence

from openpyxl import load_workbook

from log import logger


def _validate_xlsx(content: bytes, file_name: str) -> None:
    """校验文件是否为有效 .xlsx 格式。"""
    if len(content) < 2:
        raise ValueError("文件过短，无法识别为 .xlsx")
    if content[:2] != b"PK":
        raise ValueError("不是有效的 .xlsx 文件，应以 ZIP PK 头开头")


def _parse_sheet_selection(sheet_selection: str, available_names: List[str]) -> List[str]:
    """解析 sheet_selection 参数，返回需要处理的 Sheet 名称列表。"""
    selection = sheet_selection.strip()
    if not selection or selection.lower() == "all":
        return available_names

    selected = []
    missing = []
    for name in selection.split(","):
        name = name.strip()
        if not name:
            continue
        if name not in available_names:
            missing.append(name)
            continue
        selected.append(name)

    if missing:
        raise ValueError(f"指定的 Sheet 不存在: {missing}，可用: {available_names}")

    if not selected:
        raise ValueError(f"指定的 Sheet 名称均不存在: {sheet_selection}，可用: {available_names}")

    return selected


def _cell_value_to_str(value: Any) -> str:
    """将单元格值转为字符串，保持可读性。"""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        if value == int(value):
            return str(int(value))
        return str(value)
    return str(value)


def _is_empty_row(row_values: Sequence[Any]) -> bool:
    """判断一行是否为全空行。"""
    return all(v is None or (isinstance(v, str) and not v.strip()) for v in row_values)


def _rows_to_markdown(rows: List[List[str]]) -> str:
    """将二维字符串数组转换为 Markdown 表格。"""
    if not rows:
        return ""

    lines: List[str] = []
    for i, row in enumerate(rows):
        escaped = [cell.replace("|", "\\|").replace("\n", " ") for cell in row]
        lines.append("| " + " | ".join(escaped) + " |")
        if i == 0:
            lines.append("|" + "|".join([" --- "] * len(row)) + "|")

    return "\n".join(lines)


def _rows_to_plain_text(rows: List[List[str]]) -> str:
    """将二维字符串数组转换为纯文本（Tab 分隔）。"""
    lines: List[str] = []
    for row in rows:
        lines.append("\t".join(row))
    return "\n".join(lines)


def _read_sheet_data(
    worksheet: Any,
    has_header: bool,
    max_rows: int,
) -> List[List[str]]:
    """从 worksheet 读取数据，返回二维字符串数组。"""
    rows_iter = worksheet.iter_rows(values_only=True)

    all_rows: List[List[str]] = []
    for row in rows_iter:
        if _is_empty_row(row):
            continue
        str_row = [_cell_value_to_str(v) for v in row]
        # 裁剪尾部空列
        while str_row and not str_row[-1].strip():
            str_row.pop()
        if not str_row:
            continue
        all_rows.append(str_row)

    if not all_rows:
        return []

    # 统一列数
    max_cols = max(len(r) for r in all_rows)
    for row in all_rows:
        while len(row) < max_cols:
            row.append("")

    # 应用 has_header 和 max_rows
    if has_header and len(all_rows) > 1:
        header = all_rows[0]
        data_rows = all_rows[1:]
    elif has_header and len(all_rows) == 1:
        return all_rows
    else:
        # 无表头，自动生成列名
        max_cols = max(len(r) for r in all_rows)
        header = [f"col_{i + 1}" for i in range(max_cols)]
        for row in all_rows:
            while len(row) < max_cols:
                row.append("")
        data_rows = all_rows

    # max_rows 限制
    if max_rows > 0:
        data_rows = data_rows[:max_rows]

    return [header] + data_rows


def parse_excel_document(
    xlsx_bytes: bytes,
    file_name: str,
    sheet_selection: str = "all",
    has_header: bool = True,
    max_rows_per_sheet: int = 10000,
) -> Dict[str, Any]:
    """解析 .xlsx 文件，返回统一内容块结构。"""
    _validate_xlsx(xlsx_bytes, file_name)

    wb = load_workbook(BytesIO(xlsx_bytes), read_only=True, data_only=True)
    try:
        available_names = wb.sheetnames
        if not available_names:
            raise ValueError("工作簿中没有 Sheet")

        selected_names = _parse_sheet_selection(sheet_selection, available_names)

        blocks: List[Dict[str, Any]] = []
        plain_parts: List[str] = []
        md_parts: List[str] = []
        order_no = 0

        for sheet_name in selected_names:
            worksheet = wb[sheet_name]
            rows = _read_sheet_data(worksheet, has_header, max_rows_per_sheet)

            if not rows:
                logger.info("Sheet '%s' 为空，已跳过", sheet_name)
                continue

            md_text = _rows_to_markdown(rows)
            plain_text = _rows_to_plain_text(rows)

            order_no += 1
            blocks.append({
                "block_id": str(uuid.uuid4()),
                "block_type": "sheet_table",
                "text": md_text,
                "order_no": order_no,
                "path_text": sheet_name,
                "page_no": 0,
                "sheet_name": sheet_name,
            })
            plain_parts.append(plain_text)
            md_parts.append(f"## {sheet_name}\n\n{md_text}\n")

            logger.info(
                "Sheet '%s' 解析完成: %d 行数据",
                sheet_name,
                len(rows) - 1 if has_header else len(rows),
            )
    finally:
        wb.close()
    
    parsed_content = [{
        "content": "\n\n".join(plain_parts),
        "doc_name": file_name
    }]

    return {
        "parse_info": {
            "file_type": "excel",
            "parser_name": "openpyxl",
            "has_ocr": False,
            "page_count": 0,
        },
        "blocks": blocks,
        "views": {
            "plain_text": "\n\n".join(plain_parts),
            "reading_markdown": "\n".join(md_parts),
        },
        "ocr_pages": [],
        "parsed_content": parsed_content
    }
