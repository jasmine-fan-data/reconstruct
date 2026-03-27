"""base_llm_caller automated tests.

Design doc: 大模型服务调用算子算子设计文档路径（替换为实际路径）
Run: uv run pytest operators_test/base_llm_caller_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

# 复用项目通用工具函数（和参考算子测试一致）
from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids

# 定位算子目录
ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("base_llm_caller_1_0_0", ROOT_DIR)


# -------------------------- 1. 参数校验 --------------------------
def test_messages_missing_returns_400():
    """输入文本为空，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "system_prompt": "你是一位耐心且专业的AI导师，用通俗易懂的语言解释复杂概念。"
    }
    result = main.run(input_data)
    assert result["code"] == 400  # 参数错误返回400
    assert "messages" in result["msg"].lower()


def test_llm_service_without_base_url_returns_400():
    """缺少llm_service.base_url配置，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "什么是机器学习？"}],
        "llm_service": {
            "base_url": "",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "system_prompt": "你是一位耐心且专业的AI导师，用通俗易懂的语言解释复杂概念。"
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "base_url" in result["msg"].lower()


def test_llm_service_without_api_key_returns_400():
    """api_key为空，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "什么是机器学习？"}],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "",
            "model_name": "Qwen/Qwen3-14B"
        },
        "system_prompt": "你是一位耐心且专业的AI导师，用通俗易懂的语言解释复杂概念。"
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "api_key" in result["msg"].lower()


def test_llm_infer_param_invalid_returns_400():
    """模型推理参数无效，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "什么是机器学习？"}],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "system_prompt": "你是一位耐心且专业的AI导师，用通俗易懂的语言解释复杂概念。",
        "params": {
            "temperature": 0.7,
            "top_p": 2,
            "top_k": 50,
            "max_tokens": 1024,
            "frequency_penalty": 0,
            "presence_penalty" : 0
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "top_p" in result["msg"].lower()


# -------------------------- 2. 核心业务规则 --------------------------
def test_llm_return_response():
    """模型正常返回结果"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "什么是机器学习？"}],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "system_prompt": "你是一位耐心且专业的AI导师，用通俗易懂的语言解释复杂概念。",
        "params": {
            "temperature": 0.7,
            "top_p": 0.9,
            "top_k": 50,
            "max_tokens": 1024,
            "frequency_penalty": 0,
            "presence_penalty" : 0
        }
    }
    result = main.run(input_data)
    assert result["code"] == 200
    assert "response" in result["data"]


# -------------------------- 3. 异常处理 --------------------------
def test_exception_llm_service_error_returns_500():
    """LLM服务调用失败，返回500错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "什么是机器学习？"}],
        "llm_service": {
            "base_url": "https://invalid-api.test.com/v1/chat/completions",  # 无效地址
            "api_key": "test_key",
            "model_name": "test_model"
        },
        "system_prompt": "你是一位耐心且专业的AI导师，用通俗易懂的语言解释复杂概念。",
        "params": {
            "temperature": 0.7,
            "top_p": 0.9,
            "top_k": 50,
            "max_tokens": 1024,
            "frequency_penalty": 0,
            "presence_penalty" : 0
        }

    }
    result = main.run(input_data)
    assert result["code"] == 500  # 服务异常返回500
    assert "模型服务失败" in result["msg"]


# -------------------------- 4. 输出与文档对齐 --------------------------
def test_output_keys_match_operator_yml():
    """输出字段与算子配置文件（operator.yml）定义的输出参数一致"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "什么是机器学习？"}],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "system_prompt": "你是一位耐心且专业的AI导师，用通俗易懂的语言解释复杂概念。",
        "params": {
            "temperature": 0.7,
            "top_p": 0.9,
            "top_k": 50,
            "max_tokens": 1024,
            "frequency_penalty": 0,
            "presence_penalty" : 0
        }
    }
    result = main.run(input_data)
    assert result["code"] == 200
    # 校验输出字段与算子配置文件定义的输出参数一致
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))