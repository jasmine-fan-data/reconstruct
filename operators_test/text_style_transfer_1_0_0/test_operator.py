"""text_style_transfer_1_0_0 单元测试（Mock LLM，不发起网络请求）。

Run: uv run pytest operators_test/text_style_transfer_1_0_0/test_operator.py -v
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
OPERATOR_DIR = operator_dir("text_style_transfer_1_0_0", ROOT_DIR)


def _base_inputs() -> dict:
    """返回基础合法的输入参数"""
    return {
        "messages": [
            {
                "role": "assistant",
                "content": "您的信用卡已逾期90天，已被系统冻结。请立即结清欠款，否则将影响个人征信记录。"
            }
        ],
        "llm_service": {
            "base_url": "http://localhost/v1/chat/completions",
            "api_key": "test-key",
            "model_name": "test-model",
        },
        "style_config": "formal",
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
        return {"transfered_text": "转换后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    inp = _base_inputs()
    del inp["llm_service"]["model_name"]
    inp["llm_service"]["model"] = "test-model"
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["llm_cfg"]["model_name"] == "test-model"


def test_style_config_missing_returns_400(main_mod):
    """缺失style_config参数，返回400错误码"""
    inp = _base_inputs()
    del inp["style_config"]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "style_config" in r["msg"]


def test_style_config_not_string_returns_400(main_mod):
    """style_config不是字符串类型，返回400错误码"""
    inp = _base_inputs()
    inp["style_config"] = 123
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "style_config" in r["msg"]


def test_style_config_empty_returns_400(main_mod):
    """style_config为空字符串，返回400错误码"""
    inp = _base_inputs()
    inp["style_config"] = ""
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "style_config" in r["msg"]


def test_style_config_invalid_returns_400(main_mod):
    """style_config不在允许范围，返回400错误码"""
    inp = _base_inputs()
    inp["style_config"] = "invalid_style"
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "style_config" in r["msg"] or "formal" in r["msg"]


def test_extra_prompt_not_string_returns_400(main_mod):
    """extra_prompt不是字符串，返回400错误码"""
    inp = _base_inputs()
    inp["extra_prompt"] = 123
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "extra_prompt" in r["msg"]


def test_style_config_other_without_extra_prompt_returns_400(main_mod):
    """style_config为other时缺少extra_prompt，返回400错误码"""
    inp = _base_inputs()
    inp["style_config"] = "other"
    # 不提供extra_prompt
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "extra_prompt" in r["msg"]


# =========================== 2. 核心业务逻辑测试 ===========================

def test_style_config_formal(main_mod, monkeypatch):
    """测试formal（正式商务）风格配置正确调用"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"transfered_text": "正式商务风格的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    inp = _base_inputs()
    inp["style_config"] = "formal"
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["style_config"] == "formal"
    assert "transfered_text" in r["data"]


def test_style_config_casual(main_mod, monkeypatch):
    """测试casual（休闲亲切）风格配置正确调用"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"transfered_text": "休闲亲切风格的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    inp = _base_inputs()
    inp["style_config"] = "casual"
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["style_config"] == "casual"


def test_style_config_academic(main_mod, monkeypatch):
    """测试academic（学术严谨）风格配置正确调用"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"transfered_text": "学术严谨风格的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    inp = _base_inputs()
    inp["style_config"] = "academic"
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["style_config"] == "academic"


def test_style_config_simple(main_mod, monkeypatch):
    """测试simple（通俗易懂）风格配置正确调用"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"transfered_text": "通俗易懂风格的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    inp = _base_inputs()
    inp["style_config"] = "simple"
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["style_config"] == "simple"


def test_style_config_other_with_extra_prompt(main_mod, monkeypatch):
    """测试other（自定义）风格配置，extra_prompt正确传递"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"transfered_text": "自定义风格的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    inp = _base_inputs()
    inp["style_config"] = "other"
    inp["extra_prompt"] = "温柔、亲切、带有安抚情绪的客服语气"
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["style_config"] == "other"
    assert captured[0]["extra_prompt"] == "温柔、亲切、带有安抚情绪的客服语气"


