"""file_meta_extractor_1_0_0 单元测试。

Run: uv run pytest operators_test/file_meta_extractor_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import base64
import importlib.util
import sys
import zipfile
from io import BytesIO
from pathlib import Path

import pytest

from operators_test.utils import (
    assert_response_shape,
    load_operator_main,
    operator_dir,
    output_param_ids,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("file_meta_extractor_1_0_0", ROOT_DIR)


def _load_module(module_name: str, file_name: str):
    """Load one module from the operator directory."""
    spec = importlib.util.spec_from_file_location(module_name, OPERATOR_DIR / file_name)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    sys.path.insert(0, str(OPERATOR_DIR))
    try:
        for name in ["log", "response", "core"]:
            sys.modules.pop(name, None)
        spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
    return module


# ---------- helper functions ----------


def _create_test_pdf(page_count: int = 2) -> bytes:
    """Create a test PDF with specified pages."""
    import fitz

    doc = fitz.open()
    for i in range(page_count):
        page = doc.new_page()
        page.insert_text((72, 80), f"Page {i + 1}", fontsize=14)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _create_test_png(width: int = 100, height: int = 50) -> bytes:
    """Create a test PNG image."""
    from PIL import Image

    img = Image.new("RGB", (width, height), (255, 0, 0))
    buf = BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def _create_test_docx() -> bytes:
    """Create a test Word document."""
    from docx import Document

    doc = Document()
    doc.add_paragraph("First paragraph")
    doc.add_paragraph("Second paragraph")
    doc.add_table(rows=2, cols=2)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _create_test_xlsx(sheet_names: list | None = None) -> bytes:
    """Create a test Excel file."""
    from openpyxl import Workbook

    if sheet_names is None:
        sheet_names = ["Sheet1", "Summary"]
    wb = Workbook()
    wb.active.title = sheet_names[0]
    for name in sheet_names[1:]:
        wb.create_sheet(name)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _create_test_pptx() -> bytes:
    """Create a minimal OOXML presentation package for type detection."""
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(
            "[Content_Types].xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
    <Override PartName="/ppt/presentation.xml"
        ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
</Types>""",
        )
        zf.writestr("ppt/presentation.xml", "<ppt/>")
    return buf.getvalue()


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


# ---------- tests ----------


class TestParamValidation:
    def test_non_dict_inputs_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run("invalid")
        assert result["code"] == 400
        assert "inputs" in result["msg"]

    def test_missing_file_data_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({})
        assert result["code"] == 400
        assert "file_data" in result["msg"]

    def test_empty_file_data_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": "   "})
        assert result["code"] == 400
        assert "file_data" in result["msg"]

    @pytest.mark.parametrize("invalid_value", [True, 123, [], {}])
    def test_non_string_file_data_returns_400(self, invalid_value):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": invalid_value})
        assert result["code"] == 400
        assert "file_data 必须为字符串" in result["msg"]


