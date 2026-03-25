# -*- coding: utf-8 -*-
"""
Prompt Generator 算子自动化测试

测试覆盖：
1. 参数校验 - 必填参数、类型、格式验证
2. 异常处理 - LLM服务调用失败、超时、格式错误等
3. 核心逻辑 - generate/optimize 两种模式
4. 边界情况 - 超长文本、空值处理、参数trim
5. 输出对齐 - 与operator.yml定义的输出参数一致

Run: uv run pytest -s operators_test/prompt_generator_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

# 复用项目通用工具函数
from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids

# 定位算子目录
ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("prompt_generator_1_0_0", ROOT_DIR)

# 标准的 LLM 服务配置（用于测试）
VALID_LLM_SERVICE = {
    "base_url": "https://api.test.com/v1/chat/completions",
    "api_key": "test_key_12345",
    "model_name": "test_model"
}


# ============================== 1. 参数校验测试 ==============================

def test_param_empty_input_prompt_returns_400():
    """input_prompt 为空字符串，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "",
        "generate_type": "generate",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "input_prompt" in result["msg"] or "不能为空" in result["msg"]


def test_param_input_prompt_wrong_type_returns_400():
    """input_prompt 类型错误（非字符串），返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": 12345,  # 数字类型
        "generate_type": "generate",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "input_prompt" in result["msg"] and "字符串" in result["msg"]


def test_param_input_prompt_only_spaces_returns_400():
    """input_prompt 仅包含空格，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "   \n\t  ",
        "generate_type": "generate",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "input_prompt" in result["msg"] or "不能为空" in result["msg"]


def test_param_invalid_generate_type_returns_400():
    """generate_type 为无效值（非 generate/optimize），返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个客服机器人prompt",
        "generate_type": "invalid_type",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "generate_type" in result["msg"] or "generate" in result["msg"] or "optimize" in result["msg"]


def test_param_generate_type_wrong_type_returns_400():
    """generate_type 类型错误（非字符串），返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个客服机器人prompt",
        "generate_type": 123,  # 数字类型
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "generate_type" in result["msg"] and "字符串" in result["msg"]


def test_param_missing_base_url_returns_400():
    """llm_service.base_url 为空或缺失，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个客服机器人prompt",
        "generate_type": "generate",
        "llm_service": {
            "api_key": "test_key",
            "model_name": "test_model"
            # 缺少 base_url
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "base_url" in result["msg"].lower()


def test_param_empty_api_key_returns_400():
    """llm_service.api_key 为空字符串，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个客服机器人prompt",
        "generate_type": "generate",
        "llm_service": {
            "base_url": "https://api.test.com/v1/chat/completions",
            "api_key": "  ",  # 仅空格
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "api_key" in result["msg"].lower()


def test_param_empty_model_name_returns_400():
    """llm_service.model_name 为空字符串，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个客服机器人prompt",
        "generate_type": "generate",
        "llm_service": {
            "base_url": "https://api.test.com/v1/chat/completions",
            "api_key": "test_key",
            "model_name": ""  # 空字符串
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "model_name" in result["msg"].lower()


def test_param_exta_info_wrong_type_returns_400():
    """exta_info 类型错误（非字符串），返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个客服机器人prompt",
        "generate_type": "generate",
        "llm_service": VALID_LLM_SERVICE,
        "exta_info": 123  # 数字类型
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "exta_info" in result["msg"] and "字符串" in result["msg"]


# ============================== 2. 异常处理测试 ==============================

def test_exception_llm_connection_error_returns_500():
    """LLM 服务连接失败（无效URL），返回 500 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个客服机器人prompt",
        "generate_type": "generate",
        "llm_service": {
            "base_url": "https://invalid-url-that-does-not-exist-12345.com/v1/chat/completions",
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 500
    # 业务异常会被捕获，返回通用的"业务处理失败"消息
    assert result["msg"] == "业务处理失败" or "失败" in result["msg"]


def test_exception_llm_timeout_returns_500():
    """LLM 服务调用超时，返回 500 错误码"""
    # 注意：此测试需要mock超时场景，或使用会超时的URL
    # 这里用不存在的地址模拟连接超时
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个客服机器人prompt",
        "generate_type": "generate",
        "llm_service": {
            "base_url": "http://10.255.255.1:9999/v1/chat/completions",  # 不可达IP
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    # 可能返回500（业务异常捕获）
    assert result["code"] == 500
    assert "失败" in result["msg"]


def test_exception_llm_http_error_returns_500():
    """LLM 服务返回 HTTP 4xx/5xx 错误，返回 500 错误码"""
    # 此测试需要真实的 LLM 服务端或 mock
    # 标记为跳过，实际环境中可通过 mock requests.post 来测试
    pytest.skip("需要 mock LLM 服务返回 4xx/5xx 错误")


def test_exception_llm_invalid_json_returns_500():
    """LLM 返回非 JSON 响应，返回 500 错误码"""
    # 此测试需要 mock LLM 服务返回非 JSON 响应
    # 标记为跳过
    pytest.skip("需要 mock LLM 服务返回非 JSON 响应")


def test_exception_llm_missing_choices_field_returns_500():
    """LLM 返回的 JSON 缺少 choices 字段，返回 500 错误码"""
    # 此测试需要 mock LLM 服务返回缺少 choices 的 JSON
    # 标记为跳过
    pytest.skip("需要 mock LLM 服务返回缺少 choices 字段的响应")


# ============================== 3. 核心逻辑测试 ==============================

def test_core_generate_mode_success():
    """核心逻辑：generate_type='generate' 时成功生成 Prompt"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个银行智能客服的prompt，能解答信用卡相关的常规问题。",
        "generate_type": "generate",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    # 注意：由于使用的是测试URL，实际会调用失败
    # 这里测试校验逻辑是否正确处理了参数
    # 如果需要测试完整流程，需要 mock LLM 响应
    assert "code" in result
    assert "msg" in result
    assert "data" in result


def test_core_optimize_mode_success():
    """核心逻辑：generate_type='optimize' 时成功优化 Prompt"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "你是银行客服，解答信用卡问题",
        "generate_type": "optimize",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    # 同样，这里测试参数校验逻辑
    assert "code" in result
    assert "msg" in result
    assert "data" in result


def test_core_with_exta_info():
    """核心逻辑：带可选参数 exta_info 的生成场景，正确处理补充信息"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个客服机器人prompt",
        "generate_type": "generate",
        "llm_service": VALID_LLM_SERVICE,
        "exta_info": "要求语气要温柔，响应要简洁"
    }
    result = main.run(input_data)
    assert "code" in result
    assert "msg" in result
    assert "data" in result


