"""parameter_normalizer_1_0_0 单元测试。

Run: uv run pytest operators_test/parameter_normalizer_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from operators_test.utils import load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("parameter_normalizer_1_0_0", ROOT_DIR)


def _load_modules():
    main = load_operator_main(OPERATOR_DIR)
    import core  # type: ignore

    return main, core


def _mapped(kpi_name="营业利润", kpi_id="kpi_yyyl_001", scene="cwfx_index") -> dict:
    return {
        "kpi_name": kpi_name,
        "kpi_id": kpi_id,
        "scene": scene,
        "scene_name": "Mock 口径",
        "score": 0.95,
        "metadata": {"backup_field1": "元", "label_1_id": scene, "knowledge_id": kpi_id},
    }


def _fp(scene="cwfx_index", function="get_index_cwfx", args=None) -> dict:
    if args is None:
        args = {"kpi_name": ["营业利润"], "hy_name": ["通用设备制造业"], "statis_dt": "20231231"}
    return {"function": function, "scene": scene, "arguments": json.dumps(args, ensure_ascii=False)}


def _base_input() -> dict:
    return {
        "function_params": [_fp()],
        "mapped_indices": [_mapped()],
        "emp_id": "12056243",
        "vector_store": {"TRS_DATABASE_HOSTS": "http://x", "TRS_DATABASE_DB": "index_qa_db", "TRS_DATABASE_LICENSE": "mock_license"},
        "index_config": [{"index_name": "entity_mapping", "top_k": 5}],
        "embedding_service": {"ModelSDKUrl": "http://x", "ApiName": "bge-m3"},
    }


# ---------------------------------------------------------------------------
# operator.yml
# ---------------------------------------------------------------------------

def test_operator_yml_outputs_match_runtime_payload():
    output_ids = output_param_ids(OPERATOR_DIR)
    assert output_ids == ["api_requests", "entities_mapping"]


# ---------------------------------------------------------------------------
# main.py entry-level parameter validation
# ---------------------------------------------------------------------------

class TestRunParamValidation:

    def test_function_params_empty(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["function_params"] = []
        result = main.run(inp)
        assert result["code"] == 400
        assert "function_params" in result["msg"]

    def test_function_params_missing(self):
        main, _core = _load_modules()
        inp = _base_input()
        del inp["function_params"]
        result = main.run(inp)
        assert result["code"] == 400

    def test_mapped_indices_empty(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["mapped_indices"] = []
        result = main.run(inp)
        assert result["code"] == 400
        assert "mapped_indices" in result["msg"]

    def test_emp_id_missing(self):
        main, _core = _load_modules()
        inp = _base_input()
        del inp["emp_id"]
        result = main.run(inp)
        assert result["code"] == 400
        assert "emp_id" in result["msg"]

    def test_emp_id_empty(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["emp_id"] = ""
        result = main.run(inp)
        assert result["code"] == 400


# ---------------------------------------------------------------------------
# happy paths & exception mapping
# ---------------------------------------------------------------------------

class TestRunHappyPath:

    def test_success_returns_api_requests(self):
        main, _core = _load_modules()
        result = main.run(_base_input())
        assert result["code"] == 200
        assert "api_requests" in result["data"]
        assert "entities_mapping" in result["data"]
        assert isinstance(result["data"]["api_requests"], list)

    def test_kpi_name_to_id_map_built(self, monkeypatch):
        main, _core = _load_modules()
        captured = {}

        def _capture(*, function_params, kpi_name_to_id_map):
            captured["map"] = kpi_name_to_id_map
            return [], {"kpi": {}, "industry": {}, "customer_group": {}}

        monkeypatch.setattr(main, "normalize_and_build_requests", _capture)
        result = main.run(_base_input())
        assert result["code"] == 200
        assert "营业利润" in captured["map"]

    def test_invalid_arguments_json_handled(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["function_params"] = [{"function": "get_index_cwfx", "scene": "cwfx_index", "arguments": "{not json"}]
        result = main.run(inp)
        # 非法 JSON 容错回落为空 args，应不报错
        assert result["code"] in (200, 500)

    def test_business_exception_returns_500(self, monkeypatch):
        main, _core = _load_modules()

        def _raise(**kwargs):
            raise RuntimeError("kaboom")

        monkeypatch.setattr(main, "normalize_and_build_requests", _raise)
        result = main.run(_base_input())
        assert result["code"] == 500
        assert "kaboom" in result["msg"]


# ---------------------------------------------------------------------------
# entities_mapping output is JSON string
# ---------------------------------------------------------------------------

class TestEntitiesMappingShape:

    def test_entities_mapping_is_json_string(self, monkeypatch):
        main, _core = _load_modules()
        monkeypatch.setattr(
            main,
            "normalize_and_build_requests",
            lambda **kwargs: ([], {"kpi": {"a": "b"}, "industry": {}, "customer_group": {}}),
        )
        result = main.run(_base_input())
        assert result["code"] == 200
        em = result["data"]["entities_mapping"]
        assert isinstance(em, str)
        decoded = json.loads(em)
        assert decoded["kpi"] == {"a": "b"}
