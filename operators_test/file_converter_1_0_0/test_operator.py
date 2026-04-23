"""file_converter_1_0_0 单元测试。

Run: uv run pytest operators_test/file_converter_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import base64
import importlib.util
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

from operators_test.utils import (
    assert_response_shape,
    load_operator_main,
    operator_dir,
    output_param_ids,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("file_converter_1_0_0", ROOT_DIR)


def _storage_inputs(**overrides):
    """构造对象存储输入。"""
    inputs = {
        "file_data": "documents/report.pdf",
        "input_format": "storage",
        "storage_service": {
            "endpoint": "minio.example.com:9000",
            "access_key": "test-access-key",
            "secret_key": "test-secret-key",
            "bucket_name": "test-bucket",
            "secure": False,
        },
    }
    inputs.update(overrides)
    return inputs


def _load_module(module_name: str, file_name: str):
    """Load one module from the operator directory."""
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


class TestParamValidation:
    def test_missing_file_data_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"input_format": "base64"})
        assert result["code"] == 400
        assert "file_data" in result["msg"]

    def test_empty_file_data_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": "   ", "input_format": "base64"})
        assert result["code"] == 400
        assert "file_data" in result["msg"]

    def test_invalid_input_format_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": "SGVsbG8=", "input_format": "ftp"})
        assert result["code"] == 400
        assert "input_format" in result["msg"]

    def test_storage_without_storage_service_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": "test.pdf", "input_format": "storage"})
        assert result["code"] == 400
        assert "storage_service" in result["msg"]

    def test_storage_missing_endpoint_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run(
            {
                "file_data": "test.pdf",
                "input_format": "storage",
                "storage_service": {"access_key": "a", "secret_key": "s", "bucket_name": "b"},
            }
        )
        assert result["code"] == 400
        assert "endpoint" in result["msg"]

    def test_storage_missing_access_key_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run(
            {
                "file_data": "test.pdf",
                "input_format": "storage",
                "storage_service": {"endpoint": "http://x", "secret_key": "s", "bucket_name": "b"},
            }
        )
        assert result["code"] == 400
        assert "access_key" in result["msg"]

    def test_storage_missing_secret_key_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run(
            {
                "file_data": "test.pdf",
                "input_format": "storage",
                "storage_service": {"endpoint": "http://x", "access_key": "a", "bucket_name": "b"},
            }
        )
        assert result["code"] == 400
        assert "secret_key" in result["msg"]

    def test_storage_missing_bucket_name_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run(
            {
                "file_data": "test.pdf",
                "input_format": "storage",
                "storage_service": {"endpoint": "http://x", "access_key": "a", "secret_key": "s"},
            }
        )
        assert result["code"] == 400
        assert "bucket_name" in result["msg"]

    def test_max_file_size_mb_out_of_range_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": "SGVsbG8=", "input_format": "base64", "max_file_size_mb": 0})
        assert result["code"] == 400
        assert "max_file_size_mb" in result["msg"]

    def test_max_file_size_mb_exceeds_upper_bound_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": "SGVsbG8=", "input_format": "base64", "max_file_size_mb": 501})
        assert result["code"] == 400
        assert "max_file_size_mb" in result["msg"]

    def test_url_blocks_private_address_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": "http://127.0.0.1/a.pdf", "input_format": "url"})
        assert result["code"] == 400
        assert "受限地址" in result["msg"]

    def test_url_blocks_disallowed_port_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": "https://8.8.8.8:8443/a.pdf", "input_format": "url"})
        assert result["code"] == 400
        assert "端口" in result["msg"]

    def test_local_path_outside_workspace_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        outside_path = ROOT_DIR.parent / "outside_test_file.txt"
        result = main.run({"file_data": str(outside_path), "input_format": "local_path"})
        assert result["code"] == 400
        assert "工作区" in result["msg"]

    def test_local_path_directory_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": str(OPERATOR_DIR), "input_format": "local_path"})
        assert result["code"] == 400
        assert "文件" in result["msg"]


class TestBase64Conversion:
    def test_base64_roundtrip(self):
        main = load_operator_main(OPERATOR_DIR)
        original = b"Hello World"
        b64_input = base64.b64encode(original).decode("ascii")
        result = main.run({"file_data": b64_input, "input_format": "base64", "file_name": "test.txt"})
        assert result["code"] == 200
        decoded = base64.b64decode(result["data"]["file_data"])
        assert decoded == original

    def test_base64_output_is_standardized(self):
        main = load_operator_main(OPERATOR_DIR)
        original = b"Hello World"
        b64_input = base64.b64encode(original).decode("ascii")
        result = main.run({"file_data": b64_input, "input_format": "base64"})
        assert result["code"] == 200
        output_b64 = result["data"]["file_data"]
        assert "\n" not in output_b64
        assert " " not in output_b64
        assert "\t" not in output_b64

    def test_file_size_matches_decoded_bytes(self):
        main = load_operator_main(OPERATOR_DIR)
        original = b"Hello World"
        b64_input = base64.b64encode(original).decode("ascii")
        result = main.run({"file_data": b64_input, "input_format": "base64"})
        assert result["code"] == 200
        assert result["data"]["file_size"] == len(original)


class TestLocalPathConversion:
    def test_local_file_conversion(self):
        main = load_operator_main(OPERATOR_DIR)
        tmp_path = OPERATOR_DIR / ".tmp-test-file.txt"
        content = b"local file content for testing"
        try:
            tmp_path.write_bytes(content)
            result = main.run({"file_data": str(tmp_path), "input_format": "local_path"})
            assert result["code"] == 200
            assert result["data"]["file_size"] == len(content)
            assert base64.b64decode(result["data"]["file_data"]) == content
        finally:
            if tmp_path.exists():
                tmp_path.unlink()

    def test_local_path_file_name_extraction(self):
        main = load_operator_main(OPERATOR_DIR)
        tmp_path = OPERATOR_DIR / ".tmp-report.pdf"
        content = b"pdf content"
        try:
            tmp_path.write_bytes(content)
            result = main.run(
                {"file_data": str(tmp_path), "input_format": "local_path", "file_name": "report.pdf"}
            )
            assert result["code"] == 200
            assert result["data"]["file_name"] == "report.pdf"
        finally:
            if tmp_path.exists():
                tmp_path.unlink()


class TestUrlConversion:
    def test_url_file_name_extraction(self):
        main = load_operator_main(OPERATOR_DIR)
        mock_resp = MagicMock()
        mock_resp.is_redirect = False
        mock_resp.is_permanent_redirect = False
        mock_resp.raise_for_status.return_value = None
        mock_resp.content = b"url file content"

        with patch("requests.get", return_value=mock_resp):
            result = main.run({"file_data": "https://example.com/docs/report.pdf", "input_format": "url"})
        assert result["code"] == 200
        assert result["data"]["file_name"] == "report.pdf"

    def test_url_download_failure_returns_500(self):
        import requests

        main = load_operator_main(OPERATOR_DIR)
        with patch("requests.get", side_effect=requests.RequestException("connection refused")):
            result = main.run({"file_data": "https://example.com/file.pdf", "input_format": "url"})
        assert result["code"] == 500
        assert "connection refused" in result["msg"]


class TestStorageConversion:
    def test_storage_file_conversion_releases_connection(self):
        main = load_operator_main(OPERATOR_DIR)
        mock_response = MagicMock()
        mock_response.read.return_value = b"storage file content"

        with patch("storage_service.Minio") as mock_minio:
            mock_minio.return_value.get_object.return_value = mock_response
            result = main.run(_storage_inputs())

        assert result["code"] == 200
        assert base64.b64decode(result["data"]["file_data"]) == b"storage file content"
        assert result["data"]["file_name"] == "report.pdf"
        mock_minio.return_value.get_object.assert_called_once_with("test-bucket", "documents/report.pdf")
        mock_response.close.assert_called_once()
        mock_response.release_conn.assert_called_once()

    def test_storage_s3_error_returns_500(self):
        main = load_operator_main(OPERATOR_DIR)

        class FakeS3Error(Exception):
            def __init__(self, code: str, message: str):
                super().__init__(message)
                self.code = code
                self.message = message

        with patch("storage_service.S3Error", FakeS3Error), patch("storage_service.Minio") as mock_minio:
            mock_minio.return_value.get_object.side_effect = FakeS3Error("NoSuchKey", "object missing")
            result = main.run(_storage_inputs())

        assert result["code"] == 500
        assert "NoSuchKey" in result["msg"]
        assert "object missing" in result["msg"]

    def test_storage_generic_error_returns_500(self):
        main = load_operator_main(OPERATOR_DIR)

        mock_response = MagicMock()
        mock_response.read.side_effect = RuntimeError("storage unavailable")

        with patch("storage_service.Minio") as mock_minio:
            mock_minio.return_value.get_object.return_value = mock_response
            result = main.run(_storage_inputs())

        assert result["code"] == 500
        assert "storage unavailable" in result["msg"]
        mock_response.close.assert_called_once()
        mock_response.release_conn.assert_called_once()


class TestSizeLimit:
    def test_file_size_exceeded_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        # 1.1 MB of data, with max_file_size_mb=1
        content = b"A" * (1 * 1024 * 1024 + 100)
        b64_input = base64.b64encode(content).decode("ascii")
        result = main.run({"file_data": b64_input, "input_format": "base64", "max_file_size_mb": 1})
        assert result["code"] == 400
        assert "文件大小" in result["msg"]


class TestOutputStructure:
    def test_output_keys_match_operator_yml(self):
        main = load_operator_main(OPERATOR_DIR)
        b64_input = base64.b64encode(b"test").decode("ascii")
        result = main.run({"file_data": b64_input, "input_format": "base64"})
        assert result["code"] == 200
        assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))

    def test_response_shape(self):
        main = load_operator_main(OPERATOR_DIR)
        b64_input = base64.b64encode(b"test").decode("ascii")
        result = main.run({"file_data": b64_input, "input_format": "base64"})
        assert_response_shape(result)
        assert result["code"] == 200


class TestExceptionHandling:
    def test_invalid_base64_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": "not-valid-base64!!", "input_format": "base64"})
        assert result["code"] == 400
        assert "Base64 解码失败" in result["msg"]

    def test_invalid_base64_characters_returns_400(self):
        main = load_operator_main(OPERATOR_DIR)
        result = main.run({"file_data": "SGVsbG8=@@", "input_format": "base64"})
        assert result["code"] == 400
        assert "Base64 解码失败" in result["msg"]

    def test_unexpected_exception_returns_500(self):
        main = load_operator_main(OPERATOR_DIR)
        with patch.object(main, "_validate_inputs", side_effect=RuntimeError("boom")):
            result = main.run({"file_data": "SGVsbG8=", "input_format": "base64"})
        assert result["code"] == 500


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
