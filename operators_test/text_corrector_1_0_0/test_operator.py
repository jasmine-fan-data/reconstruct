"""text_corrector_1_0_0 单元测试（Mock LLM，不发起网络请求）。

Run: uv run pytest operators_test/text_corrector_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids

ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("text_corrector_1_0_0", ROOT_DIR)


def _base_inputs() -> dict:
    """返回基础合法的输入参数"""
    return {
        "messages": [
            {"role": "user", "content": "帮我修改一下这句话里面的错别字。"},
            {"role": "assistant", "content": "好的，请发送您需要纠错的文本。"},
            {"role": "user", "content": "今天的天气真的很不错，我们去打蓝球把。"}
        ],
        "correct_prompt": "你是一个专业的文本纠错助手。请检查输入文本中的错别字、语法错误和标点问题，并直接输出纠错后的文本，不需要任何解释。",
        "llm_service": {
            "base_url": "http://localhost/v1/chat/completions",
            "api_key": "test-key",
            "model_name": "test-model",
        },
    }


@pytest.fixture
def main_mod():
    return load_operator_main(OPERATOR_DIR)


# =========================== 1. 参数校验测试 ===========================

def test_messages_none_accepted(main_mod, monkeypatch):
    """messages为None时，算子接受并视为无历史消息"""
    def fake_call(**kwargs):
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["messages"] = None
    r = main_mod.run(inp)

    # messages为None是有效的，表示没有历史消息
    assert r["code"] == 200


def test_messages_not_list_returns_400(main_mod):
    """messages不是数组类型，返回400错误码"""
    inp = _base_inputs()
    inp["messages"] = "not a list"
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "messages" in r["msg"] or "数组" in r["msg"]


def test_messages_empty_list_accepted(main_mod, monkeypatch):
    """messages为空数组时，算子接受并视为无历史消息"""
    def fake_call(**kwargs):
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["messages"] = []
    r = main_mod.run(inp)

    # messages为空数组是有效的，表示没有历史消息
    assert r["code"] == 200


def test_message_item_not_dict_returns_400(main_mod):
    """messages中的项不是对象，返回400错误码"""
    inp = _base_inputs()
    inp["messages"] = ["string item"]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "messages" in r["msg"]


def test_message_missing_role_returns_400(main_mod):
    """消息缺失role字段，返回400错误码"""
    inp = _base_inputs()
    inp["messages"] = [{"content": "only content"}]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "role" in r["msg"]


def test_message_missing_content_returns_400(main_mod):
    """消息缺失content字段，返回400错误码"""
    inp = _base_inputs()
    inp["messages"] = [{"role": "user"}]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "content" in r["msg"]


def test_message_missing_both_role_and_content_returns_400(main_mod):
    """消息同时缺失role和content字段，返回400错误码"""
    inp = _base_inputs()
    inp["messages"] = [{}]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "role" in r["msg"] or "content" in r["msg"]


def test_message_invalid_role_returns_400(main_mod):
    """role不在允许范围（system/user/assistant），返回400错误码"""
    inp = _base_inputs()
    inp["messages"] = [{"role": "tool", "content": "hello"}]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "system/user/assistant" in r["msg"] or "role" in r["msg"]


def test_message_empty_content_returns_400(main_mod):
    """消息content为空字符串，返回400错误码"""
    inp = _base_inputs()
    inp["messages"] = [{"role": "user", "content": ""}]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "content" in r["msg"]


def test_message_whitespace_content_returns_400(main_mod):
    """消息content为纯空格，返回400错误码"""
    inp = _base_inputs()
    inp["messages"] = [{"role": "user", "content": "   "}]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "content" in r["msg"]


def test_message_content_whitespace_trimmed(main_mod, monkeypatch):
    """测试消息content的前后空格被正确trim"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "user", "content": "  测试消息内容  "}
    ]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["messages"][0]["content"] == "测试消息内容"


def test_llm_service_missing_returns_400(main_mod):
    """缺失llm_service参数，返回400错误码"""
    inp = _base_inputs()
    del inp["llm_service"]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "llm_service" in r["msg"]


def test_llm_service_not_dict_returns_400(main_mod):
    """llm_service不是对象类型，返回400错误码"""
    inp = _base_inputs()
    inp["llm_service"] = "not a dict"
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "llm_service" in r["msg"]


def test_llm_service_empty_base_url_returns_400(main_mod):
    """llm_service.base_url为空，返回400错误码"""
    inp = _base_inputs()
    inp["llm_service"]["base_url"] = ""
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "base_url" in r["msg"]


