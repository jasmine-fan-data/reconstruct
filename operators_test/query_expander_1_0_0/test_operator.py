"""query_expander_1_0_0 单元测试（Mock LLM，不发起网络请求）。

Run: uv run pytest operators_test/query_expander_1_0_0/test_operator.py -v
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
OPERATOR_DIR = operator_dir("query_expander_1_0_0", ROOT_DIR)


def _base_inputs() -> dict:
    """返回基础合法的输入参数"""
    return {
        "messages": [
            {"role": "user", "content": "我想了解一下适合老年人的理财"},
            {"role": "assistant", "content": "您好！我们有大额存单和R1级别的低风险理财产品"},
            {"role": "user", "content": "你们银行的理财产品有风险吗？"},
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


def test_expand_type_invalid_returns_400(main_mod):
    """expand_type不在允许范围，返回400错误码"""
    inp = _base_inputs()
    inp["expand_type"] = "invalid_type"
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "expand_type" in r["msg"] or "broaden/deepen/diverse_angles" in r["msg"]


def test_expand_type_not_string_returns_400(main_mod):
    """expand_type不是字符串类型，返回400错误码"""
    inp = _base_inputs()
    inp["expand_type"] = 123
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "expand_type" in r["msg"]


def test_expand_size_zero_returns_400(main_mod):
    """expand_size为0，返回400错误码"""
    inp = _base_inputs()
    inp["expand_size"] = 0
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "expand_size" in r["msg"] or "1-10" in r["msg"]


def test_expand_size_negative_returns_400(main_mod):
    """expand_size为负数，返回400错误码"""
    inp = _base_inputs()
    inp["expand_size"] = -1
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "expand_size" in r["msg"]


def test_expand_size_above_ten_returns_400(main_mod):
    """expand_size超过10，返回400错误码"""
    inp = _base_inputs()
    inp["expand_size"] = 11
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "expand_size" in r["msg"] or "1-10" in r["msg"]


def test_expand_size_not_integer_returns_400(main_mod):
    """expand_size不是整数，返回400错误码"""
    inp = _base_inputs()
    inp["expand_size"] = "not a number"
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "expand_size" in r["msg"]


def test_expand_size_float_coerced_to_int(main_mod, monkeypatch):
    """expand_size为浮点数时，强制转换为整数"""
    def fake_call(**kwargs):
        return {"expanded_queries": [{"expanded_query": "问题1"}]}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 3.7
    r = main_mod.run(inp)
    assert r["code"] == 200


def test_extra_context_not_string_returns_400(main_mod):
    """extra_context不是字符串，返回400错误码"""
    inp = _base_inputs()
    inp["extra_context"] = 123
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "extra_context" in r["msg"]


# =========================== 2. 核心业务逻辑测试 ===========================

def test_expand_type_broaden(main_mod, monkeypatch):
    """测试broaden（横向拓宽）扩展类型正确调用"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"expanded_queries": [
            {"expanded_query": "相关问题1"},
            {"expanded_query": "相关问题2"},
        ]}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    inp = _base_inputs()
    inp["expand_type"] = "broaden"
    inp["expand_size"] = 2
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert len(r["data"]["expanded_queries"]) == 2
    assert captured[0]["expand_type"] == "broaden"
    assert captured[0]["expand_size"] == 2


def test_expand_type_deepen(main_mod, monkeypatch):
    """测试deepen（深度追问）扩展类型正确调用"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"expanded_queries": [
            {"expanded_query": "深度问题1"},
        ]}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    inp = _base_inputs()
    inp["expand_type"] = "deepen"
    inp["expand_size"] = 1
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["expand_type"] == "deepen"


def test_expand_type_diverse_angles(main_mod, monkeypatch):
    """测试diverse_angles（多角度视角）扩展类型正确调用"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"expanded_queries": [
            {"expanded_query": "角度1"},
            {"expanded_query": "角度2"},
            {"expanded_query": "角度3"},
        ]}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    inp = _base_inputs()
    inp["expand_type"] = "diverse_angles"
    inp["expand_size"] = 3
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["expand_type"] == "diverse_angles"


def test_default_expand_type_is_broaden(main_mod, monkeypatch):
    """测试expand_type默认值为broaden"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"expanded_queries": []}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    inp = _base_inputs()
    # 不设置expand_type
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["expand_type"] == "broaden"


def test_default_expand_size_is_three(main_mod, monkeypatch):
    """测试expand_size默认值为3"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"expanded_queries": []}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    inp = _base_inputs()
    # 不设置expand_size
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["expand_size"] == 3


