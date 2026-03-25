"""text_polisher automated tests.

Design doc: 文本润色算子设计文档路径（替换为实际路径）
Run: uv run pytest operators_test/text_polisher_v1/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

# 复用项目通用工具函数（和参考算子测试一致）
from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids

# 定位算子目录
ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("text_polisher_1_0_0", ROOT_DIR)


# -------------------------- 1. 参数校验 --------------------------
def test_param_empty_text_returns_400():
    """输入文本为空，返回400错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": ""}],
        "polish_prompt": "润色为正式书面语",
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
        "messages": [{"role": "user", "content": "今天出去玩，玩的很开心"}],
        "polish_prompt": "润色为正式书面语",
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
        "messages": [{"role": "user", "content": "今天出去玩，玩的很开心"}],
        "polish_prompt": "润色为正式书面语",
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
def test_business_basic_polish():
    """核心规则：基础润色（语句通顺+用词规范）"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "今天出去玩，玩的很开心"}],
        "polish_prompt": "润色为流畅的书面语，保留原意",
        "llm_service": {
            "base_url": "https://api.test.com/v1/chat/completions",
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 200
    polished_text = result["data"]["polished_text"]
    # 校验润色结果（核心业务规则）
    assert "玩得" in polished_text  # 修正“的/得”误用
    assert "今天外出游玩" in polished_text or "今日出行游玩" in polished_text  # 语句更规范
    assert "玩的很开心" not in polished_text  # 原不规范表达被修正


def test_business_default_prompt():
    """核心规则：使用默认提示词也能正确润色"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "我昨天去公园，看到很多花，很漂亮"}],
        "polish_prompt": "",  # 空提示词，使用默认
        "llm_service": {
            "base_url": "https://api.test.com/v1/chat/completions",
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 200
    assert isinstance(result["data"]["polished_text"], str)
    assert len(result["data"]["polished_text"]) > 0  # 输出非空
    assert polished_text != "我昨天去公园，看到很多花，很漂亮"  # 确有润色效果


def test_business_different_style_polish():
    """核心规则：支持不同风格润色（口语化→正式）"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "这产品贼好用，用着特顺手，性价比贼高"}],
        "polish_prompt": "润色为正式商务表达，保留核心卖点",
        "llm_service": {
            "base_url": "https://api.test.com/v1/chat/completions",
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 200
    polished_text = result["data"]["polished_text"]
    # 校验风格转换
    assert "非常实用" in polished_text or "使用便捷" in polished_text
    assert "性价比高" in polished_text or "性价比优异" in polished_text
    assert "贼好用" not in polished_text
    assert "特顺手" not in polished_text


def test_business_long_text():
    """核心规则：超长文本润色后格式正常、语义完整"""
    main = load_operator_main(OPERATOR_DIR)
    # 构造超长文本（模拟500字）
    long_text = "我今天早上去上班，走在路_上，看到了很多人，大家都急急忙忙的，赶时间上班。" * 10
    input_data = {
        "messages": [{"role": "user", "content": long_text}],
        "polish_prompt": "润色语句、修正格式错误，保持原意和段落结构",
        "llm_service": {
            "base_url": "https://api.test.com/v1/chat/completions",
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 200
    assert len(result["data"]["polished_text"]) > 0
    assert "路上" in result["data"]["polished_text"]  # 修正格式错误
    assert "急急忙忙地" in result["data"]["polished_text"]  # 修正“的/地”误用
    assert "\n" not in result["data"]["polished_text"] or long_text.count("\n") == result["data"]["polished_text"].count("\n")  # 保留段落结构


# -------------------------- 3. 异常处理 --------------------------
def test_exception_llm_service_error_returns_500():
    """LLM服务调用失败，返回500错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "今天出去玩，玩的很开心"}],
        "polish_prompt": "润色为正式书面语",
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
        "messages": [{"role": "user", "content": "今天出去玩，玩的很开心"}],
        "polish_prompt": "润色为正式书面语",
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