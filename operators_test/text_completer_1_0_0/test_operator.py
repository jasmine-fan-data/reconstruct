"""text_completer automated tests.

Design doc: 文本补全算子设计文档路径（替换为实际路径）
Run: uv run pytest operators_test/text_completer_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

# 复用项目通用工具函数（和参考算子测试一致）
from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids

# 定位算子目录
ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("text_completer_1_0_0", ROOT_DIR)

# 真实的 LLM 服务配置（硅基流动 API）
REAL_LLM_SERVICE = {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
    "model_name": "Qwen/Qwen3-14B",
}


# -------------------------- 1. 参数校验 --------------------------
def test_param_empty_messages_returns_400():
    """messages 为空列表，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [],
        "complete_prompt": "请补全文本",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "messages" in result["msg"] and "非空" in result["msg"]


def test_param_messages_not_list_returns_400():
    """messages 参数不是列表类型，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": "not a list",
        "complete_prompt": "请补全文本",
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
        "complete_prompt": "请补全文本",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "messages" in result["msg"].lower() and "对象" in result["msg"]


def test_param_message_missing_role_returns_400():
    """message 缺少 role 字段，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"content": "我想查询我的银行"}],
        "complete_prompt": "请补全文本",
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
        "complete_prompt": "请补全文本",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "role" in result["msg"] or "content" in result["msg"]


def test_param_invalid_message_role_returns_400():
    """无效的 message role，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "invalid_role", "content": "我想查询我的银行"}],
        "complete_prompt": "请补全文本",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "role" in result["msg"].lower() or "system/user/assistant" in result["msg"]


def test_param_empty_content_returns_400():
    """message content 为空字符串，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": ""}],
        "complete_prompt": "请补全文本",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "content" in result["msg"].lower() and "非空" in result["msg"]


def test_param_whitespace_only_content_returns_400():
    """message content 仅包含空格，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "   \n\t   "}],
        "complete_prompt": "请补全文本",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "content" in result["msg"].lower() and "非空" in result["msg"]


def test_param_missing_base_url_returns_400():
    """缺少 llm_service.base_url 配置，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "我想查询我的银行"}],
        "complete_prompt": "请补全文本",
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
        "messages": [{"role": "user", "content": "我想查询我的银行"}],
        "complete_prompt": "请补全文本",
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
        "messages": [{"role": "user", "content": "我想查询我的银行"}],
        "complete_prompt": "请补全文本",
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
        "messages": [{"role": "user", "content": "我想查询我的银行"}],
        "complete_prompt": "请补全文本",
        "llm_service": {
            "base_url": REAL_LLM_SERVICE["base_url"],
            "api_key": REAL_LLM_SERVICE["api_key"],
            "model_name": ""
        }
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "model_name" in result["msg"].lower()


def test_param_complete_prompt_not_string_returns_400():
    """complete_prompt 参数不是字符串类型，返回 400 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "我想查询我的银行"}],
        "complete_prompt": 123,  # 非字符串类型
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 400
    assert "complete_prompt" in result["msg"]


# -------------------------- 2. 核心业务逻辑 --------------------------
def test_business_complete_short_query():
    """核心规则：补全简短的用户查询（卡丢了→银行卡丢失了，想补办）"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [
            {"role": "assistant", "content": "您好，这里是智能客服。请问有什么可以帮您？"},
            {"role": "user", "content": "我卡丢了，想补"}
        ],
        "complete_prompt": "你是一个用户意图理解与补全助手。请结合对话上下文，将用户最新输入的简短、口语化或未说完的句子，补全为一个逻辑连贯、意图清晰的完整问题或诉求，直接输出补全后的文本即可。",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    completed_text = result["data"]["completed_text"]
    # 验证补全结果
    assert len(completed_text) > 0
    assert ("卡" in completed_text or "银行卡" in completed_text)
    assert ("补" in completed_text or "补办" in completed_text)


def test_business_default_prompt():
    """核心规则：使用默认提示词也能正确补全"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [
            {"role": "user", "content": "最近汇率"}
        ],
        "complete_prompt": "",  # 空提示词，使用默认
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    completed_text = result["data"]["completed_text"]
    assert isinstance(completed_text, str)
    assert len(completed_text) > 0  # 输出非空


def test_business_with_history_messages():
    """核心规则：带历史会话上下文的补全"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [
            {"role": "user", "content": "你好"},
            {"role": "assistant", "content": "您好！请问有什么可以帮您？"},
            {"role": "user", "content": "想查一下最近的"}
        ],
        "complete_prompt": "你是一个专业的文本补全助手。请根据对话上下文，补全用户未说完的句子。",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    completed_text = result["data"]["completed_text"]
    assert len(completed_text) > 0
    # 验证补全后的文本完整度
    assert ("查" in completed_text or "查询" in completed_text)


