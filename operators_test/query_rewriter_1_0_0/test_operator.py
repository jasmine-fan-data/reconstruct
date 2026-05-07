"""query_rewriter_1_0_0 单元测试。

Run: uv run pytest operators_test/query_rewriter_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids

ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("query_rewriter_1_0_0", ROOT_DIR)


def _base_inputs() -> dict:
    return {
        "messages": [
            {"role": "user", "content": "你好"},
            {"role": "assistant", "content": "您好"},
            {"role": "user", "content": "那这个呢？"},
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


def test_empty_messages_returns_400(main_mod):
    inp = _base_inputs()
    inp["messages"] = []
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert_response_shape(r)


def test_empty_llm_service_returns_400(main_mod):
    inp = _base_inputs()
    inp["llm_service"] = {}
    r = main_mod.run(inp)
    assert r["code"] == 400


def test_message_missing_role_returns_400(main_mod):
    inp = _base_inputs()
    inp["messages"] = [{"content": "only content"}]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "role" in r["msg"] or "content" in r["msg"]


def test_message_not_dict_returns_400(main_mod):
    inp = _base_inputs()
    inp["messages"] = ["bad"]
    r = main_mod.run(inp)
    assert r["code"] == 400


def test_enable_synonym_invalid_type_falls_back_to_false(main_mod):
    inp = _base_inputs()
    inp["enable_synonym"] = "true"

    validated, err = main_mod._validate(inp)

    assert err is None
    assert validated["enable_synonym"] is False


def test_custom_synonyms_invalid_items_are_ignored(main_mod):
    inp = _base_inputs()
    inp["custom_synonyms"] = [
        {"default_term": "我行"},
        {"default_term": "  信用卡  ", "synonym_term": "  贷记卡  "},
        {"default_term": "", "synonym_term": "无效"},
        "bad",
    ]

    validated, err = main_mod._validate(inp)

    assert err is None
    assert validated["custom_synonyms"] == [
        {"default_term": "信用卡", "synonym_term": "贷记卡"}
    ]


def test_expand_size_zero_returns_empty_expanded(main_mod, monkeypatch):
    def fake_call(_llm, messages):
        assert "不要强行补全" in messages[0]["content"]
        assert messages[-1]["role"] == "user"
        assert messages[-1]["content"].rstrip().endswith("/no_think")
        return "改写后的独立问句"

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 0
    r = main_mod.run(inp)
    assert r["code"] == 200
    assert r["data"]["rewritten_query"] == "改写后的独立问句"
    assert r["data"]["expanded_queries"] == []


def test_expand_size_positive_parses_json(main_mod, monkeypatch):
    payload = '{"rewritten_query": "主查询", "expanded_queries": ["扩展一", "扩展二", "扩展三"]}'

    def fake_call(_llm, messages):
        assert "不要强行补全" in messages[0]["content"]
        assert "仅在主题明确时生成" in messages[-1]["content"]
        return payload

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 2
    r = main_mod.run(inp)
    assert r["code"] == 200
    assert r["data"]["rewritten_query"] == "主查询"
    assert r["data"]["expanded_queries"] == [{"query": "扩展一"}, {"query": "扩展二"}]


def test_expand_json_with_markdown_fence(main_mod, monkeypatch):
    raw = """```json
{"rewritten_query": "A", "expanded_queries": ["B"]}
```"""

    def fake_call(_llm, _messages):
        return raw

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 3
    r = main_mod.run(inp)
    assert r["code"] == 200
    assert r["data"]["rewritten_query"] == "A"
    assert r["data"]["expanded_queries"] == [{"query": "B"}]


def test_expand_invalid_json_fallback_to_text(main_mod, monkeypatch):
    def fake_call(_llm, _messages):
        return "纯文本主查询无 JSON"

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 2
    r = main_mod.run(inp)
    assert r["code"] == 200
    assert r["data"]["rewritten_query"] == "纯文本主查询无 JSON"
    assert r["data"]["expanded_queries"] == []


def test_rewrite_only_accepts_json_with_rewritten_key(main_mod, monkeypatch):
    def fake_call(_llm, _messages):
        return '{"rewritten_query": "从 JSON 取出", "expanded_queries": []}'

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 0
    r = main_mod.run(inp)
    assert r["data"]["rewritten_query"] == "从 JSON 取出"
    assert r["data"]["expanded_queries"] == []


def test_query_std_applies_builtin_synonyms(main_mod, monkeypatch):
    def fake_call(_llm, _messages):
        return "我行上月的个人金融资产规模怎么样"

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 0
    inp["enable_synonym"] = True
    r = main_mod.run(inp)
    assert r["code"] == 200
    assert r["data"]["rewritten_query"] == "我行（浦发银行）上月的个人金融资产规模（AUM）怎么样"


def test_query_std_applies_custom_synonyms(main_mod, monkeypatch):
    def fake_call(_llm, _messages):
        return "我司本月经营效益如何"

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 0
    inp["enable_synonym"] = True
    inp["custom_synonyms"] = [{"default_term": "本月", "synonym_term": "本月末"}]
    r = main_mod.run(inp)
    assert r["code"] == 200
    assert r["data"]["rewritten_query"] == "我司（浦发银行）本月（本月末）经营效益（营业收入）如何"


def test_query_std_not_applied_when_disabled(main_mod, monkeypatch):
    def fake_call(_llm, _messages):
        return "我行上月的个人金融资产规模怎么样"

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 0
    inp["enable_synonym"] = False
    r = main_mod.run(inp)
    assert r["code"] == 200
    assert r["data"]["rewritten_query"] == "我行上月的个人金融资产规模怎么样"


def test_max_expand_size_in_final_user_prompt(main_mod, monkeypatch):
    captured: list[list] = []

    def fake_call(_llm, messages):
        captured.append(messages)
        return '{"rewritten_query": "x", "expanded_queries": []}'

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 10
    r = main_mod.run(inp)
    assert r["code"] == 200
    last_user = captured[0][-1]["content"]
    assert "10" in last_user and "expanded_queries" in last_user


def test_history_respects_single_rewrite_round(main_mod, monkeypatch):
    captured: list[list] = []

    def fake_call(_llm, messages):
        captured.append(messages)
        return "ok"

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["rewrite_rounds"] = 1
    inp["expand_size"] = 0
    main_mod.run(inp)
    assert len(captured[0]) == 3
    assert captured[0][1]["content"] == "那这个呢？"


def test_history_respects_multiple_rewrite_rounds(main_mod, monkeypatch):
    captured: list[list] = []

    def fake_call(_llm, messages):
        captured.append(messages)
        return "ok"

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "user", "content": "第一轮用户"},
        {"role": "assistant", "content": "第一轮助手"},
        {"role": "user", "content": "第二轮用户"},
        {"role": "assistant", "content": "第二轮助手"},
        {"role": "user", "content": "第三轮用户"},
    ]
    inp["rewrite_rounds"] = 2
    inp["expand_size"] = 0
    main_mod.run(inp)
    history = captured[0][1:-1]
    assert [item["content"] for item in history] == ["第二轮用户", "第二轮助手", "第三轮用户"]


def test_default_rewrite_rounds_is_three(main_mod, monkeypatch):
    captured: list[list] = []

    def fake_call(_llm, messages):
        captured.append(messages)
        return "ok"

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["messages"] = [
        {"role": "user", "content": "第一轮用户"},
        {"role": "assistant", "content": "第一轮助手"},
        {"role": "user", "content": "第二轮用户"},
        {"role": "assistant", "content": "第二轮助手"},
        {"role": "user", "content": "第三轮用户"},
    ]
    inp["expand_size"] = 0
    main_mod.run(inp)
    history = captured[0][1:-1]
    assert [item["content"] for item in history] == [
        "第一轮用户",
        "第一轮助手",
        "第二轮用户",
        "第二轮助手",
        "第三轮用户",
    ]


def test_rewrite_rounds_allows_up_to_ten(main_mod, monkeypatch):
    def fake_call(_llm, _messages):
        return '{"rewritten_query": "主查询", "expanded_queries": ["扩展一"]}'

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)

    inp = _base_inputs()
    inp["rewrite_rounds"] = 10
    r = main_mod.run(inp)
    assert r["code"] != 400


def test_rewrite_rounds_above_ten_returns_400(main_mod):
    inp = _base_inputs()
    inp["rewrite_rounds"] = 11
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "1 到 10" in r["msg"]


def test_output_keys_match_operator_yml(main_mod, monkeypatch):
    def fake_call(_llm, _messages):
        return "q"

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 0
    r = main_mod.run(inp)
    ids = set(output_param_ids(OPERATOR_DIR))
    assert set(r["data"].keys()) == ids


def test_llm_raises_returns_500_with_reason(main_mod, monkeypatch):
    def boom(_llm, _messages):
        raise RuntimeError("upstream timeout")

    monkeypatch.setattr(main_mod, "call_llm_messages", boom)
    r = main_mod.run(_base_inputs())
    assert r["code"] == 500
    assert "upstream timeout" in r["msg"]


def test_parse_json_object_strips_fence(main_mod):
    text = '```json\n{"k": 1}\n```'
    assert main_mod.parse_json_object_from_llm(text) == {"k": 1}


def test_query_std_function_uses_default_term_to_expand(main_mod):
    out = main_mod.query_std(
        "我行上月的个人金融资产规模怎么样",
        [{"default_term": "上月", "synonym_term": "上个月"}],
    )
    assert out == "我行（浦发银行）上月（上个月）的个人金融资产规模（AUM）怎么样"


def _load_operator_core():
    import importlib.util
    import sys

    sys.path.insert(0, str(OPERATOR_DIR))
    try:
        spec = importlib.util.spec_from_file_location(
            "query_rewriter_core_for_strip_test",
            OPERATOR_DIR / "core.py",
        )
        mod = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path.pop(0)


def test_strip_think_fence_blocks_removes_wrapped_reasoning():
    core_mod = _load_operator_core()
    raw = "<think>中间推理过程</think>\n\n最终答案"
    assert core_mod.strip_think_fence_blocks(raw) == "最终答案"


def test_strip_think_fence_blocks_case_insensitive_tag():
    core_mod = _load_operator_core()
    raw = "<THINK>abc</THINK><think>x</think>\nY"
    assert core_mod.strip_think_fence_blocks(raw) == "Y"


def test_call_llm_messages_strips_think_before_return(monkeypatch):
    core_mod = _load_operator_core()

    def fake_post(*_a, **_kw):
        class Resp:
            status_code = 200

            def json(self):
                content = '<think>内部推理</think>\n\n{"rewritten_query": "q", "expanded_queries": []}'
                return {"choices": [{"message": {"content": content}}]}

        return Resp()

    monkeypatch.setattr(core_mod.requests, "post", fake_post)
    out = core_mod.call_llm_messages(
        {"base_url": "http://fake/v1/chat/completions", "api_key": "k", "model_name": "m"},
        [],
    )
    assert out == '{"rewritten_query": "q", "expanded_queries": []}'


# ---------------------------------------------------------------------------
# 参数校验补充
# ---------------------------------------------------------------------------


def test_messages_invalid_role_returns_400(main_mod):
    inp = _base_inputs()
    inp["messages"] = [{"role": "tool", "content": "hello"}]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "system/user/assistant" in r["msg"]


def test_messages_whitespace_content_returns_400(main_mod):
    inp = _base_inputs()
    inp["messages"] = [{"role": "user", "content": "   "}]
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "content" in r["msg"]


def test_rewrite_rounds_zero_returns_400(main_mod):
    inp = _base_inputs()
    inp["rewrite_rounds"] = 0
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "1 到 10" in r["msg"]


def test_rewrite_rounds_float_coerced_to_int(main_mod, monkeypatch):
    def fake_call(_llm, _messages):
        return "ok"

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["rewrite_rounds"] = 3.7
    r = main_mod.run(inp)
    assert r["code"] == 200


def test_expand_size_negative_returns_400(main_mod):
    inp = _base_inputs()
    inp["expand_size"] = -1
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "0 到 10" in r["msg"]


def test_expand_size_above_ten_returns_400(main_mod):
    inp = _base_inputs()
    inp["expand_size"] = 11
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "0 到 10" in r["msg"]


def test_custom_synonyms_none_treated_as_empty(main_mod, monkeypatch):
    def fake_call(_llm, _messages):
        return "hello"

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 0
    inp["custom_synonyms"] = None
    r = main_mod.run(inp)
    assert r["code"] == 200


def test_llm_service_whitespace_base_url_returns_400(main_mod):
    inp = _base_inputs()
    inp["llm_service"]["base_url"] = "   "
    r = main_mod.run(inp)
    assert r["code"] == 400
    assert "base_url" in r["msg"]


# ---------------------------------------------------------------------------
# 核心逻辑补充
# ---------------------------------------------------------------------------


def test_llm_returns_empty_string_falls_back_to_latest_user_message(main_mod, monkeypatch):
    def fake_call(_llm, _messages):
        return ""

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 0
    r = main_mod.run(inp)
    assert r["code"] == 200
    assert r["data"]["rewritten_query"] == "那这个呢？"


def test_expanded_queries_non_string_items_filtered(main_mod, monkeypatch):
    payload = '{"rewritten_query": "q", "expanded_queries": ["good", 123, null, "also good"]}'

    def fake_call(_llm, _messages):
        return payload

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 10
    r = main_mod.run(inp)
    assert r["code"] == 200
    assert r["data"]["expanded_queries"] == [{"query": "good"}, {"query": "also good"}]


def test_expanded_queries_truncated_to_expand_size(main_mod, monkeypatch):
    payload = '{"rewritten_query": "q", "expanded_queries": ["a", "b", "c", "d", "e"]}'

    def fake_call(_llm, _messages):
        return payload

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 2
    r = main_mod.run(inp)
    assert r["code"] == 200
    assert len(r["data"]["expanded_queries"]) == 2


def test_rewritten_query_non_string_in_json_falls_back_to_latest_user_message(main_mod, monkeypatch):
    payload = '{"rewritten_query": null, "expanded_queries": ["a"]}'

    def fake_call(_llm, _messages):
        return payload

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["expand_size"] = 3
    r = main_mod.run(inp)
    assert r["code"] == 200
    assert r["data"]["rewritten_query"] == "那这个呢？"


def test_empty_rewritten_query_falls_back_to_latest_user_message(main_mod, monkeypatch):
    payload = '{"rewritten_query": "   ", "expanded_queries": []}'

    def fake_call(_llm, _messages):
        return payload

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["messages"] = [{"role": "user", "content": "你好"}]
    inp["expand_size"] = 0
    r = main_mod.run(inp)
    assert r["code"] == 200
    assert r["data"]["rewritten_query"] == "你好"


def test_single_user_message(main_mod, monkeypatch):
    def fake_call(_llm, _messages):
        return "单条消息改写"

    monkeypatch.setattr(main_mod, "call_llm_messages", fake_call)
    inp = _base_inputs()
    inp["messages"] = [{"role": "user", "content": "你好"}]
    inp["expand_size"] = 0
    r = main_mod.run(inp)
    assert r["code"] == 200
    assert r["data"]["rewritten_query"] == "单条消息改写"


# ---------------------------------------------------------------------------
# 同义词补充
# ---------------------------------------------------------------------------


def test_query_std_empty_string_returns_empty(main_mod):
    assert main_mod.query_std("") == ""
    assert main_mod.query_std("   ") == ""


def test_query_std_no_match_returns_original(main_mod):
    out = main_mod.query_std("今天天气真好", [])
    assert out == "今天天气真好"


# ---------------------------------------------------------------------------
# 重试机制
# ---------------------------------------------------------------------------


def test_retry_succeeds_after_transient_failure(monkeypatch):
    import time as time_mod

    core_mod = _load_operator_core()
    call_count = 0

    def flaky_post(*_a, **_kw):
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise ConnectionError("transient failure")

        class Resp:
            status_code = 200

            def json(self):
                return {"choices": [{"message": {"content": "ok"}}]}

        return Resp()

    monkeypatch.setattr(core_mod.requests, "post", flaky_post)
    monkeypatch.setattr(time_mod, "sleep", lambda _: None)

    result = core_mod.call_llm_messages(
        {"base_url": "http://fake/v1/chat/completions", "api_key": "k", "model_name": "m"},
        [],
    )
    assert result == "ok"
    assert call_count == 3


def test_retry_exhausted_raises(monkeypatch):
    import time as time_mod

    core_mod = _load_operator_core()

    def always_fail(*_a, **_kw):
        raise ConnectionError("always fails")

    monkeypatch.setattr(core_mod.requests, "post", always_fail)
    monkeypatch.setattr(time_mod, "sleep", lambda _: None)

    with pytest.raises(ConnectionError, match="always fails"):
        core_mod.call_llm_messages(
            {"base_url": "http://fake/v1/chat/completions", "api_key": "k", "model_name": "m"},
            [],
        )


# ---------------------------------------------------------------------------
# 响应结构防御检查
# ---------------------------------------------------------------------------


def test_call_llm_messages_empty_choices_raises(monkeypatch):
    import time as time_mod

    core_mod = _load_operator_core()

    def fake_post(*_a, **_kw):
        class Resp:
            status_code = 200

            def json(self):
                return {"choices": []}

        return Resp()

    monkeypatch.setattr(core_mod.requests, "post", fake_post)
    monkeypatch.setattr(time_mod, "sleep", lambda _: None)

    with pytest.raises(ValueError, match="choices"):
        core_mod.call_llm_messages(
            {"base_url": "http://fake/v1/chat/completions", "api_key": "k", "model_name": "m"},
            [],
        )


def test_call_llm_messages_missing_content_raises(monkeypatch):
    import time as time_mod

    core_mod = _load_operator_core()

    def fake_post(*_a, **_kw):
        class Resp:
            status_code = 200

            def json(self):
                return {"choices": [{"message": {}}]}

        return Resp()

    monkeypatch.setattr(core_mod.requests, "post", fake_post)
    monkeypatch.setattr(time_mod, "sleep", lambda _: None)

    with pytest.raises(ValueError, match="content"):
        core_mod.call_llm_messages(
            {"base_url": "http://fake/v1/chat/completions", "api_key": "k", "model_name": "m"},
            [],
        )
