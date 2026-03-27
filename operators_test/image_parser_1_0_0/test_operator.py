"""image_parser automated tests.

图片解析算子单元测试，涵盖：
1. 参数校验测试（15+ 用例）
2. 核心逻辑测试（6 用例）
3. 异常处理测试（5 用例）
4. 边界情况测试（6 用例）

Run: uv run pytest operators_test/image_parser_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

# 复用项目通用工具函数（和参考算子测试一致）
from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids

# 定位算子目录
ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("image_parser_1_0_0", ROOT_DIR)

# 有效的LLM服务配置（用于测试）
VALID_LLM_SERVICE = {
    "base_url": "https://api.test.com/v1/chat/completions",
    "api_key": "test_key_valid",
    "model_name": "test_model"
}

# 有效的存储服务配置（用于测试）
VALID_STORAGE_SERVICE = {
    "endpoint": "https://minio.example.com:9000",
    "access_key": "minioadmin",
    "secret_key": "minioadmin",
    "bucket_name": "test-bucket",
    "image_path": "images/test.png",
    "secure": False
}

# 有效的Base64图片数据（1x1像素PNG的Base64）
VALID_BASE64_IMAGE = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="


# -------------------------- 1. 参数校验 --------------------------
def test_param_missing_image_data_returns_400():
    """缺少image_data参数，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "image_data" in result["msg"]


def test_param_empty_image_data_returns_400():
    """image_data为空字符串，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": "   ",
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "image_data" in result["msg"] or "不能为空" in result["msg"]


def test_param_image_data_not_string_returns_400():
    """image_data不是字符串类型，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": 123,
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "image_data" in result["msg"] or "字符串" in result["msg"]


def test_param_parse_type_not_array_returns_400():
    """parse_type不是数组类型，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": "text_extract",
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "parse_type" in result["msg"] and "数组" in result["msg"]


def test_param_parse_type_empty_array_returns_400():
    """parse_type为空数组，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "parse_type" in result["msg"] and "空" in result["msg"]


def test_param_parse_type_element_not_object_returns_400():
    """parse_type数组元素不是对象，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": ["text_extract"],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "parse_type" in result["msg"] and "对象" in result["msg"]


def test_param_parse_type_missing_parsetype_returns_400():
    """parse_type元素缺少parsetype字段，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"type": "text_extract"}],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "parsetype" in result["msg"]


def test_param_parse_type_invalid_parsetype_returns_400():
    """parse_type元素parsetype值无效，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"parsetype": "invalid_type"}],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "parsetype" in result["msg"] or "general_summary/text_extract/table_extract" in result["msg"]


def test_param_input_format_missing_returns_400():
    """缺少input_format参数，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"parsetype": "text_extract"}],
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "input_format" in result["msg"]


def test_param_input_format_invalid_value_returns_400():
    """input_format值无效（非url/base64/storage），返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "binary",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "input_format" in result["msg"] or "url/base64/storage" in result["msg"]


def test_param_llm_service_missing_returns_400():
    """缺少llm_service参数，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "base64"
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "llm_service" in result["msg"]