def test_extra_context_passed_to_llm(main_mod, monkeypatch):
    """测试extra_context正确传递给核心逻辑"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"expanded_queries": []}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    inp = _base_inputs()
    inp["extra_context"] = "用户为60岁以上的退休老人，风险承受能力较低"
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["extra_context"] == "用户为60岁以上的退休老人，风险承受能力较低"


def test_messages_passed_to_llm(main_mod, monkeypatch):
    """测试messages正确传递给核心逻辑"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"expanded_queries": []}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    inp = _base_inputs()
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert len(captured[0]["messages"]) == 3
    assert captured[0]["messages"][0]["role"] == "user"
    assert captured[0]["messages"][2]["content"] == "你们银行的理财产品有风险吗？"


def test_single_user_message(main_mod, monkeypatch):
    """测试单条消息的场景"""
    def fake_call(**kwargs):
        return {"expanded_queries": [{"expanded_query": "扩展问题"}]}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    inp = _base_inputs()
    inp["messages"] = [{"role": "user", "content": "单条消息"}]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert len(r["data"]["expanded_queries"]) == 1


# =========================== 3. 异常处理测试 ===========================

def test_llm_service_raises_exception_returns_500(main_mod, monkeypatch):
    """LLM服务调用抛出异常，返回500错误码"""
    def boom(**kwargs):
        raise RuntimeError("network timeout")

    monkeypatch.setattr(main_mod, "call_llm_for_expand", boom)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 500
    assert "业务异常" in r["msg"] or "失败" in r["msg"]


def test_core_returns_invalid_format_returns_500(main_mod, monkeypatch):
    """核心逻辑返回格式不正确（缺少expanded_queries），返回500错误码"""
    def fake_call(**kwargs):
        return {"invalid_key": "value"}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 500
    assert "失败" in r["msg"]


def test_core_returns_empty_expanded_queries(main_mod, monkeypatch):
    """核心逻辑返回空的扩展问题列表，正常返回200"""
    def fake_call(**kwargs):
        return {"expanded_queries": []}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert r["data"]["expanded_queries"] == []


# =========================== 4. 边界情况测试 ===========================

def test_expand_size_min_value_one(main_mod, monkeypatch):
    """测试expand_size最小边界值1"""
    def fake_call(**kwargs):
        return {"expanded_queries": [{"expanded_query": "唯一问题"}]}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 1
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert len(r["data"]["expanded_queries"]) == 1


def test_expand_size_max_value_ten(main_mod, monkeypatch):
    """测试expand_size最大边界值10"""
    def fake_call(**kwargs):
        return {"expanded_queries": [{"expanded_query": f"问题{i}"} for i in range(10)]}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 10
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert len(r["data"]["expanded_queries"]) == 10


def test_extra_context_empty_string(main_mod, monkeypatch):
    """测试extra_context为空字符串"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"expanded_queries": []}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    inp = _base_inputs()
    inp["extra_context"] = ""
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["extra_context"] == ""


def test_extra_context_whitespace(main_mod, monkeypatch):
    """测试extra_context为纯空格，应被trim为空字符串"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"expanded_queries": []}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    inp = _base_inputs()
    inp["extra_context"] = "   "
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["extra_context"] == ""


def test_llm_service_fields_whitespace_trimmed(main_mod, monkeypatch):
    """测试llm_service字段的前后空格被正确trim"""
    captured = []

    def fake_call(**kwargs):
        captured.append(kwargs)
        return {"expanded_queries": []}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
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
        return {"expanded_queries": []}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "user", "content": "  测试消息  "}
    ]
    r = main_mod.run(inp)

    assert r["code"] == 200
    assert captured[0]["messages"][0]["content"] == "测试消息"


def test_output_keys_match_operator_yml(main_mod, monkeypatch):
    """测试输出字段与operator.yml定义的输出参数一致"""
    def fake_call(**kwargs):
        return {"expanded_queries": [{"expanded_query": "问题1"}]}

    monkeypatch.setattr(main_mod, "call_llm_for_expand", fake_call)
    r = main_mod.run(_base_inputs())

    assert r["code"] == 200
    assert sorted(r["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))
