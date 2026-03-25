"""text_polisher automated tests.

Design doc: 文本润色算子设计文档路径（替换为实际路径）
Run: uv run pytest operators_test/text_polisher_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

# 复用项目通用工具函数（和参考算子测试一致）
from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids

# 定位算子目录
ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("text_polisher_1_0_0", ROOT_DIR)

# 真实的 LLM 服务配置（硅基流动 API）
REAL_LLM_SERVICE = {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
    "model_name": "Qwen/Qwen3-14B",
}


# -------------------------- 1. 参数校验 --------------------------
def test_param_empty_content_returns_400():
    """输入文本 content 为空，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": ""}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "content" in result["msg"] or "非空字符串" in result["msg"]


def test_param_whitespace_only_content_returns_400():
    """message content 仅包含空格，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "   \n\t   "}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "content" in result["msg"].lower() and "非空" in result["msg"]


def test_param_missing_base_url_returns_400():
    """缺少 llm_service.base_url 配置，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "这个方案还行，就是有些细节没讲清楚"}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": {
            "api_key": REAL_LLM_SERVICE["api_key"],
            "model_name": REAL_LLM_SERVICE["model_name"]
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "base_url" in result["msg"].lower()


def test_param_empty_base_url_returns_400():
    """base_url 为空字符串，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "这个方案还行，就是有些细节没讲清楚"}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": {
            "base_url": "",
            "api_key": REAL_LLM_SERVICE["api_key"],
            "model_name": REAL_LLM_SERVICE["model_name"]
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "base_url" in result["msg"].lower()


def test_param_empty_api_key_returns_400():
    """api_key 为空，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "这个方案还行，就是有些细节没讲清楚"}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": {
            "base_url": REAL_LLM_SERVICE["base_url"],
            "api_key": "",
            "model_name": REAL_LLM_SERVICE["model_name"]
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "api_key" in result["msg"].lower()


def test_param_empty_model_name_returns_400():
    """model_name 为空，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "这个方案还行，就是有些细节没讲清楚"}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": {
            "base_url": REAL_LLM_SERVICE["base_url"],
            "api_key": REAL_LLM_SERVICE["api_key"],
            "model_name": ""
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "model_name" in result["msg"].lower()


def test_param_invalid_message_role_returns_400():
    """无效的 message role，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "invalid_role", "content": "这个方案还行"}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "role" in result["msg"].lower() or "system/user/assistant" in result["msg"]


def test_param_messages_not_list_returns_400():
    """messages 参数不是列表类型，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": "not a list",
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "messages" in result["msg"].lower() and "数组" in result["msg"]


def test_param_message_item_not_dict_returns_400():
    """messages 中的元素不是字典类型，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": ["not a dict"],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "messages" in result["msg"].lower() and "对象" in result["msg"]


def test_param_message_missing_role_returns_400():
    """message 缺少 role 字段，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"content": "这个方案还行"}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "role" in result["msg"] or "content" in result["msg"]


def test_param_message_missing_content_returns_400():
    """message 缺少 content 字段，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user"}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "role" in result["msg"] or "content" in result["msg"]


def test_param_polish_prompt_not_string_returns_400():
    """polish_prompt 参数不是字符串类型，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "这个方案还行"}],
        "polish_prompt": 123,  # 非字符串类型
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "polish_prompt" in result["msg"]


def test_param_llm_service_not_dict_returns_400():
    """llm_service 参数不是字典类型，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "这个方案还行"}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": "not a dict"
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "llm_service" in result["msg"] and "对象" in result["msg"]


# -------------------------- 2. 核心业务逻辑 --------------------------
def test_business_polish_informal_to_formal():
    """核心规则：将口语化表达润色为正式商务风格"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "这个方案还行，就是有些细节没讲清楚，还需要再改改。"}],
        "polish_prompt": "你是一个专业的文本润色助手。请将输入的文本润色得更加正式、商务，适合用于公司内部的工作汇报，不改变原意直接输出结果。",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    polished_text = result["data"]["polished_text"]
    # 验证润色结果：应更加正式
    assert len(polished_text) > 0
    # 检查口语化词汇是否被替换（"还行"可能变为"具备可行性"等）
    assert ("方案" in polished_text or "项目" in polished_text)


def test_business_default_prompt():
    """核心规则：使用默认提示词也能正确润色"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "产品贼好用，用着特顺手。"}],
        "polish_prompt": "",  # 空提示词，使用默认
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    polished_text = result["data"]["polished_text"]
    assert isinstance(polished_text, str)
    assert len(polished_text) > 0  # 输出非空