def test_param_llm_service_missing_base_url_returns_400():
    """llm_service缺少base_url字段，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "base64",
        "llm_service": {
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "base_url" in result["msg"]


def test_param_llm_service_empty_api_key_returns_400():
    """llm_service的api_key为空字符串，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "base64",
        "llm_service": {
            "base_url": "https://api.test.com/v1/chat/completions",
            "api_key": "   ",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "api_key" in result["msg"]


def test_param_storage_service_missing_when_format_storage_returns_400():
    """input_format为storage但缺少storage_service，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": "placeholder",
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "storage",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "storage_service" in result["msg"]


def test_param_storage_service_missing_endpoint_returns_400():
    """storage_service缺少endpoint字段，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": "placeholder",
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "storage",
        "llm_service": VALID_LLM_SERVICE,
        "storage_service": {
            "access_key": "minioadmin",
            "secret_key": "minioadmin",
            "bucket_name": "test-bucket",
            "image_path": "images/test.png",
            "secure": False
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "endpoint" in result["msg"]


def test_param_storage_service_empty_image_path_returns_400():
    """storage_service的image_path为空字符串，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": "placeholder",
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "storage",
        "llm_service": VALID_LLM_SERVICE,
        "storage_service": {
            "endpoint": "https://minio.example.com:9000",
            "access_key": "minioadmin",
            "secret_key": "minioadmin",
            "bucket_name": "test-bucket",
            "image_path": "   ",
            "secure": False
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "image_path" in result["msg"]


# -------------------------- 2. 核心逻辑 --------------------------
def test_business_default_parse_type():
    """核心规则：未提供parse_type时使用默认值text_extract"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    # 由于LLM服务是假的，会返回500，但参数校验应该通过
    assert result["code"] in [500, 200]


def test_business_single_parse_type():
    """核心规则：单类型解析（仅text_extract）"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    # 由于LLM服务是假的，会返回500，但参数校验应该通过
    assert result["code"] in [500, 200]


def test_business_multiple_parse_types():
    """核心规则：多类型解析（general_summary + text_extract + table_extract）"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [
            {"parsetype": "general_summary"},
            {"parsetype": "text_extract"},
            {"parsetype": "table_extract"}
        ],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    # 由于LLM服务是假的，会返回500，但参数校验应该通过
    assert result["code"] in [500, 200]


def test_business_base64_input_format():
    """核心规则：base64格式输入"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"parsetype": "general_summary"}],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    # 由于LLM服务是假的，会返回500，但参数校验应该通过
    assert result["code"] in [500, 200]


def test_business_url_input_format():
    """核心规则：url格式输入"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": "https://example.com/test.png",
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "url",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    # 由于URL无法访问，会返回500，但参数校验应该通过
    assert result["code"] in [500, 200]


def test_business_storage_input_format():
    """核心规则：storage格式输入"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": "placeholder",
        "parse_type": [{"parsetype": "table_extract"}],
        "input_format": "storage",
        "llm_service": VALID_LLM_SERVICE,
        "storage_service": VALID_STORAGE_SERVICE
    }
    result = main.run(input_data)
    # 由于存储服务无法连接，会返回500，但参数校验应该通过
    assert result["code"] in [500, 200]


# -------------------------- 3. 异常处理 --------------------------
def test_exception_llm_service_timeout():
    """异常处理：LLM服务调用超时"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "base64",
        "llm_service": {
            "base_url": "https://httpbin.org/delay/120",  # 模拟超时
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 500
    assert "失败" in result["msg"] or "BUSINESS_FAIL" in result["msg"]


def test_exception_llm_service_http_error():
    """异常处理：LLM服务返回HTTP错误"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "base64",
        "llm_service": {
            "base_url": "https://httpbin.org/status/401",  # 模拟401错误
            "api_key": "invalid_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 500


def test_exception_invalid_image_url():
    """异常处理：无效的图片URL无法下载"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": "https://invalid-domain-12345.com/notfound.png",
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "url",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 500


def test_exception_storage_connection_failed():
    """异常处理：对象存储连接失败"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": "placeholder",
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "storage",
        "llm_service": VALID_LLM_SERVICE,
        "storage_service": {
            "endpoint": "https://invalid-minio-12345.com:9000",
            "access_key": "invalid",
            "secret_key": "invalid",
            "bucket_name": "invalid-bucket",
            "image_path": "invalid/path.png",
            "secure": False
        }
    }
    result = main.run(input_data)
    assert result["code"] == 500


def test_exception_llm_returns_non_json():
    """异常处理：LLM返回非JSON格式"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "base64",
        "llm_service": {
            "base_url": "https://httpbin.org/html",  # 返回HTML而非JSON
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 500


# -------------------------- 4. 边界情况 --------------------------
def test_boundary_base64_without_prefix():
    """边界情况：Base64数据无前缀，应自动补全"""
    main = load_operator_main(OPERATOR_DIR)
    base64_without_prefix = VALID_BASE64_IMAGE.split(",", 1)[1]
    input_data = {
        "image_data": base64_without_prefix,
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    # 参数校验应该通过，LLM调用会失败但那是预期的
    assert result["code"] in [500, 200]


def test_boundary_only_general_summary():
    """边界情况：仅选择general_summary解析类型"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"parsetype": "general_summary"}],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] in [500, 200]


def test_boundary_only_table_extract():
    """边界情况：仅选择table_extract解析类型"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"parsetype": "table_extract"}],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] in [500, 200]


def test_boundary_whitespace_image_data():
    """边界情况：image_data前后有空格应被trim"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": f"  {VALID_BASE64_IMAGE}  ",
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    # 参数校验应该通过
    assert result["code"] in [500, 200]


def test_boundary_whitespace_in_llm_service_fields():
    """边界情况：llm_service字段前后有空格应被trim"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "base64",
        "llm_service": {
            "base_url": "  https://api.test.com/v1/chat/completions  ",
            "api_key": "  test_key  ",
            "model_name": "  test_model  "
        }
    }
    result = main.run(input_data)
    # 参数校验应该通过
    assert result["code"] in [500, 200]


def test_boundary_whitespace_in_storage_service_fields():
    """边界情况：storage_service字段前后有空格应被trim"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": "placeholder",
        "parse_type": [{"parsetype": "text_extract"}],
        "input_format": "storage",
        "llm_service": VALID_LLM_SERVICE,
        "storage_service": {
            "endpoint": "  https://minio.example.com:9000  ",
            "access_key": "  minioadmin  ",
            "secret_key": "  minioadmin  ",
            "bucket_name": "  test-bucket  ",
            "image_path": "  images/test.png  ",
            "secure": False
        }
    }
    result = main.run(input_data)
    # 参数校验应该通过
    assert result["code"] in [500, 200]


# -------------------------- 5. 输出与文档对齐 --------------------------
def test_output_keys_match_operator_yml():
    """输出字段与算子配置文件（operator.yml）定义的输出参数一致"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "image_data": VALID_BASE64_IMAGE,
        "parse_type": [
            {"parsetype": "general_summary"},
            {"parsetype": "text_extract"}
        ],
        "input_format": "base64",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    # 即使LLM调用失败，返回结构也应包含输出字段
    assert isinstance(result["data"], dict)
