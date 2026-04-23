"""image_parser_1_0_0 单元测试。

Run: uv run pytest operators_test/image_parser_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import base64
import importlib.util
import json
import sys
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image

from operators_test.utils import (
    assert_response_shape,
    load_operator_main,
    operator_dir,
    output_param_ids,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("image_parser_1_0_0", ROOT_DIR)

VALID_LLM_SERVICE = {
    "base_url": "https://api.test.com/v1/chat/completions",
    "api_key": "test_key_valid",
    "model_name": "test_model",
}

VALID_STORAGE_SERVICE = {
    "endpoint": "http://minio:9000",
    "access_key": "minioadmin",
    "secret_key": "minioadmin",
    "bucket_name": "test-bucket",
    "secure": False,
}

EXPECTED_BLOCK_KEYS = {
    "block_id",
    "block_type",
    "text",
    "order_no",
    "path_text",
    "page_no",
    "sheet_name",
}

MOCK_VL_BLOCKS_RESULT = {
    "detected_mode": "document",
    "blocks": [
        {"block_type": "ocr_text", "text": "第一段正文"},
        {"block_type": "table", "text": "| 列1 | 列2 |\n| --- | --- |\n| 值1 | 值2 |"},
        {"block_type": "ocr_text", "text": "第二段正文"},
    ],
    "content_summary": "这是一张制度说明图片",
    "layout_description": "图片为纵向文档布局，上方标题，下方包含一张表格。",
}

MOCK_GENERAL_RESULT = {
    "detected_mode": "general",
    "blocks": [{"block_type": "ocr_text", "text": "海报主标题"}],
    "content_summary": "一张活动海报",
    "layout_description": "图片为横向海报构图，右侧为主体商品。",
}


def _make_png_bytes() -> bytes:
    img = Image.new("RGBA", (4, 4), (255, 0, 0, 255))
    buf = BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def _b64_png() -> str:
    return base64.b64encode(_make_png_bytes()).decode("ascii")


def _load_module(module_name: str, file_name: str):
    spec = importlib.util.spec_from_file_location(module_name, OPERATOR_DIR / file_name)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    sys.path.insert(0, str(OPERATOR_DIR))
    try:
        for name in ["log", "response", "storage_service", "core"]:
            sys.modules.pop(name, None)
        spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
    return module


def _mock_requests_post(vl_result):
    def _post(url, **kwargs):
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": json.dumps(vl_result, ensure_ascii=False)}}]
        }
        return mock_resp

    return _post


class TestParamValidation:
    def test_missing_file_data_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"input_format": "base64", "llm_service": VALID_LLM_SERVICE})
        assert result["code"] == 400
        assert "file_data" in result["msg"]

    def test_invalid_input_format_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": _b64_png(), "input_format": "ftp", "llm_service": VALID_LLM_SERVICE})
        assert result["code"] == 400
        assert "input_format" in result["msg"]

    def test_missing_llm_service_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": _b64_png(), "input_format": "base64"})
        assert result["code"] == 400
        assert "llm_service" in result["msg"]

    def test_invalid_image_mode_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run(
            {"file_data": _b64_png(), "input_format": "base64", "llm_service": VALID_LLM_SERVICE, "image_mode": "x"}
        )
        assert result["code"] == 400
        assert "image_mode" in result["msg"]

    def test_storage_missing_bucket_name_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run(
            {
                "file_data": "obj.png",
                "input_format": "storage",
                "llm_service": VALID_LLM_SERVICE,
                "storage_service": {"endpoint": "http://x", "access_key": "a", "secret_key": "s"},
            }
        )
        assert result["code"] == 400
        assert "bucket_name" in result["msg"]

    def test_url_only_allows_http_https(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run(
            {"file_data": "file:///tmp/a.png", "input_format": "url", "llm_service": VALID_LLM_SERVICE}
        )
        assert result["code"] == 400
        assert "http/https" in result["msg"]

    def test_url_blocks_private_address(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run(
            {"file_data": "http://127.0.0.1/a.png", "input_format": "url", "llm_service": VALID_LLM_SERVICE}
        )
        assert result["code"] == 400
        assert "受限地址" in result["msg"]

    def test_url_blocks_disallowed_port(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run(
            {"file_data": "https://8.8.8.8:8443/a.png", "input_format": "url", "llm_service": VALID_LLM_SERVICE}
        )
        assert result["code"] == 400
        assert "端口" in result["msg"]

    def test_local_path_outside_workspace_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        outside_path = ROOT_DIR.parent / "outside.png"
        result = main.run(
            {"file_data": str(outside_path), "input_format": "local_path", "llm_service": VALID_LLM_SERVICE}
        )
        assert result["code"] == 400
        assert "工作区" in result["msg"]

    def test_local_path_directory_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run(
            {"file_data": str(OPERATOR_DIR), "input_format": "local_path", "llm_service": VALID_LLM_SERVICE}
        )
        assert result["code"] == 400
        assert "指向文件" in result["msg"]


class TestOutputStructure:
    def _run_with_mock(self, vl_result=MOCK_VL_BLOCKS_RESULT, **overrides):
        main = load_operator_main(OPERATOR_DIR)
        inputs = {"file_data": _b64_png(), "input_format": "base64", "llm_service": VALID_LLM_SERVICE}
        inputs.update(overrides)
        with patch("requests.post", side_effect=_mock_requests_post(vl_result)):
            return main.run(inputs)

    def test_output_keys_match_operator_yml(self):
        result = self._run_with_mock()
        assert result["code"] == 200
        assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))

    def test_parse_info_contains_detected_mode(self):
        result = self._run_with_mock()
        assert result["code"] == 200
        assert result["data"]["parse_info"] == {
            "file_type": "image",
            "parser_name": "vl",
            "has_ocr": True,
            "page_count": 0,
            "detected_mode": "document",
        }

    def test_ocr_pages_always_has_one_record(self):
        result = self._run_with_mock()
        assert result["code"] == 200
        assert result["data"]["ocr_pages"] == [{"page_no": 1, "reason": "vl_ocr"}]

    def test_blocks_preserve_vl_order(self):
        result = self._run_with_mock()
        blocks = result["data"]["blocks"]
        assert [block["text"] for block in blocks] == ["第一段正文", "| 列1 | 列2 |\n| --- | --- |\n| 值1 | 值2 |", "第二段正文"]
        assert [block["order_no"] for block in blocks] == [1, 2, 3]

    def test_blocks_have_correct_keys(self):
        result = self._run_with_mock()
        for block in result["data"]["blocks"]:
            assert set(block.keys()) == EXPECTED_BLOCK_KEYS

    def test_views_contain_new_semantic_fields(self):
        result = self._run_with_mock()
        views = result["data"]["views"]
        assert set(views.keys()) == {"plain_text", "reading_markdown", "content_summary", "layout_description"}
        assert views["content_summary"] == MOCK_VL_BLOCKS_RESULT["content_summary"]
        assert views["layout_description"] == MOCK_VL_BLOCKS_RESULT["layout_description"]

    def test_plain_text_is_not_markdown_table(self):
        result = self._run_with_mock()
        plain_text = result["data"]["views"]["plain_text"]
        markdown = result["data"]["views"]["reading_markdown"]
        assert "值1\t值2" in plain_text
        assert "| --- | --- |" not in plain_text
        assert "| --- | --- |" in markdown

    def test_response_shape(self):
        result = self._run_with_mock()
        assert_response_shape(result)
        assert result["code"] == 200


class TestCoreLogic:
    def _load_core(self):
        return _load_module(f"image_parser_core_test_{id(self)}", "core.py")

    def test_vl_blocks_are_used_as_primary_source(self):
        core = self._load_core()
        with patch.object(core, "call_vl_service", return_value=MOCK_VL_BLOCKS_RESULT):
            result = core.parse_image(_make_png_bytes(), "test.png", VALID_LLM_SERVICE, "auto")
        assert [block["block_type"] for block in result["blocks"]] == ["ocr_text", "table", "ocr_text"]
        assert result["parse_info"]["detected_mode"] == "document"

    def test_legacy_text_and_tables_fields_still_supported(self):
        core = self._load_core()
        legacy_result = {
            "text_content": "示例文字内容",
            "tables": "| A | B |\n| --- | --- |\n| 1 | 2 |",
            "image_description": "旧版布局描述",
            "description": "旧版摘要",
        }
        with patch.object(core, "call_vl_service", return_value=legacy_result):
            result = core.parse_image(_make_png_bytes(), "test.png", VALID_LLM_SERVICE, "auto")
        assert [block["block_type"] for block in result["blocks"]] == ["ocr_text", "table"]
        assert result["views"]["content_summary"] == "旧版摘要"
        assert result["views"]["layout_description"] == "旧版布局描述"

    def test_alias_block_type_is_normalized(self):
        core = self._load_core()
        vl_result = {
            "blocks": [
                {"block_type": "heading", "text": "标题"},
                {"block_type": "markdown_table", "text": "| A | B |\n| --- | --- |\n| 1 | 2 |"},
            ]
        }
        with patch.object(core, "call_vl_service", return_value=vl_result):
            result = core.parse_image(_make_png_bytes(), "test.png", VALID_LLM_SERVICE, "auto")
        assert [block["block_type"] for block in result["blocks"]] == ["ocr_text", "table"]

    def test_empty_vl_result_returns_empty_views(self):
        core = self._load_core()
        with patch.object(core, "call_vl_service", return_value={}):
            result = core.parse_image(_make_png_bytes(), "test.png", VALID_LLM_SERVICE, "auto")
        assert result["blocks"] == []
        assert result["views"] == {
            "plain_text": "",
            "reading_markdown": "",
            "content_summary": "",
            "layout_description": "",
        }
        assert result["parse_info"]["detected_mode"] == "general"

    def test_explicit_image_mode_wins_over_detected_mode(self):
        core = self._load_core()
        with patch.object(core, "call_vl_service", return_value=MOCK_GENERAL_RESULT):
            result = core.parse_image(_make_png_bytes(), "test.png", VALID_LLM_SERVICE, "document")
        assert result["parse_info"]["detected_mode"] == "document"

    def test_mode_prompts_are_meaningfully_different(self):
        core = self._load_core()
        prompts = {}

        def fake_post(url, **kwargs):
            payload = kwargs["json"]
            prompt = payload["messages"][0]["content"][1]["text"]
            if "detected_mode" in prompt:
                prompts["auto"] = prompt
            elif "文档图像分析助手" in prompt:
                prompts["document"] = prompt
            else:
                prompts["general"] = prompt

            mock_resp = MagicMock()
            mock_resp.raise_for_status.return_value = None
            mock_resp.json.return_value = {
                "choices": [{"message": {"content": json.dumps(MOCK_GENERAL_RESULT, ensure_ascii=False)}}]
            }
            return mock_resp

        with patch("requests.post", side_effect=fake_post):
            core.call_vl_service(VALID_LLM_SERVICE, "data:image/png;base64,abc", "document")
            core.call_vl_service(VALID_LLM_SERVICE, "data:image/png;base64,abc", "general")
            core.call_vl_service(VALID_LLM_SERVICE, "data:image/png;base64,abc", "auto")

        assert "content_summary" in prompts["document"]
        assert "detected_mode" not in prompts["document"]
        assert "detected_mode" not in prompts["general"]
        assert "detected_mode" in prompts["auto"]
        assert "文档主题" in prompts["document"]
        assert "图片核心内容" in prompts["general"]

    def test_bytes_to_data_uri_uses_filename_suffix(self):
        core = self._load_core()
        assert core._bytes_to_data_uri(b"\xff\xd8\xff", "photo.jpg").startswith("data:image/jpeg;base64,")

    def test_ensure_rgba_png_passthrough_on_error(self):
        core = self._load_core()
        bad_bytes = b"not an image"
        assert core._ensure_rgba_png(bad_bytes) == bad_bytes


class TestExceptionHandling:
    def test_invalid_base64_returns_501(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": "not-base64!!", "input_format": "base64", "llm_service": VALID_LLM_SERVICE})
        assert result["code"] == 501
        assert "文件下载失败" in result["msg"]

    def test_local_path_not_exist_returns_501(self):
        main = load_operator_main(OPERATOR_DIR)
        missing_path = OPERATOR_DIR / "missing-image.png"
        result = main.run(
            {"file_data": str(missing_path), "input_format": "local_path", "llm_service": VALID_LLM_SERVICE}
        )
        assert result["code"] == 501
        assert "文件下载失败" in result["msg"]

    def test_vl_timeout_returns_504(self):
        import requests

        main = load_operator_main(OPERATOR_DIR)
        with patch("requests.post", side_effect=requests.exceptions.Timeout("timeout")):
            result = main.run({"file_data": _b64_png(), "input_format": "base64", "llm_service": VALID_LLM_SERVICE})
        assert result["code"] == 504
        assert "超时" in result["msg"] or "VL" in result["msg"]

    def test_vl_json_decode_error_returns_504(self):
        main = load_operator_main(OPERATOR_DIR)
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {"choices": [{"message": {"content": "not json"}}]}
        with patch("requests.post", return_value=mock_resp):
            result = main.run({"file_data": _b64_png(), "input_format": "base64", "llm_service": VALID_LLM_SERVICE})
        assert result["code"] == 504


class TestBoundaryCases:
    def test_whitespace_inputs_are_trimmed(self):
        main = load_operator_main(OPERATOR_DIR)
        with patch("requests.post", side_effect=_mock_requests_post(MOCK_VL_BLOCKS_RESULT)):
            result = main.run(
                {
                    "file_data": f"  {_b64_png()}  ",
                    "input_format": "base64",
                    "llm_service": {
                        "base_url": "  https://api.test.com/v1/chat/completions  ",
                        "api_key": "  test_key  ",
                        "model_name": "  test_model  ",
                    },
                }
            )
        assert result["code"] == 200

    def test_default_image_mode_is_auto(self):
        main = load_operator_main(OPERATOR_DIR)
        with patch("requests.post", side_effect=_mock_requests_post(MOCK_GENERAL_RESULT)):
            result = main.run({"file_data": _b64_png(), "input_format": "base64", "llm_service": VALID_LLM_SERVICE})
        assert result["code"] == 200
        assert result["data"]["parse_info"]["detected_mode"] == "general"

    def test_local_path_inside_workspace_accepts_absolute_and_relative_paths(self):
        main = load_operator_main(OPERATOR_DIR)
        tmp_path = OPERATOR_DIR / ".tmp-image-parser-test.png"
        tmp_path.write_bytes(_make_png_bytes())
        try:
            with patch("requests.post", side_effect=_mock_requests_post(MOCK_VL_BLOCKS_RESULT)):
                absolute_result = main.run(
                    {"file_data": str(tmp_path), "input_format": "local_path", "llm_service": VALID_LLM_SERVICE}
                )
                relative_result = main.run(
                    {
                        "file_data": str(tmp_path.relative_to(ROOT_DIR)),
                        "input_format": "local_path",
                        "llm_service": VALID_LLM_SERVICE,
                    }
                )
            assert absolute_result["code"] == 200
            assert relative_result["code"] == 200
        finally:
            if tmp_path.exists():
                tmp_path.unlink()

    def test_storage_service_not_required_for_base64(self):
        main = load_operator_main(OPERATOR_DIR)
        with patch("requests.post", side_effect=_mock_requests_post(MOCK_VL_BLOCKS_RESULT)):
            result = main.run({"file_data": _b64_png(), "input_format": "base64", "llm_service": VALID_LLM_SERVICE})
        assert result["code"] == 200


class TestResponseConstants:
    def test_response_code_constants(self):
        response = _load_module("response_test", "response.py")
        assert response.ResponseCode.SUCCESS == 200
        assert response.ResponseCode.PARAM_FAIL == 400
        assert response.ResponseCode.FILE_DOWNLOAD_ERROR == 501
        assert response.ResponseCode.LLM_SERVICE_ERROR == 504

    def test_resmsg_data_property(self):
        response = _load_module("response_test_data", "response.py")
        resp = response.ResMsg(data={"key": "val"}, code=200, msg="ok")
        assert resp.data == {"code": 200, "msg": "ok", "data": {"key": "val"}}


class TestStorageService:
    def _load_storage(self):
        return _load_module(f"storage_service_test_{id(self)}", "storage_service.py")

    def test_download_file_base64(self):
        storage = self._load_storage()
        raw = _make_png_bytes()
        b64 = base64.b64encode(raw).decode("ascii")
        assert storage.download_file(b64, "base64") == raw

    def test_validate_public_url_accepts_public_https(self):
        storage = self._load_storage()
        assert storage.validate_public_url("https://8.8.8.8/a.png") == "https://8.8.8.8/a.png"

    def test_validate_public_url_rejects_private_hosts_and_credentials(self):
        storage = self._load_storage()
        with pytest.raises(storage.StorageServiceError, match="受限地址"):
            storage.validate_public_url("http://192.168.1.10/a.png")
        with pytest.raises(storage.StorageServiceError, match="用户名或密码"):
            storage.validate_public_url("https://user:pass@example.com/a.png")

    def test_download_from_url_rejects_redirect_to_private_host(self):
        storage = self._load_storage()
        redirect_response = MagicMock()
        redirect_response.is_redirect = True
        redirect_response.is_permanent_redirect = False
        redirect_response.headers = {"Location": "http://127.0.0.1/secret.png"}

        with patch("requests.get", return_value=redirect_response):
            with pytest.raises(storage.StorageServiceError, match="受限地址"):
                storage.download_file("https://8.8.8.8/a.png", "url")

    def test_validate_local_path_blocks_outside_workspace(self):
        storage = self._load_storage()
        outside_path = ROOT_DIR.parent / "outside.txt"
        with pytest.raises(storage.StorageServiceError, match="工作区"):
            storage.validate_local_path(str(outside_path))

    def test_validate_local_path_rejects_directory(self):
        storage = self._load_storage()
        with pytest.raises(storage.StorageServiceError, match="指向文件"):
            storage.validate_local_path(str(OPERATOR_DIR))

    def test_download_file_invalid_format_raises(self):
        storage = self._load_storage()
        with pytest.raises(storage.StorageServiceError, match="不支持的 input_format"):
            storage.download_file("x", "ftp")
