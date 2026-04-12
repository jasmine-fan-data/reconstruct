# -*- coding: utf-8 -*-
"""excel_parser_1_0_0 单元测试

Run:
    .venv\\Scripts\\python -m pytest operators_test/excel_parser_1_0_0 -v
"""

from __future__ import annotations

import base64
import importlib.util
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook

from operators_test.utils import (
    assert_response_shape,
    load_operator_main,
    operator_dir,
    output_param_ids,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("excel_parser_1_0_0", ROOT_DIR)

EXPECTED_BLOCK_KEYS = {
    "block_id",
    "block_type",
    "text",
    "order_no",
    "path_text",
    "page_no",
    "sheet_name",
}


# ---------------------------------------------------------------------------
# 测试用 .xlsx 构造工具
# ---------------------------------------------------------------------------


def _save_xlsx(wb: Workbook) -> bytes:
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _minimal_xlsx() -> bytes:
    """最小有效 .xlsx：一个 Sheet，一行数据。"""
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.append(["Name", "Value"])
    ws.append(["Alpha", 1])
    return _save_xlsx(wb)


def _multi_sheet_xlsx() -> bytes:
    """多 Sheet .xlsx。"""
    wb = Workbook()
    ws1 = wb.active
    ws1.title = "Sheet1"
    ws1.append(["A", "B"])
    ws1.append(["1", "2"])

    ws2 = wb.create_sheet("SalesData")
    ws2.append(["Region", "Revenue"])
    ws2.append(["East", 100.5])
    ws2.append(["West", 200.3])
    return _save_xlsx(wb)


def _header_and_data_xlsx() -> bytes:
    """包含表头和多行数据的 .xlsx。"""
    wb = Workbook()
    ws = wb.active
    ws.title = "Report"
    ws.append(["序号", "指标名称", "2024Q1", "2024Q2"])
    ws.append([1, "营业收入(亿元)", 120.5, 135.2])
    ws.append([2, "净利润(亿元)", 25.3, 28.7])
    return _save_xlsx(wb)


def _no_header_data_xlsx() -> bytes:
    """纯数据无表头场景的数据。"""
    wb = Workbook()
    ws = wb.active
    ws.title = "Data"
    ws.append([10, 20])
    ws.append([30, 40])
    return _save_xlsx(wb)


def _empty_sheet_xlsx() -> bytes:
    """包含空 Sheet 的 .xlsx。"""
    wb = Workbook()
    ws = wb.active
    ws.title = "EmptySheet"
    # 不写入任何数据
    return _save_xlsx(wb)


def _mixed_empty_rows_xlsx() -> bytes:
    """包含空行的 .xlsx。"""
    wb = Workbook()
    ws = wb.active
    ws.title = "Mixed"
    ws.append(["Name", "Age"])
    ws.append(["Alice", 25])
    ws.append([])  # 空行
    ws.append(["Bob", 30])
    return _save_xlsx(wb)


def _float_values_xlsx() -> bytes:
    """包含浮点数值的 .xlsx。"""
    wb = Workbook()
    ws = wb.active
    ws.title = "Floats"
    ws.append(["Metric", "Value"])
    ws.append(["Rate", 0.95])
    ws.append(["Score", 88.5])
    return _save_xlsx(wb)


def _b64(xlsx_bytes: bytes) -> str:
    return base64.b64encode(xlsx_bytes).decode("ascii")


def _invalid_xlsx() -> bytes:
    """不是有效 .xlsx 的二进制数据。"""
    return b"this is not an xlsx file"


# ---------------------------------------------------------------------------
# 参数校验测试（400）
# ---------------------------------------------------------------------------


def test_missing_file_data_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({})
    assert result["code"] == 400
    assert "file_data" in result["msg"]


def test_missing_input_format_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"file_data": "x"})
    assert result["code"] == 400
    assert "input_format" in result["msg"]