def test_business_with_history_messages():
    """核心规则：带历史会话上下文的润色"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [
            {"role": "user", "content": "帮我把这段工作反馈写得更正式、商务一点。"},
            {"role": "assistant", "content": "没问题，请发送您需要润色的文本内容。"},
            {"role": "user", "content": "这个方案总体还不错，但有些地方还需要再完善一下。"}
        ],
        "polish_prompt": "你是一个专业的文本润色助手。请将输入的文本润色得更加正式、商务，适合用于公司内部的工作汇报，不改变原意直接输出结果。",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    polished_text = result["data"]["polished_text"]
    assert len(polished_text) > 0
    # 验证润色效果
    assert ("方案" in polished_text or "项目" in polished_text)


def test_business_custom_prompt_specific_style():
    """核心规则：使用自定义提示词进行特定风格润色"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "我们决定明天开会讨论这个问题。"}],
        "polish_prompt": "你是一个专业的行政秘书。请将输入的文本改写为正式的会议纪要风格，使用规范的书面用语。",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    polished_text = result["data"]["polished_text"]
    assert len(polished_text) > 0
    # 验证正式风格
    assert ("会议" in polished_text or "讨论" in polished_text)


def test_business_preserve_original_meaning():
    """核心规则：润色时保持原意，不改变核心信息"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "该项目预算为100万元，预计完成时间为3个月。"}],
        "polish_prompt": "请将文本润色得更加正式，但不要改变任何数字、时间等关键信息。",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    polished_text = result["data"]["polished_text"]
    assert len(polished_text) > 0
    # 验证关键信息被保留
    assert ("100" in polished_text or "一百" in polished_text)
    assert ("3" in polished_text or "三" in polished_text or "三个月" in polished_text)


def test_business_polish_multiple_sentences():
    """核心规则：润色包含多个句子的段落"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "首先我们要分析市场需求，然后制定产品策略，最后实施推广计划。"}],
        "polish_prompt": "请将这段文字润色得更加专业、条理清晰，适合用于商业计划书。",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    polished_text = result["data"]["polished_text"]
    assert len(polished_text) > 0
    # 验证多句结构被保留
    assert ("市场" in polished_text or "产品" in polished_text or "推广" in polished_text)


# -------------------------- 3. 异常处理 --------------------------
def test_exception_llm_service_invalid_url_returns_500():
    """LLM 服务地址无效，返回 500 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "这个方案还行"}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": {
            "base_url": "https://invalid-api.test.com/v1/chat/completions",  # 无效地址
            "api_key": "test_key",
            "model_name": "test_model"
        }
    }
    result = main.run(input_data)
    assert result["code"] == 500
    assert ("业务处理失败" in result["msg"] or "LLM" in result["msg"] or "网络" in result["msg"] or "调用失败" in result["msg"])


def test_exception_llm_service_wrong_api_key_returns_500():
    """LLM 服务 API key 错误，返回 500 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "这个方案还行"}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": {
            "base_url": REAL_LLM_SERVICE["base_url"],
            "api_key": "sk_invalid_key_12345",
            "model_name": REAL_LLM_SERVICE["model_name"]
        }
    }
    result = main.run(input_data)
    assert result["code"] == 500
    assert "业务处理失败" in result["msg"]


# -------------------------- 4. 边界情况 --------------------------
def test_boundary_long_text():
    """边界情况：超长文本润色"""
    main = load_operator_main(OPERATOR_DIR)
    # 构造超长文本（约 500 字）
    long_text = "该项目旨在提升产品的市场竞争力和用户体验。我们将通过优化产品设计、改进功能流程、提升服务质量等方式，实现业务增长目标。" * 5
    input_data = {
        "messages": [{"role": "user", "content": long_text}],
        "polish_prompt": "请将文本润色得更加正式、专业",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    polished_text = result["data"]["polished_text"]
    assert len(polished_text) > 0
    # 验证关键信息被保留
    assert ("产品" in polished_text or "项目" in polished_text)


def test_boundary_only_whitespace_content():
    """边界情况：content 仅包含空格和换行符"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "   \n\n\t   "}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "content" in result["msg"].lower() and "非空" in result["msg"]


def test_boundary_no_messages():
    """边界情况：messages 为空列表（可选参数）"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    # 空消息列表是允许的，但应该返回正常响应
    assert result["code"] in [200, 500]  # 可能成功或业务失败


def test_boundary_special_characters():
    """边界情况：包含特殊字符的文本"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "项目预算为50万元，投资回报率预计达到20%以上！！！"}],
        "polish_prompt": "请将文本润色得更加正式、商务",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    polished_text = result["data"]["polished_text"]
    assert len(polished_text) > 0
    # 特殊字符/数字应被保留或合理处理
    assert ("万元" in polished_text or "50" in polished_text or "%" in polished_text)


def test_boundary_multiline_text():
    """边界情况：多行文本润色"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "第一段：项目背景介绍。\n第二段：实施方案说明。\n第三段：预期成果分析。"}],
        "polish_prompt": "请将每段文字润色得更加正式、专业",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    polished_text = result["data"]["polished_text"]
    assert len(polished_text) > 0


# -------------------------- 5. 输出与文档对齐 --------------------------
def test_output_keys_match_operator_yml():
    """输出字段与算子配置文件（operator.yml）定义的输出参数一致"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "这个方案还行，就是有些细节没讲清楚"}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    # 校验输出字段与算子配置文件定义的输出参数一致
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))


def test_output_standard_format():
    """输出符合标准响应格式（code、msg、data）"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "这个方案还行，就是有些细节没讲清楚"}],
        "polish_prompt": "请将文本润色得更加正式",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    # 校验标准响应格式
    assert_response_shape(result)
