"""entity_extractor_1_0_0 单元测试。

Run: uv run pytest operators_test/entity_extractor_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("entity_extractor_1_0_0", ROOT_DIR)


def _load_modules():
    main = load_operator_main(OPERATOR_DIR)
    import core  # type: ignore

    return main, core


def _llm() -> dict:
    return {
        "base_url": "https://api.example.com/v1",
        "api_key": "sk-test",
        "model_name": "Qwen/Qwen3-14B",
    }


def _base_input() -> dict:
    return {
        "messages": [{"role": "user", "content": "2023年浦发银行的营业收入"}],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": _llm(),
    }


def _stub_extract(monkeypatch, main, payload=None):
    """统一 stub extract_entities 防止真实 LLM 调用。"""
    if payload is None:
        payload = {
            "kpi_name": [{"item": "营业收入"}],
            "statis_dt": [{"item": "20231231"}],
            "hy_name": [],
            "cust_scale_name": [],
            "org_name": [{"item": "浦发银行"}],
            "meter": [{"item": "元"}],
            "province_name": [],
            "area_name": [],
            "branch_name": [],
        }
    monkeypatch.setattr(main, "extract_entities", lambda **kwargs: payload)


# ---------------------------------------------------------------------------
# operator.yml
# ---------------------------------------------------------------------------

def test_operator_yml_outputs_match_runtime_payload():
    output_ids = output_param_ids(OPERATOR_DIR)
    assert output_ids == [
        "kpi_name",
        "statis_dt",
        "hy_name",
        "cust_scale_name",
        "org_name",
        "meter",
        "province_name",
        "area_name",
        "branch_name",
    ]


# ---------------------------------------------------------------------------
# main.py entry-level parameter validation
# ---------------------------------------------------------------------------

class TestRunParamValidation:

    def test_messages_missing(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        del inp["messages"]
        result = main.run(inp)
        assert result["code"] == 400
        assert "messages" in result["msg"]

    def test_messages_empty(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["messages"] = []
        result = main.run(inp)
        assert result["code"] == 400

    def test_messages_not_list(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["messages"] = "not a list"
        result = main.run(inp)
        assert result["code"] == 400

    def test_message_item_not_dict(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["messages"] = ["not a dict"]
        result = main.run(inp)
        assert result["code"] == 400

    def test_message_missing_role(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["messages"] = [{"content": "hi"}]
        result = main.run(inp)
        assert result["code"] == 400
        assert "role" in result["msg"]

    def test_message_missing_content(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["messages"] = [{"role": "user"}]
        result = main.run(inp)
        assert result["code"] == 400
        assert "content" in result["msg"]

    def test_message_invalid_role(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["messages"] = [{"role": "function", "content": "hi"}]
        result = main.run(inp)
        assert result["code"] == 400
        assert "system/user/assistant" in result["msg"]

    def test_message_empty_content(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["messages"] = [{"role": "user", "content": "   "}]
        result = main.run(inp)
        assert result["code"] == 400

    def test_llm_service_missing(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        del inp["llm_service"]
        result = main.run(inp)
        assert result["code"] == 400
        assert "llm_service" in result["msg"]

    def test_llm_service_not_dict(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["llm_service"] = "not a dict"
        result = main.run(inp)
        assert result["code"] == 400

    def test_llm_service_missing_base_url(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["llm_service"] = {"api_key": "k", "model_name": "m"}
        result = main.run(inp)
        assert result["code"] == 400
        assert "base_url" in result["msg"]

    def test_llm_service_missing_api_key(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["llm_service"] = {"base_url": "http://x", "model_name": "m"}
        result = main.run(inp)
        assert result["code"] == 400
        assert "api_key" in result["msg"]

    def test_llm_service_missing_model_name(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["llm_service"] = {"base_url": "http://x", "api_key": "k"}
        result = main.run(inp)
        assert result["code"] == 400
        assert "model_name" in result["msg"]

    def test_llm_service_accepts_model_alias(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["llm_service"] = {"base_url": "http://x", "api_key": "k", "model": "Qwen/Qwen3-14B"}
        result = main.run(inp)
        # model 别名应被接受
        assert result["code"] == 200


# ---------------------------------------------------------------------------
# query resolution priority: rewritten_query > expanded_queries > messages
# ---------------------------------------------------------------------------

class TestResolveQuery:

    def test_rewritten_query_takes_priority(self, monkeypatch):
        main, _core = _load_modules()
        seen = {}

        def _capture(**kwargs):
            seen["query"] = kwargs.get("query")
            return {f: [] for f in [
                "kpi_name", "statis_dt", "hy_name", "cust_scale_name",
                "org_name", "meter", "province_name", "area_name", "branch_name",
            ]}

        monkeypatch.setattr(main, "extract_entities", _capture)

        inp = _base_input()
        inp["rewritten_query"] = "rewritten text"
        inp["expanded_queries"] = [{"query": "expanded text"}]
        inp["messages"] = [{"role": "user", "content": "user text"}]
        main.run(inp)
        assert seen["query"] == "rewritten text"

    def test_expanded_queries_when_no_rewritten(self, monkeypatch):
        main, _core = _load_modules()
        seen = {}
        monkeypatch.setattr(main, "extract_entities",
                            lambda **kw: seen.setdefault("query", kw["query"]) or {})

        inp = _base_input()
        inp["rewritten_query"] = ""
        inp["expanded_queries"] = [{"query": "expanded text"}]
        inp["messages"] = [{"role": "user", "content": "user text"}]
        main.run(inp)
        assert seen["query"] == "expanded text"

    def test_messages_fallback(self, monkeypatch):
        main, _core = _load_modules()
        seen = {}
        monkeypatch.setattr(main, "extract_entities",
                            lambda **kw: seen.setdefault("query", kw["query"]) or {})

        inp = _base_input()
        inp["messages"] = [
            {"role": "user", "content": "first"},
            {"role": "assistant", "content": "ans"},
            {"role": "user", "content": "last user message"},
        ]
        main.run(inp)
        assert seen["query"] == "last user message"

    def test_expanded_queries_string_format(self, monkeypatch):
        main, _core = _load_modules()
        seen = {}
        monkeypatch.setattr(main, "extract_entities",
                            lambda **kw: seen.setdefault("query", kw["query"]) or {})

        inp = _base_input()
        inp["expanded_queries"] = ["plain string query"]
        inp["messages"] = [{"role": "user", "content": "user text"}]
        main.run(inp)
        assert seen["query"] == "plain string query"


# ---------------------------------------------------------------------------
# default data shape & exception mapping
# ---------------------------------------------------------------------------

class TestDefaultsAndExceptions:

    def test_default_data_shape(self):
        main, _core = _load_modules()
        data = main._default_data()
        for field in [
            "kpi_name", "statis_dt", "hy_name", "cust_scale_name",
            "org_name", "meter", "province_name", "area_name", "branch_name",
        ]:
            assert field in data
        assert data["meter"] == [{"item": "元"}]

    def test_exception_returns_500(self, monkeypatch):
        main, _core = _load_modules()

        def _raise(**kwargs):
            raise RuntimeError("boom")

        monkeypatch.setattr(main, "extract_entities", _raise)
        result = main.run(_base_input())
        assert result["code"] == 500
        assert "boom" in result["msg"]

    def test_success_propagates_payload(self, monkeypatch):
        main, _core = _load_modules()
        payload = {
            "kpi_name": [{"item": "营业收入"}],
            "statis_dt": [],
            "hy_name": [],
            "cust_scale_name": [],
            "org_name": [{"item": "浦发银行"}],
            "meter": [{"item": "元"}],
            "province_name": [],
            "area_name": [],
            "branch_name": [],
        }
        monkeypatch.setattr(main, "extract_entities", lambda **kw: payload)
        result = main.run(_base_input())
        assert result["code"] == 200
        assert result["data"]["org_name"] == [{"item": "浦发银行"}]