def test_messages_passed_to_llm(main_mod, monkeypatch):
    """测试messages正确传递给核心逻辑"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"transfered_text": "转换结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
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
        return {"transfered_text": "转换结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    inp = _base_inputs()
    inp["messages"] = [{"role": "assistant", "content": "单条消息"}]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert "transfered_text" in r["data"]


def test_multi_turn_conversation(main_mod, monkeypatch):
    """测试多轮对话上下文的场景"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"transfered_text": "多轮对话转换结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "system", "content": "你是一个银行客服助手"},
        {"role": "user", "content": "我想查询信用卡账单"},
        {"role": "assistant", "content": "请提供您的卡号后四位"},
        {"role": "user", "content": "1234"},
        {"role": "assistant", "content": "您的信用卡已逾期90天，已被系统冻结。请立即结清欠款，否则将影响个人征信记录。"}
    ]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert len(captured[0]["messages"]) == 5


# =========================== 3. 异常处理测试 ===========================

def test_llm_service_raises_exception_returns_500(main_mod, monkeypatch):
    """LLM服务调用抛出异常，返回500错误码"""
    def boom(**kwargs):
        raise RuntimeError("network timeout")

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", boom)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 500
    assert "业务异常" in r["msg"] or "失败" in r["msg"]


def test_core_returns_invalid_format_returns_500(main_mod, monkeypatch):
    """核心逻辑返回格式不正确（缺少transfered_text），返回500错误码"""
    def fake_call(**kwargs):
        return {"invalid_key": "value"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 500
    assert "失败" in r["msg"]


def test_core_returns_string_success(main_mod, monkeypatch):
    """核心逻辑返回字符串时，正确包装为标准格式"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return "直接返回的字符串结果"

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert r["data"]["transfered_text"] == "直接返回的字符串结果"


def test_core_returns_dict_success(main_mod, monkeypatch):
    """核心逻辑返回字典时，直接使用"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"transfered_text": "字典返回的结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert r["data"]["transfered_text"] == "字典返回的结果"


# =========================== 4. 边界情况测试 ===========================

def test_extra_prompt_empty_string(main_mod, monkeypatch):
    """测试extra_prompt为空字符串"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"transfered_text": "转换结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    inp = _base_inputs()
    inp["extra_prompt"] = ""
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["extra_prompt"] == ""


def test_extra_prompt_whitespace(main_mod, monkeypatch):
    """测试extra_prompt为纯空格，应被trim为空字符串"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"transfered_text": "转换结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    inp = _base_inputs()
    inp["extra_prompt"] = "   "
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["extra_prompt"] == ""


def test_extra_prompt_none(main_mod, monkeypatch):
    """测试extra_prompt为None，应被处理为空字符串"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"transfered_text": "转换结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    inp = _base_inputs()
    inp["extra_prompt"] = None
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["extra_prompt"] == ""


def test_llm_service_fields_whitespace_trimmed(main_mod, monkeypatch):
    """测试llm_service字段的前后空格被正确trim"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"transfered_text": "转换结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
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
        return {"transfered_text": "转换结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "assistant", "content": "  测试消息内容  "}
    ]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["messages"][0]["content"] == "测试消息内容"


def test_style_config_whitespace_trimmed(main_mod, monkeypatch):
    """测试style_config的前后空格被正确trim"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"transfered_text": "转换结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    inp = _base_inputs()
    inp["style_config"] = "  formal  "
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["style_config"] == "formal"


# =========================== 5. 输出与文档对齐测试 ===========================

def test_output_keys_match_operator_yml(main_mod, monkeypatch):
    """测试输出字段与operator.yml定义的输出参数一致"""
    def fake_call(**kwargs):
        return {"transfered_text": "转换后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_style_transfer", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert sorted(r["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))
