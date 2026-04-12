r"""pdf_parser automated tests.

Run:
uv run --python .\.venv\Scripts\python.exe -m pytest operators_test/pdf_parser_1_0_0 -v
"""

from __future__ import annotations

import base64
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import fitz

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("pdf_parser_1_0_0", ROOT_DIR)


def load_operator_module(module_filename: str, module_name: str):
    """Load one module from the operator directory."""
    sys.path.insert(0, str(OPERATOR_DIR))
    try:
        spec = importlib.util.spec_from_file_location(module_name, OPERATOR_DIR / module_filename)
        module = importlib.util.module_from_spec(spec)
        assert spec is not None and spec.loader is not None
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.pop(0)


def create_test_pdf() -> bytes:
    """Create a two-page PDF with headings and paragraphs."""
    doc = fitz.open()

    page1 = doc.new_page()
    page1.insert_text((72, 80), "Chapter One", fontsize=18, fontname="helv")
    page1.insert_text((72, 120), "This is the first paragraph.", fontsize=12, fontname="helv")
    page1.insert_text((72, 150), "1. Scope", fontsize=12, fontname="helv")
    page1.insert_text((72, 180), "This document is for parser testing.", fontsize=12, fontname="helv")

    page2 = doc.new_page()
    page2.insert_text((72, 80), "Chapter Two", fontsize=18, fontname="helv")
    page2.insert_text((72, 120), "This is the second page.", fontsize=12, fontname="helv")

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def create_table_pdf() -> bytes:
    """Create a PDF that contains one table between two paragraphs."""
    doc = fitz.open()
    page = doc.new_page()

    page.insert_text((72, 70), "Table Demo", fontsize=16, fontname="helv")
    page.insert_text((72, 95), "Before table", fontsize=12, fontname="helv")

    shape = page.new_shape()
    shape.draw_rect(fitz.Rect(72, 120, 272, 180))
    shape.draw_line(fitz.Point(72, 140), fitz.Point(272, 140))
    shape.draw_line(fitz.Point(172, 120), fitz.Point(172, 180))
    shape.finish(color=(0, 0, 0), width=1)
    shape.commit()

    page.insert_text((82, 135), "Col1", fontsize=10, fontname="helv")
    page.insert_text((182, 135), "Col2", fontsize=10, fontname="helv")
    page.insert_text((82, 165), "A", fontsize=10, fontname="helv")
    page.insert_text((182, 165), "B", fontsize=10, fontname="helv")
    page.insert_text((72, 205), "After table", fontsize=12, fontname="helv")

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def create_blank_pdf(page_count: int = 2) -> bytes:
    """Create a blank PDF for OCR limit tests."""
    doc = fitz.open()
    for _ in range(page_count):
        doc.new_page()
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def test_missing_file_data_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({})
    assert result["code"] == 400
    assert "file_data" in result["msg"]


def test_missing_input_format_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"file_data": "test"})
    assert result["code"] == 400
    assert "input_format" in result["msg"]


def test_invalid_input_format_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"file_data": "test", "input_format": "invalid"})
    assert result["code"] == 400
    assert "input_format" in result["msg"]


def test_storage_without_storage_service_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({"file_data": "test", "input_format": "storage"})
    assert result["code"] == 400
    assert "storage_service" in result["msg"]


def test_invalid_page_range_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    pdf_bytes = create_test_pdf()
    result = main.run(
        {
            "file_data": base64.b64encode(pdf_bytes).decode(),
            "input_format": "base64",
            "page_range": "invalid!@#",
        }
    )
    assert result["code"] == 400


def test_invalid_render_dpi_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    pdf_bytes = create_test_pdf()
    result = main.run(
        {
            "file_data": base64.b64encode(pdf_bytes).decode(),
            "input_format": "base64",
            "render_dpi": "invalid",
        }
    )
    assert result["code"] == 400


def test_invalid_vl_max_pages_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    pdf_bytes = create_test_pdf()
    result = main.run(
        {
            "file_data": base64.b64encode(pdf_bytes).decode(),
            "input_format": "base64",
            "vl_max_pages": -1,
        }
    )
    assert result["code"] == 400


def test_parse_pdf_success():
    main = load_operator_main(OPERATOR_DIR)
    pdf_bytes = create_test_pdf()
    result = main.run(
        {
            "file_data": base64.b64encode(pdf_bytes).decode(),
            "input_format": "base64",
            "file_name": "test.pdf",
            "ocr_mode": "off",
            "page_range": "all",
        }
    )

    assert_response_shape(result)
    assert result["code"] == 200
    assert set(result["data"].keys()) == {"parse_info", "blocks", "views", "ocr_pages"}

    parse_info = result["data"]["parse_info"]
    assert parse_info["file_type"] == "pdf"
    assert parse_info["parser_name"] == "pymupdf_pdfplumber"
    assert parse_info["has_ocr"] is False
    assert parse_info["page_count"] == 2

    blocks = result["data"]["blocks"]
    assert len(blocks) > 0
    for block in blocks:
        assert "block_id" in block
        assert "block_type" in block
        assert "text" in block
        assert "order_no" in block
        assert "path_text" in block
        assert "page_no" in block
        assert "sheet_name" in block
        assert "source" not in block
        assert "extra_json" not in block

    views = result["data"]["views"]
    assert views["plain_text"]
    assert views["reading_markdown"]
    assert result["data"]["ocr_pages"] == []