def test_invalid_input_format_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"file_data": "x", "input_format": "ftp"})
    assert result["code"] == 400
    assert "input_format" in result["msg"]


def test_storage_missing_service_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"file_data": "obj.xlsx", "input_format": "storage"})
    assert result["code"] == 400
    assert "storage_service" in result["msg"]


def test_storage_missing_fields_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": "obj.xlsx",
            "input_format": "storage",
            "storage_service": {"endpoint": "http://minio:9000"},
        }
    )
    assert result["code"] == 400
    assert "storage_service" in result["msg"]


def test_has_header_non_bool_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
            "has_header": "yes",
        }
    )
    assert result["code"] == 400
    assert "has_header" in result["msg"]


def test_max_rows_non_integer_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
            "max_rows_per_sheet": "abc",
        }
    )
    assert result["code"] == 400
    assert "max_rows_per_sheet" in result["msg"]


def test_max_rows_negative_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
            "max_rows_per_sheet": -1,
        }
    )
    assert result["code"] == 400
    assert "max_rows_per_sheet" in result["msg"]


# ---------------------------------------------------------------------------
# 成功解析测试（200）
# ---------------------------------------------------------------------------


def test_minimal_xlsx_returns_200():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
            "file_name": "minimal.xlsx",
        }
    )
    assert_response_shape(result)
    assert result["code"] == 200, result["msg"]


def test_output_keys_match_operator_yml():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))


def test_parse_info_shape_and_fixed_values():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
            "file_name": "test.xlsx",
        }
    )
    assert result["code"] == 200
    parse_info = result["data"]["parse_info"]
    assert parse_info == {
        "file_type": "excel",
        "parser_name": "openpyxl",
        "has_ocr": False,
        "page_count": 0,
    }


def test_ocr_pages_always_empty():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    assert result["data"]["ocr_pages"] == []


def test_blocks_have_correct_keys():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    blocks = result["data"]["blocks"]
    assert isinstance(blocks, list)
    assert len(blocks) > 0
    for block in blocks:
        assert set(block.keys()) == EXPECTED_BLOCK_KEYS


def test_blocks_page_no_zero():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    for block in result["data"]["blocks"]:
        assert block["page_no"] == 0


def test_block_type_is_sheet_table():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    for block in result["data"]["blocks"]:
        assert block["block_type"] == "sheet_table"


def test_block_text_is_markdown_table():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    text = result["data"]["blocks"][0]["text"]
    assert "|" in text
    assert "---" in text


def test_block_sheet_name_and_path_text():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    block = result["data"]["blocks"][0]
    assert block["sheet_name"] == "Sheet1"
    assert block["path_text"] == "Sheet1"


def test_multi_sheet_creates_multiple_blocks():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_multi_sheet_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    blocks = result["data"]["blocks"]
    assert len(blocks) == 2
    sheet_names = [b["sheet_name"] for b in blocks]
    assert "Sheet1" in sheet_names
    assert "SalesData" in sheet_names


def test_sheet_selection_filters_sheets():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_multi_sheet_xlsx()),
            "input_format": "base64",
            "sheet_selection": "SalesData",
        }
    )
    assert result["code"] == 200
    blocks = result["data"]["blocks"]
    assert len(blocks) == 1
    assert blocks[0]["sheet_name"] == "SalesData"


def test_sheet_selection_nonexistent_returns_502():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
            "sheet_selection": "NonExistent",
        }
    )
    assert result["code"] == 502
    assert "Excel 解析失败" in result["msg"]


def test_sheet_selection_partial_missing_returns_502():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_multi_sheet_xlsx()),
            "input_format": "base64",
            "sheet_selection": "Sheet1,Missing",
        }
    )
    assert result["code"] == 502
    assert "Missing" in result["msg"]


def test_has_header_true():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_header_and_data_xlsx()),
            "input_format": "base64",
            "has_header": True,
        }
    )
    assert result["code"] == 200
    text = result["data"]["blocks"][0]["text"]
    assert "序号" in text
    assert "营业收入" in text


