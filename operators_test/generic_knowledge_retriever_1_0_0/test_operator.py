# -*- coding: utf-8 -*-
"""generic_knowledge_retriever automated tests.

Run: uv run pytest operators_test/generic_knowledge_retriever_1_0_0/test_operator.py -q
"""

from __future__ import annotations

from pathlib import Path

from operators_test.utils import (
    assert_response_shape,
    load_operator_main,
    load_operator_yml,
    operator_dir,
    output_param_ids,
)


ROOT_DIR = Path(__file__).resolve().parents[2]
MOCK_OPERATOR_DIR = operator_dir("generic_knowledge_retriever_1_0_0", ROOT_DIR)
PROD_OPERATOR_DIR = ROOT_DIR / "operators_prod" / "generic_knowledge_retriever_1_0_0"

MOCK_EMBEDDING_SERVICE = {
    "ModelSDKUrl": "mock-sdk",
    "SourceSysId": "mock-source",
    "ConsumerId": "mock-consumer",
    "ServiceAdr": "mock-service",
    "ServiceAction": "mock-action",
    "ApiName": "mock-api",
}


def _vector_store(db_name: str) -> dict:
    return {
        "TRS_DATABASE_HOSTS": "http://127.0.0.1:8088",
        "TRS_DATABASE_DB": db_name,
        "TRS_DATABASE_LICENSE": "mock-license",
    }


def _index_config(index_name: str, db_name: str) -> dict:
    return {
        "index_name": index_name,
        "top_k": 2,
        "threshold": 0.7,
        "retrieval_mode": "vector",
        "vector_field": "feature",
        "text_field": "content",
        "id_field": "content_no",
        "remove_vector_field": True,
        "filter_emb": "",
        "filter_text": "",
        "vector_store": _vector_store(db_name),
    }


def _base_inputs() -> dict:
    return {
        "messages": [{"role": "user", "content": "信用卡被冻结了怎么办？"}],
        "embedding_service": dict(MOCK_EMBEDDING_SERVICE),
        "index_config": [
            _index_config("knowledge_base_1", "knowledge_qa_db"),
            _index_config("base_index", "knowledge_base_db"),
        ],
    }


def test_vector_store_is_read_from_each_index_config(monkeypatch):
    main = load_operator_main(MOCK_OPERATOR_DIR)
    received_dbs = []

    def fake_generic_search(query, expanded_queries, vector_store, embedding_service, index_config):
        received_dbs.append(vector_store["TRS_DATABASE_DB"])
        return {
            "index_name": index_config["index_name"],
            "retrieval_mode": index_config["retrieval_mode"],
            "count": 1,
            "raw_results": [{"id": index_config["index_name"], "relevance": 0.9, "raw": "{}"}],
        }

    monkeypatch.setattr(main, "generic_search", fake_generic_search)

    result = main.run(_base_inputs())

    assert_response_shape(result)
    assert result["code"] == 200
    assert received_dbs == ["knowledge_qa_db", "knowledge_base_db"]
    assert result["data"]["total_count"] == 2


def test_index_config_without_vector_store_returns_400():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    inputs = _base_inputs()
    inputs["index_config"][0].pop("vector_store")

    result = main.run(inputs)

    assert result["code"] == 400
    assert "index_config[0].vector_store" in result["msg"]


def test_operator_yml_moves_vector_store_under_index_config():
    operator_yml = load_operator_yml(MOCK_OPERATOR_DIR)
    input_ids = [item["param_id"] for item in operator_yml["input_params"]]
    assert "vector_store" not in input_ids

    index_config = next(item for item in operator_yml["input_params"] if item["param_id"] == "index_config")
    index_item_ids = [item["param_id"] for item in index_config["items"]]
    assert "vector_store" in index_item_ids


def test_operator_yml_matches_prod_interface():
    mock_yml = load_operator_yml(MOCK_OPERATOR_DIR)
    prod_yml = load_operator_yml(PROD_OPERATOR_DIR)
    assert [item["param_id"] for item in mock_yml["input_params"]] == [
        item["param_id"] for item in prod_yml["input_params"]
    ]

    mock_index_config = next(item for item in mock_yml["input_params"] if item["param_id"] == "index_config")
    prod_index_config = next(item for item in prod_yml["input_params"] if item["param_id"] == "index_config")
    assert {item["param_id"] for item in mock_index_config["items"]} == {
        item["param_id"] for item in prod_index_config["items"]
    }


def test_output_keys_match_operator_yml(monkeypatch):
    main = load_operator_main(MOCK_OPERATOR_DIR)

    def fake_generic_search(query, expanded_queries, vector_store, embedding_service, index_config):
        return {
            "index_name": index_config["index_name"],
            "retrieval_mode": index_config["retrieval_mode"],
            "count": 0,
            "raw_results": [],
        }

    monkeypatch.setattr(main, "generic_search", fake_generic_search)

    result = main.run(_base_inputs())

    assert result["code"] == 200
    assert sorted(result["data"].keys()) == sorted(output_param_ids(MOCK_OPERATOR_DIR))
