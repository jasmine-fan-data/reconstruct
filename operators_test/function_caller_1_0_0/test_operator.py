"""function_caller_1_0_0 单元测试。

Run: uv run pytest operators_test/function_caller_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("function_caller_1_0_0", ROOT_DIR)


def _load_modules():
    main = load_operator_main(OPERATOR_DIR)
    import core  # type: ignore

    return main, core


def _llm() -> dict:
    return {"base_url": "https://api.example.com/v1", "api_key": "sk-test", "model_name": "Qwen/Qwen2.5-7B-Instruct"}


def _idx(scene: str = "cwfx_index") -> dict:
    return {
        "kpi_name": "营业利润行业均值",
        "kpi_id": "COCAZ00010013BA1001M_001",
        "scene": scene,
        "scene_name": "上市公司标准值口径",
        "metadata": {
            "knowledge_content": "营业利润行业均值",
            "knowledge_id": "COCAZ00010013BA1001M_001",
            "label_1_id": scene,
            "backup_field1": "万元",
        },
    }


def _base_input() -> dict:
    return {
        "messages": [{"role": "user", "content": "零售业的营业利润"}],
        "mapped_indices": [_idx()],
        "rewritten_query": "2023年零售业的营业利润是多少？",
        "emp_id": "12056243",
        "llm_service": _llm(),
    }


def _stub_extract(monkeypatch, main, payload=None):
    if payload is None:
        payload = [{"function": "get_index_cwfx", "scene": "cwfx_index", "arguments": "{}"}]
    monkeypatch.setattr(main, "extract_function_params", lambda **kwargs: payload)


# ---------------------------------------------------------------------------
# operator.yml
# ---------------------------------------------------------------------------

def test_operator_yml_outputs_match_runtime_payload():
    output_ids = output_param_ids(OPERATOR_DIR)
    assert output_ids == ["function_params"]


# ---------------------------------------------------------------------------
# main.py entry-level parameter validation
# ---------------------------------------------------------------------------

class TestRunParamValidation:

    def test_messages_empty(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["messages"] = []
        result = main.run(inp)
        assert result["code"] == 400
        assert "messages" in result["msg"]

    def test_messages_missing(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        del inp["messages"]
        result = main.run(inp)
        assert result["code"] == 400

    def test_message_item_not_dict(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["messages"] = ["not a dict"]
        result = main.run(inp)
        assert result["code"] == 400

    def test_message_invalid_role(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["messages"] = [{"role": "function", "content": "x"}]
        result = main.run(inp)
        assert result["code"] == 400
        assert "role" in result["msg"]

    def test_llm_service_empty(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["llm_service"] = {}
        result = main.run(inp)
        assert result["code"] == 400
        assert "llm_service" in result["msg"]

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

    def test_llm_service_missing_model(self, monkeypatch):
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
        inp["llm_service"] = {"base_url": "http://x", "api_key": "k", "model": "Qwen/Qwen2.5-7B-Instruct"}
        result = main.run(inp)
        assert result["code"] == 200

    def test_no_query_returns_400(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["rewritten_query"] = ""
        # 仅有 assistant 消息 → 找不到 user 消息
        inp["messages"] = [{"role": "assistant", "content": "hi"}]
        result = main.run(inp)
        assert result["code"] == 400


# ---------------------------------------------------------------------------
# mapped_indices empty / scene filter
# ---------------------------------------------------------------------------

class TestMappedIndices:

    def test_empty_mapped_indices_returns_empty(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["mapped_indices"] = []
        result = main.run(inp)
        # 空 mapped_indices 不是错误，返回成功但 function_params 为空
        assert result["code"] == 200
        assert result["data"]["function_params"] == []

    def test_sense_list_filters_all_returns_400(self, monkeypatch):
        main, _core = _load_modules()
        _stub_extract(monkeypatch, main)
        inp = _base_input()
        inp["sense_list"] = [{"sense": "ncma_index"}]
        # mapped_indices 全是 cwfx_index，被 ncma_index 过滤为空
        result = main.run(inp)
        assert result["code"] == 400
        assert "场景" in result["msg"]


# ---------------------------------------------------------------------------
# rewritten_query priority over messages fallback
# ---------------------------------------------------------------------------

class TestQueryResolution:

    def test_rewritten_query_priority(self, monkeypatch):
        main, _core = _load_modules()
        seen = {}

        def _capture(**kwargs):
            seen["query"] = kwargs["query"]
            return [{"function": "f", "scene": kwargs["scene"], "arguments": "{}"}]

        monkeypatch.setattr(main, "extract_function_params", _capture)
        inp = _base_input()
        inp["rewritten_query"] = "rewritten X"
        inp["messages"] = [{"role": "user", "content": "user msg"}]
        main.run(inp)
        assert seen["query"] == "rewritten X"

    def test_messages_fallback(self, monkeypatch):
        main, _core = _load_modules()
        seen = {}

        def _capture(**kwargs):
            seen["query"] = kwargs["query"]
            return [{"function": "f", "scene": kwargs["scene"], "arguments": "{}"}]

        monkeypatch.setattr(main, "extract_function_params", _capture)
        inp = _base_input()
        inp["rewritten_query"] = ""
        inp["messages"] = [
            {"role": "user", "content": "first"},
            {"role": "assistant", "content": "ans"},
            {"role": "user", "content": "last user"},
        ]
        main.run(inp)
        assert seen["query"] == "last user"


# ---------------------------------------------------------------------------
# scene aggregation across multiple groups
# ---------------------------------------------------------------------------

class TestSceneAggregation:

    def test_multi_scene_aggregated(self, monkeypatch):
        main, _core = _load_modules()
        captured_scenes = []

        def _capture(**kwargs):
            captured_scenes.append(kwargs["scene"])
            return [{"function": f"get_{kwargs['scene']}", "scene": kwargs["scene"], "arguments": "{}"}]

        monkeypatch.setattr(main, "extract_function_params", _capture)
        inp = _base_input()
        inp["mapped_indices"] = [_idx("cwfx_index"), _idx("jg_index")]
        result = main.run(inp)
        assert result["code"] == 200
        assert sorted(captured_scenes) == ["cwfx_index", "jg_index"]
        assert len(result["data"]["function_params"]) == 2

    def test_business_exception_returns_500(self, monkeypatch):
        main, _core = _load_modules()

        def _raise(**kwargs):
            raise RuntimeError("kaboom")

        monkeypatch.setattr(main, "extract_function_params", _raise)
        result = main.run(_base_input())
        assert result["code"] == 500
        assert "kaboom" in result["msg"]