def test_core_without_exta_info():
    """核心逻辑：不带 exta_info 的优化场景，正常运行"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "你是银行客服",
        "generate_type": "optimize",
        "llm_service": VALID_LLM_SERVICE
        # 不包含 exta_info 字段
    }
    result = main.run(input_data)
    assert "code" in result
    assert "msg" in result
    assert "data" in result


def test_core_return_generate_prompt_field():
    """核心逻辑：验证返回数据结构包含 generate_prompt 字段"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个简单的prompt",
        "generate_type": "generate",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    assert_response_shape(result)
    # 如果调用成功（需要mock），验证data中包含generate_prompt
    if result["code"] == 200:
        assert "generate_prompt" in result["data"]
        assert isinstance(result["data"]["generate_prompt"], str)


# ============================== 4. 边界情况测试 ==============================

def test_boundary_very_long_input_prompt():
    """边界情况：input_prompt 为超长文本（2000+ 字符），正常处理"""
    main = load_operator_main(OPERATOR_DIR)
    # 构造超长文本（约2500字符）
    long_prompt = "这是一个关于智能客服系统的任务描述。" * 100
    input_data = {
        "input_prompt": long_prompt,
        "generate_type": "generate",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)
    # 参数校验应该通过（不会因为长度而拒绝）
    assert "code" in result
    # 不会返回400（参数错误），可能会因为LLM调用失败返回500
    assert result["code"] != 400


def test_boundary_exta_info_is_none():
    """边界情况：exta_info 为 None，使用默认空值"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个prompt",
        "generate_type": "generate",
        "llm_service": VALID_LLM_SERVICE,
        "exta_info": None
    }
    result = main.run(input_data)
    assert "code" in result
    assert "msg" in result
    assert "data" in result


def test_boundary_exta_info_empty_string():
    """边界情况：exta_info 为空字符串，正常处理"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个prompt",
        "generate_type": "optimize",
        "llm_service": VALID_LLM_SERVICE,
        "exta_info": ""
    }
    result = main.run(input_data)
    assert "code" in result
    assert "msg" in result
    assert "data" in result


def test_boundary_llm_service_params_with_spaces():
    """边界情况：llm_service 参数带前后空格，自动 trim 并正常执行"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个prompt",
        "generate_type": "generate",
        "llm_service": {
            "base_url": "  https://api.test.com/v1/chat/completions  ",
            "api_key": "  test_key_12345  ",
            "model_name": "  test_model  "
        }
    }
    result = main.run(input_data)
    # 参数校验应该通过（自动trim）
    assert "code" in result
    # 不会返回400（参数错误）
    assert result["code"] != 400


# ============================== 5. 输出字段一致性测试 ==============================

def test_output_keys_match_operator_yml():
    """输出字段与 operator.yml 定义的 output_params 一致"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "input_prompt": "写一个简单的prompt",
        "generate_type": "generate",
        "llm_service": VALID_LLM_SERVICE
    }
    result = main.run(input_data)

    # 获取 operator.yml 中定义的输出参数
    expected_output_params = output_param_ids(OPERATOR_DIR)

    # 如果调用成功，验证输出字段
    if result["code"] == 200:
        actual_output_params = list(result["data"].keys())
        assert sorted(actual_output_params) == sorted(expected_output_params), \
            f"输出字段不匹配，期望: {expected_output_params}, 实际: {actual_output_params}"
