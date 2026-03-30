# -*- coding: utf-8 -*-
"""
text_polisher_1_0_0 单元测试（Mock LLM，不发起网络请求）

测试覆盖：
1. 参数校验 - messages、llm_service、polish_prompt 参数验证
2. 核心业务逻辑 - 不同消息场景、提示词处理
3. 异常处理 - LLM 服务异常、返回格式错误
4. 边界情况 - 空值处理、参数 trim
5. 输出对齐 - 与 operator.yml 定义一致

Run: uv run pytest operators_test/text_polisher_1_0_0/test_operator.py -v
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
OPERATOR_DIR = operator_dir("text_polisher_1_0_0", ROOT_DIR)


def _base_inputs() -> dict:
    """返回基础合法的输入参数"""
    return {
        "messages": [
            {
                "role": "assistant",
                "content": "这个方案还行，就是有些细节没讲清楚，还需要再改改。"
            }
        ],
        "llm_service": {
            "base_url": "http://localhost/v1/chat/completions",
            "api_key": "test-key",
            "model_name": "test-model",
        },
        "polish_prompt": "你是一个专业的文本润色助手，请将文本润色得更正式、专业。",
    }


@pytest.fixture
def main_mod():
    return load_operator_main(OPERATOR_DIR)


# =========================== 1. 参数校验测试 ===========================

def test_messages_not_list_returns_400(main_mod):
    """messages 不是数组类型，返回 400 错误码"""
    inp = _base_inputs()
    inp["messages"] = "not a list"
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "messages" in r["msg"] or "数组" in r["msg"]


def test_message_item_not_dict_returns_400(main_mod):
    """messages 中的项不是对象，返回 400 错误码"""
    inp = _base_inputs()
    inp["messages"] = ["string item"]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "messages" in r["msg"]


def test_message_missing_role_returns_400(main_mod):
    """消息缺失 role 字段，返回 400 错误码"""
    inp = _base_inputs()
    inp["messages"] = [{"content": "only content"}]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "role" in r["msg"]


def test_message_missing_content_returns_400(main_mod):
    """消息缺失 content 字段，返回 400 错误码"""
    inp = _base_inputs()
    inp["messages"] = [{"role": "user"}]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "content" in r["msg"]


def test_message_invalid_role_returns_400(main_mod):
    """role 不在允许范围（system/user/assistant），返回 400 错误码"""
    inp = _base_inputs()
    inp["messages"] = [{"role": "tool", "content": "hello"}]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "system/user/assistant" in r["msg"] or "role" in r["msg"]


def test_message_empty_content_returns_400(main_mod):
    """消息 content 为空字符串，返回 400 错误码"""
    inp = _base_inputs()
    inp["messages"] = [{"role": "user", "content": ""}]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "content" in r["msg"]


def test_message_whitespace_content_returns_400(main_mod):
    """消息 content 为纯空格，返回 400 错误码"""
    inp = _base_inputs()
    inp["messages"] = [{"role": "user", "content": "   "}]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "content" in r["msg"]


def test_messages_empty_list_success(main_mod, monkeypatch):
    """messages 为空数组时，应该正常处理（使用默认逻辑）"""
    def fake_call(**kwargs):
        return {"polished_text": "润色结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    inp = _base_inputs()
    inp["messages"] = []
    r = main_mod.run(inp)

    # messages 是可选参数，空数组应该通过校验
    # 但实际调用可能会失败，这里主要验证校验逻辑
    assert r["code"] in [200, 500]  # 可能成功或业务失败，但不应该是参数错误


def test_llm_service_missing_returns_400(main_mod):
    """缺失 llm_service 参数，返回 400 错误码"""
    inp = _base_inputs()
    del inp["llm_service"]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "llm_service" in r["msg"]


def test_llm_service_not_dict_returns_400(main_mod):
    """llm_service 不是对象类型，返回 400 错误码"""
    inp = _base_inputs()
    inp["llm_service"] = "not a dict"
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "llm_service" in r["msg"]


def test_llm_service_empty_base_url_returns_400(main_mod):
    """llm_service.base_url 为空，返回 400 错误码"""
    inp = _base_inputs()
    inp["llm_service"]["base_url"] = ""
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "base_url" in r["msg"]


def test_llm_service_whitespace_base_url_returns_400(main_mod):
    """llm_service.base_url 为纯空格，返回 400 错误码"""
    inp = _base_inputs()
    inp["llm_service"]["base_url"] = "   "
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "base_url" in r["msg"]


def test_llm_service_empty_api_key_returns_400(main_mod):
    """llm_service.api_key 为空，返回 400 错误码"""
    inp = _base_inputs()
    inp["llm_service"]["api_key"] = ""
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "api_key" in r["msg"]


def test_llm_service_empty_model_name_returns_400(main_mod):
    """llm_service.model_name 为空，返回 400 错误码"""
    inp = _base_inputs()
    inp["llm_service"]["model_name"] = ""
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "model_name" in r["msg"]


def test_llm_service_model_fallback_to_model_name(main_mod, monkeypatch):
    """llm_service.model 字段可以 fallback 到 model_name"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"polished_text": "润色后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    inp = _base_inputs()
    del inp["llm_service"]["model_name"]
    inp["llm_service"]["model"] = "test-model"
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["llm_cfg"]["model_name"] == "test-model"


def test_polish_prompt_not_string_returns_400(main_mod):
    """polish_prompt 不是字符串类型，返回 400 错误码"""
    inp = _base_inputs()
    inp["polish_prompt"] = 123
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "polish_prompt" in r["msg"]