class TestTypeDetection:
    def test_pdf_type_detection(self):
        main = load_operator_main(OPERATOR_DIR)
        pdf_bytes = _create_test_pdf()
        result = main.run({"file_data": _b64(pdf_bytes), "file_name": "test.pdf"})
        assert result["code"] == 200
        data = result["data"]
        assert data["mime_type"] == "application/pdf"
        assert data["file_extension"] == "pdf"
        assert data["file_category"] == "document"

    def test_jpeg_type_detection(self):
        main = load_operator_main(OPERATOR_DIR)
        jpeg_header = b"\xff\xd8\xff\xe0" + b"\x00" * 100
        result = main.run({"file_data": _b64(jpeg_header), "file_name": "photo.jpg"})
        assert result["code"] == 200
        data = result["data"]
        assert data["file_category"] == "image"
        assert data["mime_type"] == "image/jpeg"

    def test_png_type_detection(self):
        main = load_operator_main(OPERATOR_DIR)
        png_bytes = _create_test_png()
        result = main.run({"file_data": _b64(png_bytes), "file_name": "img.png"})
        assert result["code"] == 200
        data = result["data"]
        assert data["file_category"] == "image"
        assert data["mime_type"] == "image/png"

    def test_webp_type_detection(self):
        main = load_operator_main(OPERATOR_DIR)
        # RIFF header + file size placeholder + WEBP tag + some padding
        webp_bytes = b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"\x00" * 50
        result = main.run({"file_data": _b64(webp_bytes), "file_name": "image.webp"})
        assert result["code"] == 200
        data = result["data"]
        assert data["file_category"] == "image"
        assert data["mime_type"] == "image/webp"

    def test_docx_type_detection(self):
        main = load_operator_main(OPERATOR_DIR)
        docx_bytes = _create_test_docx()
        result = main.run({"file_data": _b64(docx_bytes), "file_name": "doc.docx"})
        assert result["code"] == 200
        data = result["data"]
        assert data["file_category"] == "document"
        assert "wordprocessingml" in data["mime_type"]

    def test_xlsx_type_detection(self):
        main = load_operator_main(OPERATOR_DIR)
        xlsx_bytes = _create_test_xlsx()
        result = main.run({"file_data": _b64(xlsx_bytes), "file_name": "sheet.xlsx"})
        assert result["code"] == 200
        data = result["data"]
        assert data["file_category"] == "document"
        assert "spreadsheetml" in data["mime_type"]

    def test_pptx_type_detection(self):
        main = load_operator_main(OPERATOR_DIR)
        pptx_bytes = _create_test_pptx()
        result = main.run({"file_data": _b64(pptx_bytes), "file_name": "slides.pptx"})
        assert result["code"] == 200
        data = result["data"]
        assert data["file_category"] == "document"
        assert "presentationml.presentation" in data["mime_type"]
        assert data["file_extension"] == "pptx"

    def test_text_fallback_detection(self):
        main = load_operator_main(OPERATOR_DIR)
        text_bytes = b"Hello World"
        result = main.run({"file_data": _b64(text_bytes), "file_name": "note.txt"})
        assert result["code"] == 200
        data = result["data"]
        assert data["file_category"] == "text"

    def test_unknown_binary_detection(self):
        main = load_operator_main(OPERATOR_DIR)
        # binary with null bytes to avoid text detection
        unknown_bytes = b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09"
        result = main.run({"file_data": _b64(unknown_bytes), "file_name": "data.bin"})
        assert result["code"] == 200
        data = result["data"]
        assert data["file_category"] == "unknown"
        assert data["mime_type"] == "application/octet-stream"

    def test_extension_fallback(self):
        """Random binary with .pdf extension should remain unknown."""
        main = load_operator_main(OPERATOR_DIR)
        random_bytes = b"\x00\x00\x00\x00" + b"\xab\xcd\xef" * 20
        result = main.run({"file_data": _b64(random_bytes), "file_name": "report.pdf"})
        assert result["code"] == 200
        data = result["data"]
        assert data["mime_type"] == "application/octet-stream"
        assert data["file_category"] == "unknown"
        assert data["file_extension"] == "pdf"