def test_parse_pdf_from_local_path():
    main = load_operator_main(OPERATOR_DIR)
    pdf_path = OPERATOR_DIR / ".tmp-local-test.pdf"

    try:
        pdf_path.write_bytes(create_test_pdf())
        result = main.run(
            {
                "file_data": str(pdf_path),
                "input_format": "local_path",
                "ocr_mode": "off",
            }
        )
        assert result["code"] == 200
        assert result["data"]["parse_info"]["page_count"] == 2
        assert len(result["data"]["blocks"]) > 0
    finally:
        if pdf_path.exists():
            pdf_path.unlink()


def test_page_range_parsing():
    main = load_operator_main(OPERATOR_DIR)
    pdf_bytes = create_test_pdf()
    result = main.run(
        {
            "file_data": base64.b64encode(pdf_bytes).decode(),
            "input_format": "base64",
            "page_range": "1",
            "ocr_mode": "off",
        }
    )

    assert result["code"] == 200
    assert result["data"]["parse_info"]["page_count"] == 2
    assert {block["page_no"] for block in result["data"]["blocks"]} == {1}


def test_table_order():
    main = load_operator_main(OPERATOR_DIR)
    pdf_bytes = create_table_pdf()
    result = main.run(
        {
            "file_data": base64.b64encode(pdf_bytes).decode(),
            "input_format": "base64",
            "ocr_mode": "off",
        }
    )

    assert result["code"] == 200
    block_types = [block["block_type"] for block in result["data"]["blocks"]]
    assert block_types == ["heading", "paragraph", "table", "paragraph"]

    table_block = next(block for block in result["data"]["blocks"] if block["block_type"] == "table")
    assert table_block["page_no"] == 1
    assert table_block["path_text"]


def test_full_page_single_column_table_is_filtered():
    parser_module = load_operator_module("parser.py", "pdf_parser_parser_for_single_col_filter")
    parser = parser_module.PDFParser(render_dpi=200)

    fake_table = SimpleNamespace(
        bbox=(36.0, 45.0, 559.0, 796.0),
        rows=[
            SimpleNamespace(
                bbox=(36.0, 45.0, 559.0, 420.0),
                cells=[(36.0, 45.0, 559.0, 420.0)],
            ),
            SimpleNamespace(
                bbox=(36.0, 420.0, 559.0, 796.0),
                cells=[(36.0, 420.0, 559.0, 796.0)],
            ),
        ],
        extract=lambda: [["Heading"], ["Long paragraph body"]],
    )

    table_block = parser._build_table_block(
        found_table=fake_table,
        page_no=1,
        page_width=595.0,
        page_height=842.0,
    )

    assert table_block is None


def test_sparse_edge_rows_are_trimmed_from_multi_column_table():
    parser_module = load_operator_module("parser.py", "pdf_parser_parser_for_edge_trim")
    parser = parser_module.PDFParser(render_dpi=200)

    fake_table = SimpleNamespace(
        bbox=(38.0, -50.0, 557.0, 796.0),
        rows=[
            SimpleNamespace(
                bbox=(38.0, 45.0, 557.0, 105.0),
                cells=[(38.0, 45.0, 557.0, 105.0), None, None, None, None],
            ),
            SimpleNamespace(
                bbox=(38.0, 120.0, 557.0, 180.0),
                cells=[
                    (38.0, 120.0, 80.0, 180.0),
                    (80.0, 120.0, 180.0, 180.0),
                    (180.0, 120.0, 300.0, 180.0),
                    (300.0, 120.0, 420.0, 180.0),
                    (420.0, 120.0, 557.0, 180.0),
                ],
            ),
            SimpleNamespace(
                bbox=(38.0, 180.0, 557.0, 240.0),
                cells=[
                    (38.0, 180.0, 80.0, 240.0),
                    (80.0, 180.0, 180.0, 240.0),
                    (180.0, 180.0, 300.0, 240.0),
                    (300.0, 180.0, 420.0, 240.0),
                    (420.0, 180.0, 557.0, 240.0),
                ],
            ),
            SimpleNamespace(
                bbox=(38.0, 240.0, 557.0, 320.0),
                cells=[(38.0, 240.0, 557.0, 320.0), None, None, None, None],
            ),
        ],
        extract=lambda: [
            ["This introduction paragraph is outside the real table and should be trimmed.", None, None, None, None],
            ["Col1", "Col2", "Col3", "Col4", "Col5"],
            ["A", "B", "C", "D", "E"],
            ["This trailing paragraph is also outside the real table and should be trimmed.", None, None, None, None],
        ],
    )

    table_block = parser._build_table_block(
        found_table=fake_table,
        page_no=2,
        page_width=595.0,
        page_height=842.0,
    )

    assert table_block is not None
    assert table_block.row_count == 2
    assert table_block.col_count == 5
    assert table_block.cells == [
        ["Col1", "Col2", "Col3", "Col4", "Col5"],
        ["A", "B", "C", "D", "E"],
    ]
    assert table_block.bbox == (38.0, 120.0, 557.0, 240.0)