# =========================== 2. 核心业务逻辑测试 ===========================

def test_single_message_success(main_mod, monkeypatch):
    """测试单条消息的润色场景"""
    def fake_call(**kwargs):
        return {"polished_text": "该方案总体具备可行性，但部分细节仍有待进一步明确与完善。"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "assistant", "content": "这个方案还行，就是有些细节没讲清楚。"}
    ]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert "polished_text" in r["data"]
    assert "可行性" in r["data"]["polished_text"]


def test_multi_turn_conversation(main_mod, monkeypatch):
    """测试多轮对话上下文的场景"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"polished_text": "多轮对话润色结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "system", "content": "你是一个银行客服助手"},
        {"role": "user", "content": "帮我把这段工作反馈写得更正式一点。"},
        {"role": "assistant", "content": "没问题，请发送您需要润色的文本内容。"},
        {"role": "user", "content": "这个方案还行，就是有些细节没讲清楚，还需要再改改。"}
    ]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert len(captured[0]["messages"]) == 4


def test_default_polish_prompt(main_mod, monkeypatch):
    """测试不提供 polish_prompt 时使用默认值"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"polished_text": "润色结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    inp = _base_inputs()
    del inp["polish_prompt"]
    r = main_mod.run(inp)

    assert r["code"] == 200
    # polish_prompt 应该为空字符串，core.py 会使用默认提示词
    assert captured[0]["polish_prompt"] == ""


def test_custom_polish_prompt(main_mod, monkeypatch):
    """测试自定义 polish_prompt 正确传递"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"polished_text": "润色结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    inp = _base_inputs()
    inp["polish_prompt"] = "请将文本润色为正式商务风格，突出专业性。"
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["polish_prompt"] == "请将文本润色为正式商务风格，突出专业性。"


def test_messages_passed_to_llm(main_mod, monkeypatch):
    """测试 messages 正确传递给核心逻辑"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"polished_text": "转换结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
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


# =========================== 3. 异常处理测试 ===========================

def test_llm_service_raises_exception_returns_500(main_mod, monkeypatch):
    """LLM 服务调用抛出异常，返回 500 错误码"""
    def boom(**kwargs):
        raise RuntimeError("network timeout")

    monkeypatch.setattr(main_mod, "call_llm_for_polish", boom)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 500
    assert "业务异常" in r["msg"] or "失败" in r["msg"]


def test_core_returns_invalid_format_returns_500(main_mod, monkeypatch):
    """核心逻辑返回格式不正确（缺少 polished_text），返回 500 错误码"""
    def fake_call(**kwargs):
        return {"invalid_key": "value"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 500
    assert "失败" in r["msg"]


def test_core_returns_string_success(main_mod, monkeypatch):
    """核心逻辑返回字符串时，正确包装为标准格式"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return "直接返回的字符串结果"

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert r["data"]["polished_text"] == "直接返回的字符串结果"


def test_core_returns_dict_success(main_mod, monkeypatch):
    """核心逻辑返回字典时，直接使用"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"polished_text": "字典返回的结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert r["data"]["polished_text"] == "字典返回的结果"


# =========================== 4. 边界情况测试 ===========================

def test_polish_prompt_empty_string(main_mod, monkeypatch):
    """测试 polish_prompt 为空字符串"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"polished_text": "润色结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    inp = _base_inputs()
    inp["polish_prompt"] = ""
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["polish_prompt"] == ""


def test_polish_prompt_whitespace(main_mod, monkeypatch):
    """测试 polish_prompt 为纯空格，应被 trim 为空字符串"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"polished_text": "润色结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    inp = _base_inputs()
    inp["polish_prompt"] = "   "
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["polish_prompt"] == ""


def test_polish_prompt_none(main_mod, monkeypatch):
    """测试 polish_prompt 为 None，应被处理为空字符串"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"polished_text": "润色结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    inp = _base_inputs()
    inp["polish_prompt"] = None
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["polish_prompt"] == ""


def test_llm_service_fields_whitespace_trimmed(main_mod, monkeypatch):
    """测试 llm_service 字段的前后空格被正确 trim"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"polished_text": "润色结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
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
    """测试消息 content 的前后空格被正确 trim"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"polished_text": "润色结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "assistant", "content": "  测试消息内容  "}
    ]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["messages"][0]["content"] == "测试消息内容"


def test_polish_prompt_whitespace_trimmed(main_mod, monkeypatch):
    """测试 polish_prompt 的前后空格被正确 trim"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"polished_text": "润色结果"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    inp = _base_inputs()
    inp["polish_prompt"] = "  自定义润色提示词  "
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["polish_prompt"] == "自定义润色提示词"


# =========================== 5. 输出与文档对齐测试 ===========================

def test_output_keys_match_operator_yml(main_mod, monkeypatch):
    """测试输出字段与 operator.yml 定义的输出参数一致"""
    def fake_call(**kwargs):
        return {"polished_text": "润色后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert sorted(r["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))


def test_response_shape_correct(main_mod, monkeypatch):
    """测试响应格式符合标准结构"""
    def fake_call(**kwargs):
        return {"polished_text": "润色后的文本"}

    monkeypatch.setattr(main_mod, "call_llm_for_polish", fake_call)
    r = main_mod.run(_base_inputs())

    assert_response_shape(r)
    assert isinstance(r["code"], int)
    assert isinstance(r["msg"], str)
    assert isinstance(r["data"], dict)
