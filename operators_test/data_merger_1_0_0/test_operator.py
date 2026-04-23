"""data_merger_1_0_0 单元测试。

Run: uv run pytest operators_test/data_merger_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import json
from pathlib import Path

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("data_merger_1_0_0", ROOT_DIR)


def _field_mapping(index_name: str, **fields: str) -> dict:
    item = {"index_name": index_name}
    item.update(fields)
    return item


def _build_valid_inputs() -> dict:
    return {
        "retrieval_results": [
            {
                "index_name": "knowledge_base_qa",
                "raw_results": [
                    {
                        "id": "chunk_001",
                        "relevance": 0.92,
                        "raw": json.dumps(
                            {
                                "content_no": "chunk_001",
                                "content": "信用卡申请需要提交身份证、收入证明等材料...",
                                "doc_id": "doc_001",
                                "doc_name": "信用卡申请流程.pdf",
                                "corpus": "信用卡申请需要提交身份证、收入证明等材料，审批通过后方可发卡。",
                            },
                            ensure_ascii=False,
                        ),
                    }
                ],
                "error": {},
            },
            {
                "index_name": "faq_index",
                "raw_results": [
                    {
                        "id": "faq_101",
                        "relevance": 0.88,
                        "raw": json.dumps(
                            {
                                "faq_id": "faq_101",
                                "answer": "您可以通过手机银行、网银或柜台申请信用卡...",
                                "meta": {
                                    "doc_id": "faq_doc_101",
                                    "corpus": "您可以通过手机银行、网银或柜台申请信用卡，提交资料后等待审核。",
                                },
                                "faq_name": "信用卡 FAQ",
                            },
                            ensure_ascii=False,
                        ),
                    }
                ],
                "error": {},
            },
        ],
        "field_mappings": [
            _field_mapping("knowledge_base_qa", name="doc_name"),
            _field_mapping(
                "faq_index",
                content_no="faq_id",
                content="answer",
                doc_id="meta.doc_id",
                name="faq_name",
                corpus="meta.corpus",
            ),
        ],
        "merge_strategy": "concat",
        "sort_by": "score",
        "sort_order": "desc",
        "max_results": 10,
    }


def test_required_inputs_validation():
    main = load_operator_main(OPERATOR_DIR)

    result = main.run({})
    assert_response_shape(result)
    assert result["code"] == 400
    assert "retrieval_results" in result["msg"]


def test_field_mappings_accepts_optional_entries():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "retrieval_results": [{"index_name": "index_a", "raw_results": [], "error": {}}],
            "field_mappings": [],
        }
    )
    assert result["code"] == 200
    assert result["data"]["total_count"] == 0


def test_field_mappings_index_name_must_be_unique():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "retrieval_results": [{"index_name": "index_a", "raw_results": [], "error": {}}],
            "field_mappings": [
                _field_mapping("index_a", content="a"),
                _field_mapping("index_a", content="b"),
            ],
        }
    )
    assert result["code"] == 400
    assert "不能重复" in result["msg"]


def test_concat_extracts_metadata_with_hierarchical_mapping():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(_build_valid_inputs())

    assert result["code"] == 200
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))
    assert result["data"]["total_count"] == 2

    first_doc = result["data"]["candidate_docs"][0]
    second_doc = result["data"]["candidate_docs"][1]
    assert first_doc["metadata"]["name"] == "信用卡申请流程.pdf"
    assert second_doc["content_no"] == "faq_101"
    assert second_doc["metadata"]["doc_id"] == "faq_doc_101"
    assert second_doc["metadata"]["corpus"]


def test_missing_mapping_falls_back_to_same_name():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "retrieval_results": [
                {
                    "index_name": "source_a",
                    "raw_results": [
                        {
                            "id": "a1",
                            "relevance": 0.5,
                            "raw": json.dumps(
                                {
                                    "content_no": "chunk_001",
                                    "content": "默认同名读取",
                                    "doc_id": "doc_001",
                                    "name": "默认名称",
                                    "corpus": "默认上下文",
                                },
                                ensure_ascii=False,
                            ),
                        }
                    ],
                    "error": {},
                }
            ],
            "field_mappings": [_field_mapping("source_a")],
        }
    )
    assert result["code"] == 200
    doc = result["data"]["candidate_docs"][0]
    assert doc["content"] == "默认同名读取"
    assert doc["metadata"]["name"] == "默认名称"


def test_missing_fields_become_empty_strings():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "retrieval_results": [
                {
                    "index_name": "source_a",
                    "raw_results": [
                        {
                            "id": "a1",
                            "relevance": 0.5,
                            "raw": json.dumps({"content": "只有内容"}, ensure_ascii=False),
                        }
                    ],
                    "error": {},
                }
            ],
            "field_mappings": [],
        }
    )
    assert result["code"] == 200
    doc = result["data"]["candidate_docs"][0]
    assert doc["content_no"] == ""
    assert doc["metadata"]["doc_id"] == ""
    assert doc["metadata"]["name"] == ""
    assert doc["metadata"]["corpus"] == ""


def test_union_and_sort_support_metadata_paths():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "retrieval_results": [
                {
                    "index_name": "vector_search",
                    "raw_results": [
                        {
                            "id": "a1",
                            "relevance": 0.86,
                            "raw": json.dumps(
                                {
                                    "content_no": "chunk_001",
                                    "content": "信用卡冻结解除",
                                    "doc_id": "doc_001",
                                    "name": "Z 文档",
                                    "corpus": "信用卡冻结解除流程说明。",
                                },
                                ensure_ascii=False,
                            ),
                        }
                    ],
                    "error": {},
                },
                {
                    "index_name": "fulltext_search",
                    "raw_results": [
                        {
                            "id": "b1",
                            "relevance": 0.91,
                            "raw": json.dumps(
                                {
                                    "content_no": "chunk_101",
                                    "content": "信用卡冻结解除",
                                    "doc_id": "doc_001",
                                    "name": "A 文档",
                                    "corpus": "信用卡冻结解除流程说明。",
                                },
                                ensure_ascii=False,
                            ),
                        }
                    ],
                    "error": {},
                },
            ],
            "merge_strategy": "union",
            "dedup_rules": [{"field_name": "metadata.doc_id"}],
            "dedup_keep": "highest_score",
            "score_field": "score",
            "sort_by": "metadata.name",
            "sort_order": "asc",
        }
    )

    assert result["code"] == 200
    assert result["data"]["total_count"] == 1
    assert result["data"]["candidate_docs"][0]["score"] == 0.91


def test_intersect_requires_common_hit():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "retrieval_results": [
                {
                    "index_name": "source_a",
                    "raw_results": [
                        {
                            "id": "a1",
                            "relevance": 0.9,
                            "raw": json.dumps(
                                {
                                    "content_no": "x",
                                    "content": "A",
                                    "doc_id": "doc_001",
                                    "name": "A.pdf",
                                    "corpus": "AAA",
                                },
                                ensure_ascii=False,
                            ),
                        }
                    ],
                    "error": {},
                },
                {
                    "index_name": "source_b",
                    "raw_results": [],
                    "error": {},
                },
            ],
            "merge_strategy": "intersect",
            "dedup_rules": [{"field_name": "metadata.doc_id"}],
        }
    )
    assert result["code"] == 200
    assert result["data"]["total_count"] == 0


def test_source_error_and_parse_error_return_500():
    main = load_operator_main(OPERATOR_DIR)

    result = main.run(
        {
            "retrieval_results": [{"index_name": "error_index", "raw_results": [], "error": {"code": 500, "message": "超时"}}],
        }
    )
    assert result["code"] == 500

    result = main.run(
        {
            "retrieval_results": [{"index_name": "broken_source", "raw_results": [{"id": "x", "relevance": 0.1, "raw": "{bad json"}], "error": {}}],
        }
    )
    assert result["code"] == 500
    assert "原始记录解析失败" in result["msg"]


def test_invalid_dedup_field_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    inputs = _build_valid_inputs()
    inputs["merge_strategy"] = "union"
    inputs["dedup_rules"] = [{"field_name": "bad_field"}]
    result = main.run(inputs)
    assert result["code"] == 400
    assert "仅支持" in result["msg"]


def test_max_results_truncation():
    main = load_operator_main(OPERATOR_DIR)
    inputs = _build_valid_inputs()
    inputs["max_results"] = 1
    result = main.run(inputs)
    assert result["code"] == 200
    assert result["data"]["total_count"] == 1
