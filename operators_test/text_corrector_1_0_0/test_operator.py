"""text_corrector automated tests.

Design doc: 文本纠错算子设计文档路径（替换为实际路径）
Run: uv run pytest operators_test/text_corrector_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

# 复用项目通用工具函数（和参考算子测试一致）
from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids

# 定位算子目录
ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("text_corrector_1_0_0", ROOT_DIR)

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
        "correct_prompt": "仅修正错别字",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "content" in result["msg"] or "非空字符串" in result["msg"]


def test_param_missing_base_url_returns_400():
    """缺少 llm_service.base_url 配置，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "今天打蓝球把"}],
        "correct_prompt": "仅修正错别字",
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
        "messages": [{"role": "user", "content": "今天打蓝球把"}],
        "correct_prompt": "仅修正错别字",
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
        "messages": [{"role": "user", "content": "今天打蓝球把"}],
        "correct_prompt": "仅修正错别字",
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
        "messages": [{"role": "user", "content": "今天打蓝球把"}],
        "correct_prompt": "仅修正错别字",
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
        "messages": [{"role": "invalid_role", "content": "今天打蓝球把"}],
        "correct_prompt": "仅修正错别字",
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
        "correct_prompt": "仅修正错别字",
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
        "correct_prompt": "仅修正错别字",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "messages" in result["msg"].lower() and "对象" in result["msg"]


def test_param_correct_prompt_not_string_returns_400():
    """correct_prompt 参数不是字符串类型，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "今天打蓝球把"}],
        "correct_prompt": 123,  # 非字符串类型
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "correct_prompt" in result["msg"]


# -------------------------- 2. 核心业务逻辑 --------------------------
def test_business_correct_typo():
    """核心规则：正确修正常见错别字（蓝球→篮球，把→吧）"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "今天打蓝球把"}],
        "correct_prompt": "仅修正错别字，不修改语义",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    corrected_text = result["data"]["corrected_text"]
    # 校验错别字修正结果
    assert "篮球" in corrected_text
    assert "吧" in corrected_text
    assert "蓝球" not in corrected_text
    assert "把" not in corrected_text or "吧" in corrected_text  # 修正后应包含"吧"


def test_business_default_prompt():
    """核心规则：使用默认提示词也能正确纠错"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "我昨天去公园玩，看到了很多花，非常漂亮"}],
        "correct_prompt": "",  # 空提示词，使用默认
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    assert isinstance(result["data"]["corrected_text"], str)
    assert len(result["data"]["corrected_text"]) > 0  # 输出非空


def test_business_with_history_messages():
    """核心规则：带历史会话上下文的纠错"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [
            {"role": "user", "content": "帮我修改一下这句话里面的错别字。"},
            {"role": "assistant", "content": "好的，请发送您需要纠错的文本。"},
            {"role": "user", "content": "今天的天气真的很不错，我们去打蓝球把。"}
        ],
        "correct_prompt": "你是一个专业的文本纠错助手。请检查输入文本中的错别字、语法错误和标点问题。",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    corrected_text = result["data"]["corrected_text"]
    assert len(corrected_text) > 0
    # 验证纠错效果
    assert ("篮球" in corrected_text or "打球" in corrected_text)


def test_business_multiple_error_types():
    """核心规则：纠正多种类型错误（错别字+标点+语法）"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "我昨天去商店买苹果，，但是商店关门了。"}],
        "correct_prompt": "修正错别字、标点符号和语法问题，保持原意",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    corrected_text = result["data"]["corrected_text"]
    assert len(corrected_text) > 0
    # 双逗号应被修正
    assert ",," not in corrected_text
    # 检查是否保留了原意
    assert "商店" in corrected_text
    assert "苹果" in corrected_text


def test_business_custom_prompt():
    """核心规则：使用自定义提示词进行特定类型纠错"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "这个产品贼好用，用着特顺手，性价比贼高"}],
        "correct_prompt": "将口语化表达转换为正式书面语，修正错别字和不规范的用词",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    corrected_text = result["data"]["corrected_text"]
    assert len(corrected_text) > 0
    # 验证口语化词汇被转换
    assert ("非常" in corrected_text or "很" in corrected_text or "特别" in corrected_text)


def test_business_correct_text_unchanged():
    """核心规则：输入文本完全正确时，输出应保持原样或最小改动"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "今天天气很好，我们去公园玩吧。"}],
        "correct_prompt": "仅修正明显的错别字和语法错误",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    corrected_text = result["data"]["corrected_text"]
    assert len(corrected_text) > 0
    # 核心语义应保持一致
    assert "天气" in corrected_text and "公园" in corrected_text


# -------------------------- 3. 异常处理 --------------------------
def test_exception_llm_service_invalid_url_returns_500():
    """LLM 服务地址无效，返回 500 错误码"""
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
    assert result["code"] == 500
    assert ("业务处理失败" in result["msg"] or "LLM" in result["msg"] or "网络" in result["msg"] or "调用失败" in result["msg"])


def test_exception_llm_service_wrong_api_key_returns_500():
    """LLM 服务 API key 错误，返回 500 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "今天打蓝球把"}],
        "correct_prompt": "仅修正错别字",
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
    """边界情况：超长文本纠错"""
    main = load_operator_main(OPERATOR_DIR)
    # 构造超长文本（约 500 字）
    long_text = "我今天早上去上学，走在路_上，看到了一只小乌，它的羽毛是黑色的，嘴巴是黄色的，非常可爱。" * 10
    input_data = {
        "messages": [{"role": "user", "content": long_text}],
        "correct_prompt": "修正错别字、优化语句，保持原意",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    corrected_text = result["data"]["corrected_text"]
    assert len(corrected_text) > 0
    # 验证错别字被修正
    assert "路上" in corrected_text or "小鸟" in corrected_text


def test_boundary_only_whitespace_content():
    """边界情况：content 仅包含空格和换行符"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "   \n\n\t   "}],
        "correct_prompt": "修正错别字",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "content" in result["msg"].lower() and "非空" in result["msg"]


def test_boundary_no_messages():
    """边界情况：messages 为空列表"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [],
        "correct_prompt": "修正错别字",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    # 空消息列表是允许的，但应该返回正常响应
    assert result["code"] in [200, 500]  # 可能成功或业务失败


def test_boundary_special_characters():
    """边界情况：包含特殊字符的文本"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "价格是100元，折扣20%，最终价格80元！！！"}],
        "correct_prompt": "修正错别字和标点符号",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    corrected_text = result["data"]["corrected_text"]
    assert len(corrected_text) > 0
    # 特殊字符应被保留
    assert ("元" in corrected_text or "100" in corrected_text)


def test_boundary_multiline_text():
    """边界情况：多行文本纠错"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "第一行有错别字。\n第二行也有错误。\n第三行是正确的。"}],
        "correct_prompt": "修正每一行的错别字和语法错误",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    corrected_text = result["data"]["corrected_text"]
    assert len(corrected_text) > 0


# -------------------------- 5. 输出与文档对齐 --------------------------
def test_output_keys_match_operator_yml():
    """输出字段与算子配置文件（operator.yml）定义的输出参数一致"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "今天打蓝球把"}],
        "correct_prompt": "仅修正错别字",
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
        "messages": [{"role": "user", "content": "今天打蓝球把"}],
        "correct_prompt": "仅修正错别字",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    # 校验标准响应格式
    assert_response_shape(result)