class TestPropertyExtraction:
    def test_pdf_property_extraction(self):
        main = load_operator_main(OPERATOR_DIR)
        pdf_bytes = _create_test_pdf(page_count=2)
        result = main.run({"file_data": _b64(pdf_bytes), "file_name": "test.pdf"})
        assert result["code"] == 200
        doc_props = result["data"]["doc_properties"]
        assert doc_props["page_count"] == 2

    def test_docx_property_extraction(self):
        main = load_operator_main(OPERATOR_DIR)
        docx_bytes = _create_test_docx()
        result = main.run({"file_data": _b64(docx_bytes), "file_name": "test.docx"})
        assert result["code"] == 200
        doc_props = result["data"]["doc_properties"]
        assert doc_props["paragraph_count"] == 2
        assert doc_props["table_count"] == 1

    def test_xlsx_property_extraction(self):
        main = load_operator_main(OPERATOR_DIR)
        xlsx_bytes = _create_test_xlsx(sheet_names=["Sheet1", "Summary", "Data"])
        result = main.run({"file_data": _b64(xlsx_bytes), "file_name": "test.xlsx"})
        assert result["code"] == 200
        doc_props = result["data"]["doc_properties"]
        assert doc_props["sheet_count"] == 3
        assert doc_props["sheet_names"] == [
            {"name": "Sheet1"},
            {"name": "Summary"},
            {"name": "Data"},
        ]

    def test_image_property_extraction(self):
        main = load_operator_main(OPERATOR_DIR)
        png_bytes = _create_test_png(width=100, height=50)
        result = main.run({"file_data": _b64(png_bytes), "file_name": "img.png"})
        assert result["code"] == 200
        img_props = result["data"]["image_properties"]
        assert img_props["width"] == 100
        assert img_props["height"] == 50
        assert img_props["color_mode"] == "RGB"

    def test_text_property_extraction(self):
        main = load_operator_main(OPERATOR_DIR)
        text = "Line one\nLine two\nLine three"
        text_bytes = text.encode("utf-8")
        result = main.run({"file_data": _b64(text_bytes), "file_name": "note.txt"})
        assert result["code"] == 200
        text_props = result["data"]["text_properties"]
        assert text_props["encoding"] == "ascii"
        assert text_props["line_count"] == 3
        assert text_props["char_count"] == len(text)

    def test_unknown_type_empty_properties(self):
        main = load_operator_main(OPERATOR_DIR)
        unknown_bytes = b"\x00\x01\x02\x03\x04"
        result = main.run({"file_data": _b64(unknown_bytes), "file_name": "data.bin"})
        assert result["code"] == 200
        data = result["data"]
        assert data["doc_properties"] == {}
        assert data["image_properties"] == {}
        assert data["text_properties"] == {}


class TestDocTimeProperties:
    """文档内部时间属性提取测试。"""

    def test_pdf_has_creation_and_modification_date(self):
        main = load_operator_main(OPERATOR_DIR)
        # 使用真实 sample.pdf（包含 creationDate 和 modDate）
        sample_pdf = ROOT_DIR / "operators_mock" / "pdf_parser_1_0_0" / "sample.pdf"
        if not sample_pdf.exists():
            pytest.skip("sample.pdf not found")
        with open(sample_pdf, "rb") as f:
            pdf_bytes = f.read()
        result = main.run({"file_data": _b64(pdf_bytes), "file_name": "sample.pdf"})
        assert result["code"] == 200
        doc_props = result["data"]["doc_properties"]
        assert "creation_date" in doc_props
        assert "modification_date" in doc_props
        assert doc_props["creation_date"] != ""
        assert "T" in doc_props["creation_date"]

    def test_docx_has_creation_and_modification_date(self):
        main = load_operator_main(OPERATOR_DIR)
        docx_bytes = _create_test_docx()
        result = main.run({"file_data": _b64(docx_bytes), "file_name": "test.docx"})
        assert result["code"] == 200
        doc_props = result["data"]["doc_properties"]
        assert "creation_date" in doc_props
        assert "modification_date" in doc_props
        assert doc_props["creation_date"] != ""
        # python-docx returns datetime, should be ISO format
        assert "T" in doc_props["creation_date"]

    def test_xlsx_has_creation_and_modification_date(self):
        main = load_operator_main(OPERATOR_DIR)
        xlsx_bytes = _create_test_xlsx(sheet_names=["Sheet1"])
        result = main.run({"file_data": _b64(xlsx_bytes), "file_name": "test.xlsx"})
        assert result["code"] == 200
        doc_props = result["data"]["doc_properties"]
        assert "creation_date" in doc_props
        assert "modification_date" in doc_props
        assert doc_props["creation_date"] != ""
        assert "T" in doc_props["creation_date"]

    def test_pdf_date_normalization(self):
        core = _load_module("core_test_pdf_date", "core.py")
        # Standard PDF date format: D:YYYYMMDDHHmmSSOHH'mm'
        assert core._normalize_pdf_date("D:20260205233322Z00'00'") == "2026-02-05T23:33:22Z"
        assert core._normalize_pdf_date("D:20260411215402+08'00'") == "2026-04-11T21:54:02+08:00"
        assert core._normalize_pdf_date("") == ""
        assert core._normalize_pdf_date(None) == ""
        # Short/malformed date returns as-is
        short = "D:2026"
        assert core._normalize_pdf_date(short) == short

    def test_format_datetime_with_none(self):
        core = _load_module("core_test_fmt_dt", "core.py")
        assert core._format_datetime(None) == ""
        assert core._format_datetime("") == ""

    def test_format_datetime_with_datetime_object(self):
        core = _load_module("core_test_fmt_dt2", "core.py")
        from datetime import datetime, timezone

        dt = datetime(2026, 4, 14, 10, 30, 0, tzinfo=timezone.utc)
        assert core._format_datetime(dt) == "2026-04-14T10:30:00+00:00"