def test_llm_service_whitespace_base_url_returns_400(main_mod):
    """llm_service.base_url为纯空格，返回400错误码"""
    inp = _base_inputs()
    inp["llm_service"]["base_url"] = "   "
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "base_url" in r["msg"]


def test_llm_service_empty_api_key_returns_400(main_mod):
    """llm_service.api_key为空，返回400错误码"""
    inp = _base_inputs()
    inp["llm_service"]["api_key"] = ""
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "api_key" in r["msg"]


def test_llm_service_empty_model_name_returns_400(main_mod):
    """llm_service.model_name为空，返回400错误码"""
    inp = _base_inputs()
    inp["llm_service"]["model_name"] = ""
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "model_name" in r["msg"]


def test_llm_service_model_fallback_to_model_name(main_mod, monkeypatch):
    """llm_service.model字段可以fallback到model_name"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    del inp["llm_service"]["model_name"]
    inp["llm_service"]["model"] = "test-model"
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["llm_cfg"]["model_name"] == "test-model"


def test_llm_service_fields_whitespace_trimmed(main_mod, monkeypatch):
    """测试llm_service字段的前后空格被正确trim"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["llm_service"]["base_url"] = "  http://localhost/v1/chat/completions  "
    inp["llm_service"]["api_key"] = "  test-key  "
    inp["llm_service"]["model_name"] = "  test-model  "
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["llm_cfg"]["base_url"] == "http://localhost/v1/chat/completions"
    assert captured[0]["llm_cfg"]["api_key"] == "test-key"
    assert captured[0]["llm_cfg"]["model_name"] == "test-model"


def test_correct_prompt_not_string_returns_400(main_mod):
    """correct_prompt不是字符串类型，返回400错误码"""
    inp = _base_inputs()
    inp["correct_prompt"] = 123
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "correct_prompt" in r["msg"]


def test_correct_prompt_none_returns_success(main_mod, monkeypatch):
    """correct_prompt为None时，应使用默认提示词"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["correct_prompt"] = None
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["correct_prompt"] == ""


def test_correct_prompt_empty_string_returns_success(main_mod, monkeypatch):
    """correct_prompt为空字符串，应使用默认提示词"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["correct_prompt"] = ""
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["correct_prompt"] == ""


def test_correct_prompt_whitespace_trimmed(main_mod, monkeypatch):
    """测试correct_prompt的前后空格被正确trim"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["correct_prompt"] = "  自定义纠错提示词  "
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["correct_prompt"] == "自定义纠错提示词"


# =========================== 2. 核心业务逻辑测试 ===========================

def test_normal_correction_returns_success(main_mod, monkeypatch):
    """测试正常的文本纠错流程"""
    def fake_call(**kwargs):
        return {"corrected_text": "今天的天气真的很不错，我们去打篮球吧。"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert r["data"]["corrected_text"] == "今天的天气真的很不错，我们去打篮球吧。"


def test_messages_passed_to_core(main_mod, monkeypatch):
    """测试messages正确传递给核心逻辑"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"corrected_text": "纠错结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "user", "content": "第一轮对话"},
        {"role": "assistant", "content": "第一轮回复"},
        {"role": "user", "content": "第二轮对话"}
    ]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert len(captured[0]["messages"]) == 3
    assert captured[0]["messages"][0]["role"] == "user"
    assert captured[0]["messages"][2]["content"] == "第二轮对话"


def test_single_message(main_mod, monkeypatch):
    """测试单条消息的场景"""
    def fake_call(**kwargs):
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["messages"] = [{"role": "user", "content": "今天的天气真的很不错，我们去打蓝球把。"}]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert "corrected_text" in r["data"]


def test_multi_turn_conversation(main_mod, monkeypatch):
    """测试多轮对话上下文的场景"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "system", "content": "你是一个银行客服助手"},
        {"role": "user", "content": "我想查询信用卡账单"},
        {"role": "assistant", "content": "请提供您的卡号后四位"},
        {"role": "user", "content": "1234"},
        {"role": "assistant", "content": "您的信用卡已逾期90天，已被系统冻结。"}
    ]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert len(captured[0]["messages"]) == 5


def test_custom_correct_prompt_passed_to_core(main_mod, monkeypatch):
    """测试自定义correct_prompt正确传递给核心逻辑"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["correct_prompt"] = "你是一个专业的银行文档纠错助手，专注于修正银行业务文档中的术语和表达。"
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["correct_prompt"] == "你是一个专业的银行文档纠错助手，专注于修正银行业务文档中的术语和表达。"