def test_sample_pdf_first_pages_keep_paragraphs_and_tables_separate():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "file_data": str(OPERATOR_DIR / "sample.pdf"),
            "input_format": "local_path",
            "ocr_mode": "off",
            "page_range": "1-5",
        }
    )

    assert result["code"] == 200

    blocks = result["data"]["blocks"]
    blocks_by_page = {
        page_no: [block for block in blocks if block["page_no"] == page_no]
        for page_no in range(1, 6)
    }

    assert all(block["block_type"] != "table" for block in blocks_by_page[1])
    assert [block["block_type"] for block in blocks_by_page[2][:4]] == [
        "paragraph",
        "paragraph",
        "paragraph",
        "table",
    ]
    assert [block["block_type"] for block in blocks_by_page[3][:3]] == [
        "heading",
        "paragraph",
        "table",
    ]
    assert all(block["block_type"] != "table" for block in blocks_by_page[4])
    assert all(block["block_type"] != "table" for block in blocks_by_page[5])


def test_force_ocr_requires_llm_service():
    main = load_operator_main(OPERATOR_DIR)
    pdf_bytes = create_test_pdf()
    result = main.run(
        {
            "file_data": base64.b64encode(pdf_bytes).decode(),
            "input_format": "base64",
            "ocr_mode": "force",
        }
    )

    assert result["code"] == 400
    assert "llm_service" in result["msg"]


def test_vl_max_pages_limits_ocr(monkeypatch):
    core_module = load_operator_module("core.py", "pdf_parser_core_for_test")

    monkeypatch.setattr(
        core_module.PDFParser,
        "render_page_to_image",
        lambda self, pdf_bytes, page_no, dpi=None: b"fake-image",
    )
    monkeypatch.setattr(
        core_module.OCRClient,
        "recognize",
        lambda self, image_bytes, prompt=None, language_hint="": {"text": "OCR page text"},
    )

    result = core_module.parse_pdf_document(
        pdf_bytes=create_blank_pdf(page_count=2),
        ocr_mode="auto",
        llm_service={
            "base_url": "https://example.com/v1/chat/completions",
            "api_key": "sk-test",
            "model_name": "demo-vl",
        },
        page_range="all",
        render_dpi=200,
        vl_max_pages=1,
    )

    assert result["parse_info"]["has_ocr"] is True
    assert result["ocr_pages"] == [{"page_no": 1, "reason": "scan_page"}]
    assert [block["page_no"] for block in result["blocks"] if block["block_type"] == "ocr_text"] == [1]


def test_out_of_range_page_returns_invalid_page_range():
    main = load_operator_main(OPERATOR_DIR)
    pdf_bytes = create_test_pdf()
    result = main.run(
        {
            "file_data": base64.b64encode(pdf_bytes).decode(),
            "input_format": "base64",
            "page_range": "99",
            "ocr_mode": "off",
        }
    )

    assert result["code"] == 506
    assert "page_range" in result["msg"]


def test_output_keys_match_operator_yml():
    main = load_operator_main(OPERATOR_DIR)
    pdf_bytes = create_test_pdf()
    result = main.run(
        {
            "file_data": base64.b64encode(pdf_bytes).decode(),
            "input_format": "base64",
            "ocr_mode": "off",
        }
    )

    assert result["code"] == 200
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))


def test_response_code_constants():
    spec = importlib.util.spec_from_file_location("response", OPERATOR_DIR / "response.py")
    response = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(response)

    assert response.ResponseCode.SUCCESS == 200
    assert response.ResponseCode.PARAM_FAIL == 400
    assert response.ResponseCode.BUSINESS_FAIL == 500


def test_res_msg():
    spec = importlib.util.spec_from_file_location("response", OPERATOR_DIR / "response.py")
    response = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(response)

    res = response.ResMsg()
    assert res.data["code"] == 200
    assert res.data["msg"] == "请求成功"

    res = response.ResMsg(code=400, msg="参数错误", data={"error": "test"})
    assert res.data["code"] == 400
    assert res.data["msg"] == "参数错误"


def test_storage_service_error_without_minio(monkeypatch):
    main = load_operator_main(OPERATOR_DIR)
    storage_module = sys.modules["storage_service"]
    monkeypatch.setattr(storage_module, "HAS_MINIO", False)
    result = main.run(
        {
            "file_data": "test.pdf",
            "input_format": "storage",
            "storage_service": {
                "endpoint": "minio.example.com:9000",
                "access_key": "test",
                "secret_key": "test",
                "bucket_name": "test",
            },
            "ocr_mode": "off",
        }
    )

    assert result["code"] == 501
