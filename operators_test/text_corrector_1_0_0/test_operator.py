"""text_corrector automated tests.

Design doc: 文本纠错算子设计文档路径（替换为实际路径）
Run: uv run pytest operators_test/text_corrector_v1/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

# 复用项目通用工具函数（和参考算子测试一致）
from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids

# 定位算子目录
ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("text_corrector_1_0_0", ROOT_DIR)


# -------------------------- 1. 参数校验 --------------------------
def test_param_empty_text_returns_400():
    """输入文本为空，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": ""}],
        "correct_prompt": "仅修正错别字",
        "llm_service": {
            "base_url": "https://api.test.com/v1/chat/completions",
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400  # 参数错误返回400
    assert "文本内容不能为空" in result["msg"] or "输入文本" in result["msg"].lower()


def test_param_missing_base_url_returns_400():
    """缺少llm_service.base_url配置，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "今天打蓝球把"}],
        "correct_prompt": "仅修正错别字",
        "llm_service": {
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "base_url" in result["msg"].lower() or "llm服务配置" in result["msg"]


def test_param_empty_api_key_returns_400():
    """api_key为空，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "今天打蓝球把"}],
        "correct_prompt": "仅修正错别字",
        "llm_service": {
            "base_url": "https://api.test.com/v1/chat/completions",
            "api_key": "",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "api_key" in result["msg"].lower() or "鉴权" in result["msg"]


# -------------------------- 2. 核心业务规则 --------------------------
def test_business_correct_typo():
    """核心规则：正确修正常见错别字"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "今天打蓝球把"}],
        "correct_prompt": "仅修正错别字，不修改语义",
        "llm_service": {
            "base_url": "https://api.test.com/v1/chat/completions",
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 200
    corrected_text = result["data"]["corrected_text"]
    # 校验错别字修正结果（核心业务规则）
    assert "篮球" in corrected_text
    assert "吧" in corrected_text
    assert "蓝球" not in corrected_text
    assert "把" not in corrected_text  # 排除原错误字


def test_business_default_prompt():
    """核心规则：使用默认提示词也能正确纠错"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "我昨天去公园玩，看到了很多花，非常漂亮"}],
        "correct_prompt": "",  # 空提示词，使用默认
        "llm_service": {
            "base_url": "https://api.test.com/v1/chat/completions",
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 200
    assert isinstance(result["data"]["corrected_text"], str)
    assert len(result["data"]["corrected_text"]) > 0  # 输出非空


def test_business_long_text():
    """核心规则：超长文本纠错后格式正常、非空"""
    main = load_operator_main(OPERATOR_DIR)
    # 构造超长文本（模拟500字）
    long_text = "我今天早上去上学，走在路_上，看到了一只小乌，它的羽毛是黑色的，嘴巴是黄色的，非常可爱。" * 10
    input_data = {
        "messages": [{"role": "user", "content": long_text}],
        "correct_prompt": "修正错别字、优化语句，保持原意",
        "llm_service": {
            "base_url": "https://api.test.com/v1/chat/completions",
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 200
    assert len(result["data"]["corrected_text"]) > 0
    assert "路上" in result["data"]["corrected_text"]  # 修正下划线错误
    assert "小鸟" in result["data"]["corrected_text"]  # 修正"小乌"错误


# -------------------------- 3. 异常处理 --------------------------
def test_exception_llm_service_error_returns_500():
    """LLM服务调用失败，返回500错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "今天打蓝球把"}],
        "correct_prompt": "仅修正错别字",
        "llm_service": {
            "base_url": "https://invalid-api.test.com/v1/chat/completions",  # 无效地址
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 500  # 服务异常返回500
    assert "LLM服务" in result["msg"] or "调用失败" in result["msg"]


# -------------------------- 4. 输出与文档对齐 --------------------------
def test_output_keys_match_operator_yml():
    """输出字段与算子配置文件（operator.yml）定义的输出参数一致"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "今天打蓝球把"}],
        "correct_prompt": "仅修正错别字",
        "llm_service": {
            "base_url": "https://api.test.com/v1/chat/completions",
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 200
    # 校验输出字段与算子配置文件定义的输出参数一致
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))