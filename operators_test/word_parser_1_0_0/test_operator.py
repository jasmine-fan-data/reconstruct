"""word_parser_1_0_0 单元测试

Run:
    .venv\\Scripts\\python -m pytest operators_test/word_parser_1_0_0 -v
"""

from __future__ import annotations

import base64
import importlib.util
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from docx import Document

from operators_test.utils import (
    assert_response_shape,
    load_operator_main,
    operator_dir,
    output_param_ids,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("word_parser_1_0_0", ROOT_DIR)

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
# 测试用 .docx 构造工具（用 python-docx 生成，保证样式信息完整）
# ---------------------------------------------------------------------------

def _save_docx(doc: Document) -> bytes:
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _minimal_docx() -> bytes:
    """最小有效 .docx：一个普通段落。"""
    doc = Document()
    doc.add_paragraph("Hello word parser")
    return _save_docx(doc)


def _heading_paragraph_docx() -> bytes:
    """包含 Heading 1 标题和正文段落的 .docx。"""
    doc = Document()
    doc.add_heading("Chapter One", level=1)
    doc.add_paragraph("This is body text under chapter one.")
    return _save_docx(doc)


def _table_docx() -> bytes:
    """包含简单 2×2 表格的 .docx。"""
    doc = Document()
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Name"
    table.cell(0, 1).text = "Value"
    table.cell(1, 0).text = "Alpha"
    table.cell(1, 1).text = "1"
    return _save_docx(doc)


def _list_docx() -> bytes:
    """包含列表项的 .docx。"""
    doc = Document()
    doc.add_paragraph("First bullet", style="List Bullet")
    return _save_docx(doc)


def _headers_footers_docx() -> bytes:
    """包含页眉、正文、页脚的 .docx。"""
    doc = Document()
    section = doc.sections[0]
    section.header.paragraphs[0].text = "HEADER"
    doc.add_paragraph("BODY")
    section.footer.paragraphs[0].text = "FOOTER"
    return _save_docx(doc)


def _multilevel_heading_docx() -> bytes:
    """包含多级标题的 .docx。"""
    doc = Document()
    doc.add_heading("Heading One", level=1)
    doc.add_heading("Heading Two", level=2)
    doc.add_paragraph("Nested body")
    return _save_docx(doc)


def _invalid_docx_zip() -> bytes:
    """构造一个带 PK 头但不是合法 Word 结构的 ZIP。"""
    buf = BytesIO()
    with ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types></Types>")
    return buf.getvalue()


def _b64(docx_bytes: bytes) -> str:
    return base64.b64encode(docx_bytes).decode("ascii")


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
    result = main.run({"file_data": "obj.docx", "input_format": "storage"})
    assert result["code"] == 400
    assert "storage_service" in result["msg"]


def test_storage_missing_fields_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": "obj.docx",
            "input_format": "storage",
            "storage_service": {"endpoint": "http://minio:9000"},
        }
    )
    assert result["code"] == 400
    assert "storage_service" in result["msg"]


def test_include_headers_footers_non_bool_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_docx()),
            "input_format": "base64",
            "include_headers_footers": "yes",
        }
    )
    assert result["code"] == 400
    assert "include_headers_footers" in result["msg"]


def test_invalid_file_name_extension_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_docx()),
            "input_format": "base64",
            "file_name": "bad.pdf",
        }
    )
    assert result["code"] == 400
    assert "file_name" in result["msg"]


# ---------------------------------------------------------------------------
# 成功解析测试（200）
# ---------------------------------------------------------------------------

def test_minimal_docx_returns_200():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_docx()),
            "input_format": "base64",
            "file_name": "minimal.docx",
        }
    )
    assert_response_shape(result)
    assert result["code"] == 200, result["msg"]


def test_output_keys_match_operator_yml():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_docx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))


def test_parse_info_shape_and_fixed_values():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_docx()),
            "input_format": "base64",
            "file_name": "test.docx",
        }
    )
    assert result["code"] == 200
    parse_info = result["data"]["parse_info"]
    assert parse_info == {
        "file_type": "word",
        "parser_name": "python_docx",
        "has_ocr": False,
        "page_count": 0,
    }


def test_ocr_pages_always_empty():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_docx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    assert result["data"]["ocr_pages"] == []


def test_blocks_have_correct_keys():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_docx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    blocks = result["data"]["blocks"]
    assert isinstance(blocks, list)
    assert len(blocks) > 0
    for block in blocks:
        assert set(block.keys()) == EXPECTED_BLOCK_KEYS


def test_blocks_page_no_zero_and_sheet_name_empty():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_docx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    for block in result["data"]["blocks"]:
        assert block["page_no"] == 0
        assert block["sheet_name"] == ""


def test_paragraph_block_text_content():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_minimal_docx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    texts = [b["text"] for b in result["data"]["blocks"]]
    assert any("Hello" in t for t in texts)