class TestFileSize:
    def test_file_size_correct(self):
        main = load_operator_main(OPERATOR_DIR)
        content = b"Hello World"
        result = main.run({"file_data": _b64(content), "file_name": "test.txt"})
        assert result["code"] == 200
        assert result["data"]["file_size"] == len(content)

    def test_file_size_readable_format(self):
        main = load_operator_main(OPERATOR_DIR)
        # Test KB format
        content = b"A" * 2048
        result = main.run({"file_data": _b64(content), "file_name": "test.txt"})
        assert result["code"] == 200
        assert "KB" in result["data"]["file_size_readable"]

        # Test B format
        content_small = b"Hi"
        result2 = main.run({"file_data": _b64(content_small), "file_name": "test.txt"})
        assert result2["code"] == 200
        assert "B" in result2["data"]["file_size_readable"]


class TestBase64Decoding:
    @pytest.mark.parametrize("invalid_base64", ["not-valid-base64!!", "%%%"])
    def test_invalid_base64_returns_400(self, invalid_base64):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": invalid_base64, "file_name": "test.txt"})
        assert result["code"] == 400
        assert "Base64解码失败" in result["msg"]


class TestOutputStructure:
    def test_output_keys_match_operator_yml(self):
        main = load_operator_main(OPERATOR_DIR)
        content = _create_test_pdf()
        result = main.run({"file_data": _b64(content), "file_name": "test.pdf"})
        assert result["code"] == 200
        assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))

    def test_response_shape(self):
        main = load_operator_main(OPERATOR_DIR)
        content = b"Hello"
        result = main.run({"file_data": _b64(content), "file_name": "test.txt"})
        assert_response_shape(result)
        assert result["code"] == 200

    def test_file_category_values(self):
        main = load_operator_main(OPERATOR_DIR)
        valid_categories = {"document", "image", "text", "unknown"}

        # Test document category
        pdf_bytes = _create_test_pdf()
        result = main.run({"file_data": _b64(pdf_bytes), "file_name": "test.pdf"})
        assert result["code"] == 200
        assert result["data"]["file_category"] in valid_categories

        # Test image category
        png_bytes = _create_test_png()
        result = main.run({"file_data": _b64(png_bytes), "file_name": "img.png"})
        assert result["code"] == 200
        assert result["data"]["file_category"] in valid_categories


class TestResponseConstants:
    def test_response_code_constants(self):
        response = _load_module("response_test", "response.py")
        assert response.ResponseCode.SUCCESS == 200
        assert response.ResponseCode.PARAM_FAIL == 400
        assert response.ResponseCode.BUSINESS_FAIL == 500

    def test_resmsg_data_property(self):
        response = _load_module("response_test_data", "response.py")
        resp = response.ResMsg(data={"key": "val"}, code=200, msg="ok")
        assert resp.data == {"code": 200, "msg": "ok", "data": {"key": "val"}}
