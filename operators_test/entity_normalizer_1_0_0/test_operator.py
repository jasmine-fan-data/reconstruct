"""entity_normalizer automated tests.

Run: uv run pytest operators_test/entity_normalizer_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import json
from pathlib import Path

from operators_test.utils import (
    assert_response_shape,
    load_operator_main,
    load_operator_yml,
    operator_dir,
    output_param_ids,
)


ROOT_DIR = Path(__file__).resolve().parents[2]
MOCK_OPERATOR_DIR = operator_dir("entity_normalizer_1_0_0", ROOT_DIR)
PROD_OPERATOR_DIR = ROOT_DIR / "operators_prod" / "entity_normalizer_1_0_0"

MOCK_VECTOR_STORE = {
    "TRS_DATABASE_HOSTS": "mock-host",
    "TRS_DATABASE_DB": "mock-db",
    "TRS_DATABASE_LICENSE": "mock-license",
}
MOCK_EMBEDDING_SERVICE = {
    "ModelSDKUrl": "mock-sdk",
    "SourceSysId": "mock-source",
    "ConsumerId": "mock-consumer",
    "ServiceAdr": "mock-service",
    "ServiceAction": "mock-action",
    "ApiName": "mock-api",
}


def _industry_inputs(entities: str = "金融业") -> dict:
    return {
        "entities": entities,
        "entity_type": "industry",
        "vector_store": dict(MOCK_VECTOR_STORE),
        "embedding_service": dict(MOCK_EMBEDDING_SERVICE),
        "index_config": [{"index_name": "mock-index", "top_k": 1}],
        "retrieve_score": 0.3,
    }


def test_entities_empty_returns_400():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run({"entities": "", "entity_type": "org"})
    assert result["code"] == 400
    assert "entities" in result["msg"]


def test_entity_type_invalid_returns_400():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run({"entities": "北京分行", "entity_type": "bank"})
    assert result["code"] == 400
    assert "entity_type" in result["msg"]


def test_org_id_type_invalid_returns_400():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(
        {"entities": "北京分行", "entity_type": "org", "org_id_type": "org_id_6"}
    )
    assert result["code"] == 400
    assert "org_id_type" in result["msg"]


def test_include_hierarchy_invalid_returns_400():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(
        {"entities": "北京分行", "entity_type": "org", "include_hierarchy": "maybe"}
    )
    assert result["code"] == 400
    assert "include_hierarchy" in result["msg"]


def test_embedding_without_vector_store_returns_400():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(
        {
            "entities": "北京分行",
            "entity_type": "org",
            "embedding_service": dict(MOCK_EMBEDDING_SERVICE),
        }
    )
    assert result["code"] == 400
    assert "vector_store" in result["msg"]


def test_vector_store_missing_required_field_returns_400():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(
        {
            "entities": "北京分行",
            "entity_type": "org",
            "vector_store": {"TRS_DATABASE_HOSTS": "mock-host"},
            "embedding_service": dict(MOCK_EMBEDDING_SERVICE),
        }
    )
    assert result["code"] == 400
    assert "vector_store" in result["msg"] and "缺少必需字段" in result["msg"]


def test_retrieve_score_invalid_returns_400():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(
        {
            "entities": "北京分行",
            "entity_type": "org",
            "retrieve_score": "abc",
        }
    )
    assert result["code"] == 400
    assert "retrieve_score" in result["msg"]


def test_retrieve_score_out_of_range_returns_400():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(
        {
            "entities": "北京分行",
            "entity_type": "org",
            "retrieve_score": 1.5,
        }
    )
    assert result["code"] == 400
    assert "retrieve_score" in result["msg"]


def test_industry_requires_vector_config():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run({"entities": "金融业", "entity_type": "industry"})
    assert result["code"] == 400
    assert "vector_store" in result["msg"]


def test_industry_requires_index_name():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    inputs = _industry_inputs()
    inputs["index_config"] = [{"index_name": "", "top_k": 1}]
    result = main.run(inputs)
    assert result["code"] == 400
    assert "index_config[0].index_name" in result["msg"]


def test_org_local_exact_match_with_hierarchy():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(
        {
            "entities": "北京分行",
            "entity_type": "org",
            "org_id_type": "org_id_8",
            "include_hierarchy": "yes",
        }
    )
    assert_response_shape(result)
    assert result["code"] == 200
    assert result["data"]["entity_type"] == "ORG"
    item = result["data"]["normalized"][0]
    assert item["source"] == "北京分行"
    assert item["id"] == "01500000"
    assert item["name"] == "北京分行"
    assert item["level"] == "2"
    extra = json.loads(item["extra"])
    assert extra["parent"] == {"id": "00000001", "name": "浦发银行", "level": "1"}
    assert extra["children"] == [
        {"id": "01510100", "name": "北京分行海淀区支行", "level": "3"},
        {"id": "01510200", "name": "北京分行朝阳支行", "level": "3"},
    ]


def test_org_alias_match_returns_same_standard_name():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(
        {
            "entities": "北分",
            "entity_type": "org",
            "org_id_type": "org_id_8",
            "include_hierarchy": "no",
        }
    )
    item = result["data"]["normalized"][0]
    assert item["source"] == "北分"
    assert item["id"] == "01500000"
    assert item["name"] == "北京分行"
    assert item["extra"] == ""


def test_org_vector_fallback_hits_mock_record():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(
        {
            "entities": "京城分行",
            "entity_type": "org",
            "org_id_type": "org_id_8",
            "include_hierarchy": "yes",
            "vector_store": dict(MOCK_VECTOR_STORE),
            "embedding_service": dict(MOCK_EMBEDDING_SERVICE),
            "index_config": [{"index_name": "mock-index", "top_k": 3}],
        }
    )
    item = result["data"]["normalized"][0]
    assert item["source"] == "京城分行"
    assert item["id"] == "01500000"
    assert item["name"] == "北京分行"
    assert json.loads(item["extra"])["parent"]["name"] == "浦发银行"


def test_org_vector_fallback_respects_org_id_type():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(
        {
            "entities": "徐州开发机构",
            "entity_type": "org",
            "org_id_type": "org_id_4",
            "include_hierarchy": "yes",
            "vector_store": dict(MOCK_VECTOR_STORE),
            "embedding_service": dict(MOCK_EMBEDDING_SERVICE),
            "index_config": [{"index_name": "mock-index", "top_k": 3}],
        }
    )
    item = result["data"]["normalized"][0]
    assert item["source"] == "徐州开发机构"
    assert item["id"] == "1113"
    assert item["name"] == "南京分行-徐州开发区支行"
    extra = json.loads(item["extra"])
    assert extra["parent"] == {"id": "1110", "name": "南京分行", "level": "2"}


def test_org_parent_not_found_returns_empty_object():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(
        {
            "entities": "未知上级机构",
            "entity_type": "org",
            "org_id_type": "org_id_8",
            "include_hierarchy": "yes",
            "vector_store": dict(MOCK_VECTOR_STORE),
            "embedding_service": dict(MOCK_EMBEDDING_SERVICE),
            "index_config": [{"index_name": "mock-index", "top_k": 3}],
        }
    )
    item = result["data"]["normalized"][0]
    assert item["source"] == "未知上级机构"
    assert item["id"] == "09990000"
    assert json.loads(item["extra"])["parent"] == {}


def test_org_unknown_entity_keeps_empty_id_and_empty_hierarchy():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(
        {
            "entities": "完全不存在的机构名",
            "entity_type": "org",
            "include_hierarchy": "yes",
        }
    )
    item = result["data"]["normalized"][0]
    assert item["source"] == "完全不存在的机构名"
    assert item["name"] == "完全不存在的机构名"
    assert item["id"] == ""
    assert item["level"] == ""
    assert json.loads(item["extra"]) == {"parent": {}, "children": []}


def test_industry_success_returns_unified_structure():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(_industry_inputs())
    assert result["code"] == 200
    assert result["data"]["entity_type"] == "INDUSTRY"
    item = result["data"]["normalized"][0]
    assert item == {
        "source": "金融业",
        "id": "1231456",
        "name": "金融业",
        "level": "",
        "extra": "",
    }


def test_industry_unknown_entity_returns_empty_fields():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(_industry_inputs("未知行业"))
    item = result["data"]["normalized"][0]
    assert item["source"] == "未知行业"
    assert item["id"] == ""
    assert item["name"] == "未知行业"
    assert item["level"] == ""
    assert item["extra"] == ""


def test_multiple_entities_preserve_order():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run(
        {
            "entities": "北京分行,北分,完全不存在的机构名",
            "entity_type": "org",
            "include_hierarchy": "no",
        }
    )
    sources = [item["source"] for item in result["data"]["normalized"]]
    names = [item["name"] for item in result["data"]["normalized"]]
    ids = [item["id"] for item in result["data"]["normalized"]]
    assert sources == ["北京分行", "北分", "完全不存在的机构名"]
    assert names == ["北京分行", "北京分行", "完全不存在的机构名"]
    assert ids == ["01500000", "01500000", ""]


def test_runtime_exception_returns_500(monkeypatch):
    main = load_operator_main(MOCK_OPERATOR_DIR)

    def raise_error(*args, **kwargs):
        raise RuntimeError("simulated error")

    monkeypatch.setattr(main, "normalize_entities", raise_error)
    result = main.run({"entities": "北京分行", "entity_type": "org"})
    assert result["code"] == 500
    assert "simulated error" in result["msg"]
    assert result["data"]["entity_type"] == "ORG"
    assert result["data"]["normalized"] == []


def test_output_keys_match_operator_yml():
    main = load_operator_main(MOCK_OPERATOR_DIR)
    result = main.run({"entities": "北京分行", "entity_type": "org"})
    assert result["code"] == 200
    assert sorted(result["data"].keys()) == sorted(output_param_ids(MOCK_OPERATOR_DIR))


def test_operator_yml_matches_prod_interface():
    mock_yml = load_operator_yml(MOCK_OPERATOR_DIR)
    prod_yml = load_operator_yml(PROD_OPERATOR_DIR)
    assert mock_yml["input_params"] == prod_yml["input_params"]
    assert mock_yml["output_params"] == prod_yml["output_params"]


def test_operator_yml_has_no_scene_and_has_new_params():
    operator_yml = load_operator_yml(MOCK_OPERATOR_DIR)
    input_ids = [item["param_id"] for item in operator_yml["input_params"]]
    assert "scene" not in input_ids
    assert input_ids[:4] == ["entities", "entity_type", "org_id_type", "include_hierarchy"]
