"""text_completer_1_0_0 单元测试（Mock LLM，不发起网络请求）。

Run: uv run pytest operators_test/text_completer_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import (
    assert_response_shape,
    load_operator_main,
    operator_dir,
    output_param_ids,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("text_completer_1_0_0", ROOT_DIR)


def _base_inputs() -> dict:
    """返回基础合法的输入参数"""
    return {
        "messages": [
            {"role": "assistant", "content": "您好，这里是智能客服。请问有什么可以帮您？"},
            {"role": "user", "content": "信用卡丢失期间我需要和哪些部门报备"}
        ],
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

def test_empty_messages_returns_400(main_mod):
    """messages为空数组，返回400错误码"""
    inp = _base_inputs()
    inp["messages"] = []
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "messages" in r["msg"] or "非空" in r["msg"]


def test_messages_not_list_returns_400(main_mod):
    """messages不是数组类型，返回400错误码"""
    inp = _base_inputs()
    inp["messages"] = "not a list"
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "messages" in r["msg"] or "数组" in r["msg"]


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
        return {"completed_text": "补全后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    inp = _base_inputs()
    del inp["llm_service"]["model_name"]
    inp["llm_service"]["model"] = "test-model"
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["llm_cfg"]["model_name"] == "test-model"


def test_complete_prompt_not_string_returns_400(main_mod):
    """complete_prompt不是字符串类型，返回400错误码"""
    inp = _base_inputs()
    inp["complete_prompt"] = 123
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "complete_prompt" in r["msg"]


# =========================== 2. 核心业务逻辑测试 ===========================

def test_single_message(main_mod, monkeypatch):
    """测试单条消息的场景"""
    def fake_call(**kwargs):
        return {"completed_text": "补全结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    inp = _base_inputs()
    inp["messages"] = [{"role": "user", "content": "信用卡丢失"}]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert "completed_text" in r["data"]


def test_multi_turn_conversation(main_mod, monkeypatch):
    """测试多轮对话上下文的场景"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"completed_text": "多轮对话补全结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "system", "content": "你是一个银行客服助手"},
        {"role": "user", "content": "我想查询信用卡账单"},
        {"role": "assistant", "content": "请提供您的卡号后四位"},
        {"role": "user", "content": "1234"}
    ]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert len(captured[0]["messages"]) == 4


def test_complete_prompt_empty_uses_default(main_mod, monkeypatch):
    """测试complete_prompt为空时使用默认值"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"completed_text": "补全结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    inp = _base_inputs()
    inp["complete_prompt"] = ""
    r = main_mod.run(inp)

    assert r["code"] == 200
    # 验证传递给核心函数的complete_prompt为空字符串
    assert captured[0]["complete_prompt"] == ""


def test_complete_prompt_custom(main_mod, monkeypatch):
    """测试自定义complete_prompt正确传递"""
    captured = []

    custom_prompt = "你是一个专业的法律咨询助手，请根据上下文补全用户的问题。"
    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"completed_text": "补全结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    inp = _base_inputs()
    inp["complete_prompt"] = custom_prompt
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["complete_prompt"] == custom_prompt


def test_messages_passed_to_llm(main_mod, monkeypatch):
    """测试messages正确传递给核心逻辑"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"completed_text": "转换结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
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


def test_llm_service_passed_to_llm(main_mod, monkeypatch):
    """测试llm_service正确传递给核心逻辑"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"completed_text": "补全结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    inp = _base_inputs()
    inp["llm_service"] = {
        "base_url": "http://test/v1/chat/completions",
        "api_key": "test-api-key",
        "model_name": "test-model-name",
    }
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["llm_cfg"]["base_url"] == "http://test/v1/chat/completions"
    assert captured[0]["llm_cfg"]["api_key"] == "test-api-key"
    assert captured[0]["llm_cfg"]["model_name"] == "test-model-name"


# =========================== 3. 异常处理测试 ===========================

def test_llm_service_raises_exception_returns_500(main_mod, monkeypatch):
    """LLM服务调用抛出异常，返回500错误码"""
    def boom(**kwargs):
        raise RuntimeError("network timeout")

    monkeypatch.setattr(main_mod, "call_llm_for_complete", boom)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 500
    assert "业务异常" in r["msg"] or "失败" in r["msg"]


def test_core_returns_string_success(main_mod, monkeypatch):
    """核心逻辑返回字符串时，正确包装为标准格式"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return "直接返回的字符串结果"

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert r["data"]["completed_text"] == "直接返回的字符串结果"


def test_core_returns_dict_success(main_mod, monkeypatch):
    """核心逻辑返回字典时，直接使用"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"completed_text": "字典返回的结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert r["data"]["completed_text"] == "字典返回的结果"


def test_core_returns_invalid_format_returns_500(main_mod, monkeypatch):
    """核心逻辑返回格式不正确（缺少completed_text），返回500错误码"""
    def fake_call(**kwargs):
        return {"invalid_key": "value"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 500
    assert "失败" in r["msg"]


def test_core_returns_unknown_type_returns_500(main_mod, monkeypatch):
    """核心逻辑返回未知类型（如数字），返回500错误码"""
    def fake_call(**kwargs):
        return 123

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 500
    assert "失败" in r["msg"]


# =========================== 4. 边界情况测试 ===========================

def test_complete_prompt_none(main_mod, monkeypatch):
    """测试complete_prompt为None，应被处理为空字符串"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"completed_text": "补全结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    inp = _base_inputs()
    inp["complete_prompt"] = None
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["complete_prompt"] == ""


def test_complete_prompt_whitespace(main_mod, monkeypatch):
    """测试complete_prompt为纯空格，应被trim为空字符串"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"completed_text": "补全结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    inp = _base_inputs()
    inp["complete_prompt"] = "   "
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["complete_prompt"] == ""


def test_llm_service_fields_whitespace_trimmed(main_mod, monkeypatch):
    """测试llm_service字段的前后空格被正确trim"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"completed_text": "补全结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    inp = _base_inputs()
    inp["llm_service"]["base_url"] = "  http://localhost/v1/chat/completions  "
    inp["llm_service"]["api_key"] = "  test-key  "
    inp["llm_service"]["model_name"] = "  test-model  "
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["llm_cfg"]["base_url"] == "http://localhost/v1/chat/completions"
    assert captured[0]["llm_cfg"]["api_key"] == "test-key"
    assert captured[0]["llm_cfg"]["model_name"] == "test-model"


def test_message_content_whitespace_trimmed(main_mod, monkeypatch):
    """测试消息content的前后空格被正确trim"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"completed_text": "补全结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "user", "content": "  测试消息内容  "}
    ]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["messages"][0]["content"] == "测试消息内容"


def test_complete_prompt_with_multiline(main_mod, monkeypatch):
    """测试多行的complete_prompt正确传递"""
    captured = []

    multiline_prompt = """你是一个专业的银行客服助手。
请根据上下文补全用户的问题，确保：
1. 保持原意不变
2. 使用专业的银行术语
3. 确保逻辑连贯"""

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"completed_text": "补全结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    inp = _base_inputs()
    inp["complete_prompt"] = multiline_prompt
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["complete_prompt"] == multiline_prompt


# =========================== 5. 输出与文档对齐测试 ===========================

def test_output_keys_match_operator_yml(main_mod, monkeypatch):
    """测试输出字段与operator.yml定义的输出参数一致"""
    def fake_call(**kwargs):
        return {"completed_text": "补全后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_complete", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert sorted(r["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))