def test_has_header_false():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_no_header_data_xlsx()),
            "input_format": "base64",
            "has_header": False,
        }
    )
    assert result["code"] == 200
    text = result["data"]["blocks"][0]["text"]
    assert "col_1" in text
    assert "col_2" in text


def test_max_rows_per_sheet_limits_data():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_header_and_data_xlsx()),
            "input_format": "base64",
            "max_rows_per_sheet": 1,
        }
    )
    assert result["code"] == 200
    text = result["data"]["blocks"][0]["text"]
    lines = [line for line in text.split("\n") if line.strip() and "---" not in line]
    # 1 header + 1 data row
    assert len(lines) == 2


def test_empty_sheet_produces_no_block():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_empty_sheet_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    assert result["data"]["blocks"] == []


def test_empty_rows_are_skipped():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_mixed_empty_rows_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    text = result["data"]["blocks"][0]["text"]
    data_lines = [line for line in text.split("\n") if line.strip() and "---" not in line]
    # header + 2 data rows (empty row skipped)
    assert len(data_lines) == 3


def test_float_values_display():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_float_values_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    text = result["data"]["blocks"][0]["text"]
    assert "0.95" in text
    assert "88.5" in text


def test_integer_values_no_decimal():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_header_and_data_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    text = result["data"]["blocks"][0]["text"]
    # Integer value 1 should not be displayed as 1.0
    assert "120.5" in text
    # 序号 is integer 1 and 2
    assert "| 1 |" in text or "| 2 |" in text


def test_views_contain_plain_text_and_markdown():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    views = result["data"]["views"]
    assert "plain_text" in views
    assert "reading_markdown" in views
    assert "Name" in views["plain_text"]
    assert "## Sheet1" in views["reading_markdown"]


def test_plain_text_is_tabular_text_not_markdown():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    plain_text = result["data"]["views"]["plain_text"]
    assert "Name\tValue" in plain_text
    assert "| --- |" not in plain_text


def test_order_no_is_sequential():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_multi_sheet_xlsx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    order_nos = [b["order_no"] for b in result["data"]["blocks"]]
    assert order_nos == list(range(1, len(order_nos) + 1))


def test_local_path_input_format():
    main = load_operator_main(OPERATOR_DIR)
    tmp_path = OPERATOR_DIR / ".tmp-local-test.xlsx"
    tmp_path.write_bytes(_minimal_xlsx())
    try:
        result = main.run(
            {
                "file_data": str(tmp_path),
                "input_format": "local_path",
                "file_name": "local.xlsx",
            }
        )
        assert result["code"] == 200
        assert result["data"]["parse_info"]["file_type"] == "excel"
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


def test_local_path_not_exist_returns_error():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": "/nonexistent/path/file.xlsx",
            "input_format": "local_path",
        }
    )
    assert result["code"] == 501
    assert "文件下载失败" in result["msg"]


def test_invalid_base64_returns_501():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": "not-base64",
            "input_format": "base64",
            "file_name": "bad.xlsx",
        }
    )
    assert result["code"] == 501
    assert "文件下载失败" in result["msg"]


def test_invalid_base64_with_decodable_prefix_returns_501():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": "AAAA!!!!",
            "input_format": "base64",
            "file_name": "bad.xlsx",
        }
    )
    assert result["code"] == 501
    assert "文件下载失败" in result["msg"]


def test_invalid_xlsx_content_returns_502():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_invalid_xlsx()),
            "input_format": "base64",
            "file_name": "bad.xlsx",
        }
    )
    assert result["code"] == 502
    assert "Excel 解析失败" in result["msg"]


def test_response_code_constants():
    spec = importlib.util.spec_from_file_location("response", OPERATOR_DIR / "response.py")
    response = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(response)

    assert response.ResponseCode.SUCCESS == 200
    assert response.ResponseCode.PARAM_FAIL == 400
    assert response.ResponseCode.BUSINESS_FAIL == 500
