"""index_mapper_1_0_0 单元测试。

Run: uv run pytest operators_test/index_mapper_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("index_mapper_1_0_0", ROOT_DIR)


def _load_modules():
    main = load_operator_main(OPERATOR_DIR)
    import core  # type: ignore

    return main, core


def _base_input() -> dict:
    return {
        "kpi_name": [{"item": "营业利润"}],
        "emp_id": "12056243",
        "vector_store": {
            "TRS_DATABASE_HOSTS": "http://127.0.0.1:8088",
            "TRS_DATABASE_DB": "index_qa_db",
            "TRS_DATABASE_LICENSE": "mock_license",
        },
        "embedding_service": {"ModelSDKUrl": "http://x", "ApiName": "emb"},
        "rerank_service": {"ModelSDKUrl": "http://x", "ApiName": "rerank"},
        "index_config": [{"index_name": "index_metadata", "top_k": 5}],
        "rerank_num": 5,
        "retrieval_score": 0.7,
    }


# ---------------------------------------------------------------------------
# operator.yml
# ---------------------------------------------------------------------------

def test_operator_yml_outputs_match_runtime_payload():
    output_ids = output_param_ids(OPERATOR_DIR)
    assert output_ids == ["mapped_indices"]


# ---------------------------------------------------------------------------
# main.py entry-level parameter validation
# ---------------------------------------------------------------------------

class TestRunParamValidation:

    def test_kpi_name_missing(self):
        main, _core = _load_modules()
        inp = _base_input()
        del inp["kpi_name"]
        result = main.run(inp)
        assert result["code"] == 400
        assert "kpi_name" in result["msg"]

    def test_kpi_name_empty_list(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["kpi_name"] = []
        result = main.run(inp)
        assert result["code"] == 400

    def test_kpi_name_not_list(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["kpi_name"] = "营业利润"
        result = main.run(inp)
        assert result["code"] == 400

    def test_kpi_name_all_empty_items_rejected(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["kpi_name"] = [{"item": ""}, {"item": "   "}]
        result = main.run(inp)
        assert result["code"] == 400
        assert "无有效" in result["msg"]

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

    def test_emp_id_not_string(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["emp_id"] = 123
        result = main.run(inp)
        assert result["code"] == 400

    def test_vector_store_missing(self):
        main, _core = _load_modules()
        inp = _base_input()
        del inp["vector_store"]
        result = main.run(inp)
        assert result["code"] == 400
        assert "vector_store" in result["msg"]

    def test_vector_store_empty(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["vector_store"] = {}
        result = main.run(inp)
        assert result["code"] == 400

    def test_embedding_service_missing(self):
        main, _core = _load_modules()
        inp = _base_input()
        del inp["embedding_service"]
        result = main.run(inp)
        assert result["code"] == 400
        assert "embedding_service" in result["msg"]

    def test_rerank_service_missing(self):
        main, _core = _load_modules()
        inp = _base_input()
        del inp["rerank_service"]
        result = main.run(inp)
        assert result["code"] == 400
        assert "rerank_service" in result["msg"]

    def test_index_config_missing(self):
        main, _core = _load_modules()
        inp = _base_input()
        del inp["index_config"]
        result = main.run(inp)
        assert result["code"] == 400
        assert "index_config" in result["msg"]

    def test_index_config_item_missing_name(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["index_config"] = [{"top_k": 5}]
        result = main.run(inp)
        assert result["code"] == 400
        assert "index_name" in result["msg"]

    def test_index_config_top_k_invalid(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["index_config"] = [{"index_name": "x", "top_k": 0}]
        result = main.run(inp)
        assert result["code"] == 400
        assert "top_k" in result["msg"]

    def test_index_config_top_k_above_range(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["index_config"] = [{"index_name": "x", "top_k": 999}]
        result = main.run(inp)
        assert result["code"] == 400

    def test_rerank_num_out_of_range_low(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["rerank_num"] = 0
        result = main.run(inp)
        assert result["code"] == 400
        assert "rerank_num" in result["msg"]

    def test_rerank_num_out_of_range_high(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["rerank_num"] = 51
        result = main.run(inp)
        assert result["code"] == 400

    def test_rerank_num_non_numeric(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["rerank_num"] = "abc"
        result = main.run(inp)
        assert result["code"] == 400

    def test_retrieval_score_out_of_range_low(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["retrieval_score"] = -0.1
        result = main.run(inp)
        assert result["code"] == 400
        assert "retrieval_score" in result["msg"]

    def test_retrieval_score_out_of_range_high(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["retrieval_score"] = 1.5
        result = main.run(inp)
        assert result["code"] == 400


# ---------------------------------------------------------------------------
# happy paths
# ---------------------------------------------------------------------------

class TestHappyPath:

    def test_mock_returns_mapped_indices(self):
        main, _core = _load_modules()
        result = main.run(_base_input())
        # Mock 模式下应返回 200，且 mapped_indices 是列表
        assert result["code"] == 200
        assert isinstance(result["data"]["mapped_indices"], list)

    def test_string_kpi_format(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["kpi_name"] = ["营业利润", "营业收入"]
        result = main.run(inp)
        assert result["code"] == 200

    def test_skip_blank_items(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["kpi_name"] = [{"item": "营业利润"}, {"item": ""}, {"item": "  "}]
        result = main.run(inp)
        assert result["code"] == 200

    def test_business_exception_returns_500(self, monkeypatch):
        main, _core = _load_modules()

        def _raise(**kwargs):
            raise RuntimeError("kaboom")

        monkeypatch.setattr(main, "map_kpi_to_index", _raise)
        result = main.run(_base_input())
        assert result["code"] == 500