def test_business_custom_prompt():
    """核心规则：使用自定义提示词进行特定类型补全"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [
            {"role": "user", "content": "明天的会议"}
        ],
        "complete_prompt": "你是一个专业的秘书助手。请将用户简短的输入补全为正式、完整的会议查询请求，例如补全为'我想查询明天的会议安排'。",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    completed_text = result["data"]["completed_text"]
    assert len(completed_text) > 0
    # 验证补全后的文本包含正式表达
    assert ("会议" in completed_text)
    assert len(completed_text) > len("明天的会议")  # 补全后应该更长


def test_business_complete_informal_query():
    """核心规则：将口语化表达补全为完整的正式表达"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [
            {"role": "user", "content": "那个，我昨天买的"}
        ],
        "complete_prompt": "你是一个专业的客服助手。请将用户的口语化、片段化表达补全为完整、正式的诉求。",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    completed_text = result["data"]["completed_text"]
    assert len(completed_text) > 0
    # 验证补全后的文本逻辑连贯
    assert ("买" in completed_text or "订单" in completed_text or "购买" in completed_text)


def test_business_multiround_conversation():
    """核心规则：多轮对话场景的补全（基于上下文）"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [
            {"role": "user", "content": "我想办信用卡"},
            {"role": "assistant", "content": "好的，请问您想办理哪种信用卡？我们有多款信用卡可供选择。"},
            {"role": "user", "content": "有没有适合"}
        ],
        "complete_prompt": "你是一个专业的客服助手。请根据对话上下文，补全用户的未完成的句子。",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    completed_text = result["data"]["completed_text"]
    assert len(completed_text) > 0
    # 验证补全结果结合了上下文（信用卡）
    assert ("信用卡" in completed_text or "适合" in completed_text)


# -------------------------- 3. 异常处理 --------------------------
def test_exception_llm_service_invalid_url_returns_500():
    """LLM 服务地址无效，返回 500 错误码"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "我卡丢了"}],
        "complete_prompt": "请补全文本",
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
        "messages": [{"role": "user", "content": "我卡丢了"}],
        "complete_prompt": "请补全文本",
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
    """边界情况：超长文本补全"""
    main = load_operator_main(OPERATOR_DIR)
    # 构造超长文本（约 500 字）
    long_text = "我想查询我的银行账户余额，以及最近的交易记录，包括转账、消费、存款等详细信息。" * 10
    input_data = {
        "messages": [{"role": "user", "content": long_text}],
        "complete_prompt": "请补全并优化文本",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    completed_text = result["data"]["completed_text"]
    assert len(completed_text) > 0
    # 验证超长文本被正确处理
    assert ("银行" in completed_text or "账户" in completed_text)


def test_boundary_special_characters():
    """边界情况：包含特殊字符的文本"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "价格是100元，折扣20%，最终价格80元！！！"}],
        "complete_prompt": "请补全文本",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    completed_text = result["data"]["completed_text"]
    assert len(completed_text) > 0
    # 特殊字符应被保留或合理处理
    assert ("元" in completed_text or "100" in completed_text)


def test_boundary_multiline_text():
    """边界情况：多行文本补全"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "我想查询\n我的银行\n账户余额"}],
        "complete_prompt": "请补全并优化文本",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    completed_text = result["data"]["completed_text"]
    assert len(completed_text) > 0


def test_boundary_empty_complete_prompt():
    """边界情况：complete_prompt 为空，应使用默认值"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "最近的"}],
        "complete_prompt": "",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    completed_text = result["data"]["completed_text"]
    assert len(completed_text) > 0


def test_boundary_only_last_message_completion():
    """边界情况：仅补全最后一条消息（多轮对话中）"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [
            {"role": "assistant", "content": "您好！"},
            {"role": "user", "content": "您好，我想"}
        ],
        "complete_prompt": "请补全用户最后一条消息",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    assert result["code"] == 200
    completed_text = result["data"]["completed_text"]
    assert len(completed_text) > 0
    # 验证输出比输入更长（表示进行了补全）
    assert len(completed_text) >= len("您好，我想")


# -------------------------- 5. 输出与文档对齐 --------------------------
def test_output_keys_match_operator_yml():
    """输出字段与算子配置文件（operator.yml）定义的输出参数一致"""
    main = load_operator_main(OPERATOR_DIR)
    input_data = {
        "messages": [{"role": "user", "content": "我卡丢了"}],
        "complete_prompt": "请补全文本",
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
        "messages": [{"role": "user", "content": "我卡丢了"}],
        "complete_prompt": "请补全文本",
        "llm_service": REAL_LLM_SERVICE
    }
    result = main.run(input_data)
    # 校验标准响应格式
    assert_response_shape(result)