def test_heading_block_type_and_path_text():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_heading_paragraph_docx()),
            "input_format": "base64",
            "file_name": "heading.docx",
        }
    )
    assert result["code"] == 200
    blocks = result["data"]["blocks"]
    heading_blocks = [b for b in blocks if b["block_type"] == "heading"]
    assert heading_blocks, "应包含 heading 块"
    heading = heading_blocks[0]
    assert "Chapter One" in heading["text"]
    assert "Chapter One" in heading["path_text"]

    para_blocks = [b for b in blocks if b["block_type"] == "paragraph"]
    assert para_blocks, "应包含 paragraph 块"
    assert para_blocks[0]["path_text"] == "Chapter One"


def test_table_block_is_markdown():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_table_docx()),
            "input_format": "base64",
            "file_name": "table.docx",
        }
    )
    assert result["code"] == 200
    blocks = result["data"]["blocks"]
    table_blocks = [b for b in blocks if b["block_type"] == "table"]
    assert table_blocks, "应包含 table 块"
    table_text = table_blocks[0]["text"]
    assert "|" in table_text
    assert "Name" in table_text
    assert "Value" in table_text


def test_list_item_block_type():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_list_docx()),
            "input_format": "base64",
            "file_name": "list.docx",
        }
    )
    assert result["code"] == 200
    block_types = [block["block_type"] for block in result["data"]["blocks"]]
    assert "list_item" in block_types


def test_views_contain_plain_text_and_markdown():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_heading_paragraph_docx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    views = result["data"]["views"]
    assert "plain_text" in views
    assert "reading_markdown" in views
    assert "Chapter One" in views["plain_text"]
    assert "# Chapter One" in views["reading_markdown"]


def test_multilevel_heading_markdown_preserves_levels():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_multilevel_heading_docx()),
            "input_format": "base64",
            "file_name": "multilevel.docx",
        }
    )
    assert result["code"] == 200
    markdown = result["data"]["views"]["reading_markdown"]
    assert "# Heading One" in markdown
    assert "## Heading Two" in markdown


def test_order_no_is_sequential():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_heading_paragraph_docx()),
            "input_format": "base64",
        }
    )
    assert result["code"] == 200
    order_nos = [b["order_no"] for b in result["data"]["blocks"]]
    assert order_nos == list(range(1, len(order_nos) + 1))


def test_local_path_input_format():
    main = load_operator_main(OPERATOR_DIR)
    tmp_path = OPERATOR_DIR / ".tmp-local-test.docx"
    tmp_path.write_bytes(_minimal_docx())
    try:
        result = main.run(
            {
                "file_data": str(tmp_path),
                "input_format": "local_path",
                "file_name": "local.docx",
            }
        )
        assert result["code"] == 200
        assert result["data"]["parse_info"]["file_type"] == "word"
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


def test_local_path_not_exist_returns_error():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": "/nonexistent/path/file.docx",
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
            "file_name": "bad.docx",
        }
    )
    assert result["code"] == 501
    assert "文件下载失败" in result["msg"]


def test_invalid_docx_container_returns_502():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_invalid_docx_zip()),
            "input_format": "base64",
            "file_name": "bad.docx",
        }
    )
    assert result["code"] == 502
    assert "Word 解析失败" in result["msg"]


def test_include_headers_footers_places_header_before_body_and_footer_after():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": _b64(_headers_footers_docx()),
            "input_format": "base64",
            "file_name": "headers.docx",
            "include_headers_footers": True,
        }
    )
    assert result["code"] == 200
    texts = [block["text"] for block in result["data"]["blocks"]]
    assert texts == ["HEADER", "BODY", "FOOTER"]


def test_storage_secure_defaults_to_false(monkeypatch):
    module_name = "word_parser_storage_service_for_test"
    spec = importlib.util.spec_from_file_location(module_name, OPERATOR_DIR / "storage_service.py")
    storage_service = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None

    import sys

    sys.path.insert(0, str(OPERATOR_DIR))
    try:
        spec.loader.exec_module(storage_service)
    finally:
        sys.path.pop(0)

    captured = {}

    class FakeResponse:
        def read(self):
            return b"docx-bytes"

        def close(self):
            return None

        def release_conn(self):
            return None

    class FakeMinio:
        def __init__(self, host, access_key, secret_key, secure):
            captured["host"] = host
            captured["access_key"] = access_key
            captured["secret_key"] = secret_key
            captured["secure"] = secure

        def get_object(self, bucket_name, object_key):
            captured["bucket_name"] = bucket_name
            captured["object_key"] = object_key
            return FakeResponse()

    monkeypatch.setattr(storage_service, "Minio", FakeMinio)

    result = storage_service.download_file(
        "folder/sample.docx",
        "storage",
        {
            "endpoint": "http://minio:9000",
            "access_key": "ak",
            "secret_key": "sk",
            "bucket_name": "docs",
        },
    )

    assert result == b"docx-bytes"
    assert captured["host"] == "minio:9000"
    assert captured["bucket_name"] == "docs"
    assert captured["object_key"] == "folder/sample.docx"
    assert captured["secure"] is False


def test_response_code_constants():
    spec = importlib.util.spec_from_file_location("response", OPERATOR_DIR / "response.py")
    response = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(response)

    assert response.ResponseCode.SUCCESS == 200
    assert response.ResponseCode.PARAM_FAIL == 400
    assert response.ResponseCode.BUSINESS_FAIL == 500