def test_llm_service_passed_to_core(main_mod, monkeypatch):
    """测试llm_service配置正确传递给核心逻辑"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["llm_service"] = {
        "base_url": "https://api.test.com/v1/chat/completions",
        "api_key": "sk-test123",
        "model_name": "gpt-4"
    }
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["llm_cfg"]["base_url"] == "https://api.test.com/v1/chat/completions"
    assert captured[0]["llm_cfg"]["api_key"] == "sk-test123"
    assert captured[0]["llm_cfg"]["model_name"] == "gpt-4"


def test_core_returns_string_success(main_mod, monkeypatch):
    """测试core返回字符串时，正确包装为标准格式"""
    def fake_call(**kwargs):
        return "直接返回的纠错结果"

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert r["data"]["corrected_text"] == "直接返回的纠错结果"


def test_core_returns_dict_success(main_mod, monkeypatch):
    """测试core返回字典时，直接使用"""
    def fake_call(**kwargs):
        return {"corrected_text": "字典返回的纠错结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert r["data"]["corrected_text"] == "字典返回的纠错结果"


# =========================== 3. 异常处理测试 ===========================

def test_llm_service_raises_exception_returns_500(main_mod, monkeypatch):
    """LLM服务调用抛出异常，返回500错误码"""
    def boom(**kwargs):
        raise RuntimeError("network timeout")

    monkeypatch.setattr(main_mod, "call_llm_for_correction", boom)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 500
    assert "业务异常" in r["msg"] or "失败" in r["msg"]


def test_core_returns_invalid_format_returns_500(main_mod, monkeypatch):
    """核心逻辑返回格式不正确（缺少corrected_text），返回500错误码"""
    def fake_call(**kwargs):
        return {"invalid_key": "value"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 500
    assert "失败" in r["msg"]


def test_core_returns_unknown_type_returns_500(main_mod, monkeypatch):
    """核心逻辑返回未知类型（如数字、列表等），返回500错误码"""
    def fake_call(**kwargs):
        return 12345

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 500
    assert "失败" in r["msg"]


def test_core_returns_empty_dict_returns_500(main_mod, monkeypatch):
    """核心逻辑返回空字典，返回500错误码"""
    def fake_call(**kwargs):
        return {}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 500
    assert "失败" in r["msg"]


def test_core_returns_none_returns_500(main_mod, monkeypatch):
    """核心逻辑返回None，返回500错误码"""
    def fake_call(**kwargs):
        return None

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 500
    assert "失败" in r["msg"]


# =========================== 4. 边界情况测试 ===========================

def test_llm_returns_empty_string(main_mod, monkeypatch):
    """测试LLM返回空字符串的情况"""
    def fake_call(**kwargs):
        return ""

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert r["data"]["corrected_text"] == ""


def test_llm_returns_whitespace_string(main_mod, monkeypatch):
    """测试LLM返回纯空格字符串的情况，会被trim为空字符串"""
    def fake_call(**kwargs):
        return "   "

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    # 算子会对字符串结果进行strip()处理
    assert r["data"]["corrected_text"] == ""


def test_messages_with_system_role(main_mod, monkeypatch):
    """测试messages包含system角色的场景"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "system", "content": "你是一个专业的纠错助手"},
        {"role": "user", "content": "请纠错：今天是周五"}
    ]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert len(captured[0]["messages"]) == 2


def test_messages_with_assistant_role(main_mod, monkeypatch):
    """测试messages包含assistant角色的场景"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "user", "content": "请纠错"},
        {"role": "assistant", "content": "好的，请提供需要纠错的文本"},
        {"role": "user", "content": "今天是周五"}
    ]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert len(captured[0]["messages"]) == 3


def test_long_text_correction(main_mod, monkeypatch):
    """测试长文本纠错的场景"""
    long_text = "这是一个很长的文本，包含多个句子。" * 50

    def fake_call(**kwargs):
        return {"corrected_text": long_text}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    inp = _base_inputs()
    inp["messages"] = [{"role": "user", "content": long_text}]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert "corrected_text" in r["data"]


# =========================== 5. 输出与文档对齐测试 ===========================

def test_output_keys_match_operator_yml(main_mod, monkeypatch):
    """测试输出字段与operator.yml定义的输出参数一致"""
    def fake_call(**kwargs):
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert sorted(r["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))


def test_response_shape_valid(main_mod, monkeypatch):
    """测试响应格式符合标准结构"""
    def fake_call(**kwargs):
        return {"corrected_text": "纠错后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_correction", fake_call)
    r = main_mod.run(_base_inputs())

    assert_response_shape(r)
    assert isinstance(r["code"], int)
    assert isinstance(r["msg"], str)
    assert isinstance(r["data"], dict)
