"""data_merger automated tests.

Run: uv run pytest operators_test/data_merger_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import json
from pathlib import Path

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("data_merger_1_0_0", ROOT_DIR)


def _build_valid_inputs() -> dict:
    return {
        "data_sources": [
            {
                "source_id": "knowledge_base_qa",
                "records": [
                    {
                        "id": "doc_001",
                        "relevance": 0.92,
                        "raw": json.dumps(
                            {
                                "doc_title": "信用卡申请流程",
                                "content": "信用卡申请需要提交身份证、收入证明等材料...",
                                "score": 0.92,
                                "content_no": "doc_001",
                            },
                            ensure_ascii=False,
                        ),
                    },
                    {
                        "id": "doc_002",
                        "relevance": 0.85,
                        "raw": json.dumps(
                            {
                                "doc_title": "信用卡额度调整",
                                "content": "信用卡额度可通过手机银行申请调整...",
                                "score": 0.85,
                                "content_no": "doc_002",
                            },
                            ensure_ascii=False,
                        ),
                    },
                ],
                "field_mappings": [
                    {"source_field": "doc_title", "target_field": "title"},
                    {"source_field": "content", "target_field": "text"},
                    {"source_field": "score", "target_field": "relevance_score"},
                    {"source_field": "content_no", "target_field": "doc_id"},
                ],
                "extra_fields": [
                    {"field_name": "source_table", "field_value": "knowledge_base_qa"},
                ],
            },
            {
                "source_id": "faq_index",
                "records": [
                    {
                        "id": "faq_101",
                        "relevance": 0.88,
                        "raw": json.dumps(
                            {
                                "question": "如何申请信用卡？",
                                "answer": "您可以通过手机银行、网银或柜台申请信用卡...",
                                "rank": 0.88,
                                "faq_id": "faq_101",
                            },
                            ensure_ascii=False,
                        ),
                    },
                    {
                        "id": "faq_102",
                        "relevance": 0.82,
                        "raw": json.dumps(
                            {
                                "question": "信用卡额度怎么提升？",
                                "answer": "信用卡额度提升可通过以下方式...",
                                "rank": 0.82,
                                "faq_id": "faq_102",
                            },
                            ensure_ascii=False,
                        ),
                    },
                ],
                "field_mappings": [
                    {"source_field": "question", "target_field": "title"},
                    {"source_field": "answer", "target_field": "text"},
                    {"source_field": "rank", "target_field": "relevance_score"},
                    {"source_field": "faq_id", "target_field": "doc_id"},
                ],
                "extra_fields": [
                    {"field_name": "source_table", "field_value": "faq_index"},
                ],
            },
        ],
        "merge_strategy": "concat",
        "dedup_enabled": False,
        "sort_by": "relevance_score",
        "sort_order": "desc",
        "max_results": 10,
    }


def test_data_sources_missing_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run({})
    assert_response_shape(result)
    assert result["code"] == 400
    assert "data_sources" in result["msg"]


def test_union_without_dedup_rules_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "data_sources": _build_valid_inputs()["data_sources"],
            "merge_strategy": "union",
        }
    )
    assert result["code"] == 400
    assert "dedup_rules" in result["msg"]


def test_concat_with_mapping_returns_merged_records():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(_build_valid_inputs())
    assert result["code"] == 200
    assert result["data"]["total_count"] == 4
    merged_data = result["data"]["merged_data"]
    assert isinstance(merged_data, list)
    first_record = merged_data[0]
    assert first_record["source_id"] == "knowledge_base_qa"
    parsed = json.loads(first_record["raw"])
    assert parsed["title"] == "信用卡申请流程"
    assert parsed["source_table"] == "knowledge_base_qa"


def test_union_keeps_highest_score_record():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "data_sources": [
                {
                    "source_id": "vector_search",
                    "records": [
                        {
                            "id": "doc_001",
                            "relevance": 0.86,
                            "raw": json.dumps(
                                {
                                    "doc_id": "doc_001",
                                    "title": "信用卡冻结解除",
                                    "relevance_score": 0.86,
                                },
                                ensure_ascii=False,
                            ),
                        }
                    ],
                    "field_mappings": [],
                    "extra_fields": [],
                },
                {
                    "source_id": "fulltext_search",
                    "records": [
                        {
                            "id": "doc_001",
                            "relevance": 0.91,
                            "raw": json.dumps(
                                {
                                    "doc_id": "doc_001",
                                    "title": "信用卡冻结解除",
                                    "relevance_score": 0.91,
                                },
                                ensure_ascii=False,
                            ),
                        }
                    ],
                    "field_mappings": [],
                    "extra_fields": [],
                },
            ],
            "merge_strategy": "union",
            "dedup_rules": [{"field_name": "doc_id"}],
            "dedup_keep": "highest_score",
            "score_field": "relevance_score",
        }
    )
    assert result["code"] == 200
    assert result["data"]["total_count"] == 1
    merged_record = result["data"]["merged_data"][0]
    assert merged_record["source_id"] == "fulltext_search"
    parsed = json.loads(merged_record["raw"])
    assert parsed["relevance_score"] == 0.91


def test_invalid_raw_records_returns_206_with_stats():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "data_sources": [
                {
                    "source_id": "broken_source",
                    "records": [{"id": "x", "relevance": 0.1, "raw": "{bad json"}],
                    "field_mappings": [],
                    "extra_fields": [],
                },
                {
                    "source_id": "good_source",
                    "records": [
                        {
                            "id": "doc_002",
                            "relevance": 0.8,
                            "raw": json.dumps({"doc_id": "doc_002", "title": "正常记录"}, ensure_ascii=False),
                        }
                    ],
                    "field_mappings": [],
                    "extra_fields": [],
                },
            ]
        }
    )
    assert result["code"] == 206
    assert result["data"]["total_count"] == 1
    stats = {item["source_id"]: item for item in result["data"]["source_stats"]}
    assert stats["broken_source"]["parse_errors"] == 1
    assert stats["broken_source"]["output_count"] == 0


def test_output_keys_match_operator_yml():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(_build_valid_inputs())
    assert result["code"] == 200
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))


def test_intersect_keeps_common_records():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "data_sources": [
                {
                    "source_id": "source_a",
                    "records": [
                        {
                            "id": "doc_001",
                            "relevance": 0.9,
                            "raw": json.dumps({"doc_id": "doc_001", "title": "A"}, ensure_ascii=False),
                        },
                        {
                            "id": "doc_002",
                            "relevance": 0.8,
                            "raw": json.dumps({"doc_id": "doc_002", "title": "B"}, ensure_ascii=False),
                        },
                    ],
                    "field_mappings": [],
                    "extra_fields": [],
                },
                {
                    "source_id": "source_b",
                    "records": [
                        {
                            "id": "doc_001",
                            "relevance": 0.85,
                            "raw": json.dumps({"doc_id": "doc_001", "title": "A"}, ensure_ascii=False),
                        },
                        {
                            "id": "doc_003",
                            "relevance": 0.7,
                            "raw": json.dumps({"doc_id": "doc_003", "title": "C"}, ensure_ascii=False),
                        },
                    ],
                    "field_mappings": [],
                    "extra_fields": [],
                },
            ],
            "merge_strategy": "intersect",
            "dedup_rules": [{"field_name": "doc_id"}],
        }
    )
    assert result["code"] == 200
    assert result["data"]["total_count"] == 1  # doc_001 is common, dedup keeps one
    parsed = json.loads(result["data"]["merged_data"][0]["raw"])
    assert parsed["doc_id"] == "doc_001"


def test_dedup_keep_first():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "data_sources": [
                {
                    "source_id": "s1",
                    "records": [
                        {
                            "id": "r1",
                            "relevance": 0.9,
                            "raw": json.dumps({"doc_id": "x", "score": 10}, ensure_ascii=False),
                        },
                        {
                            "id": "r2",
                            "relevance": 0.8,
                            "raw": json.dumps({"doc_id": "x", "score": 20}, ensure_ascii=False),
                        },
                    ],
                    "field_mappings": [],
                    "extra_fields": [],
                },
            ],
            "dedup_enabled": True,
            "dedup_rules": [{"field_name": "doc_id"}],
            "dedup_keep": "first",
        }
    )
    assert result["code"] == 200
    assert result["data"]["total_count"] == 1
    parsed = json.loads(result["data"]["merged_data"][0]["raw"])
    assert parsed["score"] == 10  # first occurrence


def test_dedup_keep_last():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "data_sources": [
                {
                    "source_id": "s1",
                    "records": [
                        {
                            "id": "r1",
                            "relevance": 0.9,
                            "raw": json.dumps({"doc_id": "x", "score": 10}, ensure_ascii=False),
                        },
                        {
                            "id": "r2",
                            "relevance": 0.8,
                            "raw": json.dumps({"doc_id": "x", "score": 20}, ensure_ascii=False),
                        },
                    ],
                    "field_mappings": [],
                    "extra_fields": [],
                },
            ],
            "dedup_enabled": True,
            "dedup_rules": [{"field_name": "doc_id"}],
            "dedup_keep": "last",
        }
    )
    assert result["code"] == 200
    assert result["data"]["total_count"] == 1
    parsed = json.loads(result["data"]["merged_data"][0]["raw"])
    assert parsed["score"] == 20  # last occurrence


def test_max_results_truncation():
    main = load_operator_main(OPERATOR_DIR)
    inputs = _build_valid_inputs()
    inputs["max_results"] = 2
    result = main.run(inputs)
    assert result["code"] == 200
    assert result["data"]["total_count"] == 2


def test_sort_ascending():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "data_sources": [
                {
                    "source_id": "s1",
                    "records": [
                        {"id": "r1", "relevance": 0.9, "raw": json.dumps({"score": 30}, ensure_ascii=False)},
                        {"id": "r2", "relevance": 0.5, "raw": json.dumps({"score": 10}, ensure_ascii=False)},
                        {"id": "r3", "relevance": 0.7, "raw": json.dumps({"score": 20}, ensure_ascii=False)},
                    ],
                    "field_mappings": [],
                    "extra_fields": [],
                },
            ],
            "sort_by": "score",
            "sort_order": "asc",
        }
    )
    assert result["code"] == 200
    scores = [json.loads(r["raw"])["score"] for r in result["data"]["merged_data"]]
    assert scores == [10, 20, 30]


def test_dedup_enabled_with_concat():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "data_sources": [
                {
                    "source_id": "s1",
                    "records": [
                        {"id": "r1", "relevance": 0.9, "raw": json.dumps({"doc_id": "x"}, ensure_ascii=False)},
                    ],
                    "field_mappings": [],
                    "extra_fields": [],
                },
                {
                    "source_id": "s2",
                    "records": [
                        {"id": "r2", "relevance": 0.8, "raw": json.dumps({"doc_id": "x"}, ensure_ascii=False)},
                    ],
                    "field_mappings": [],
                    "extra_fields": [],
                },
            ],
            "merge_strategy": "concat",
            "dedup_enabled": True,
            "dedup_rules": [{"field_name": "doc_id"}],
            "dedup_keep": "first",
        }
    )
    assert result["code"] == 200
    assert result["data"]["total_count"] == 1
    assert result["data"]["dedup_removed"] == 1


def test_compound_dedup_rules():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "data_sources": [
                {
                    "source_id": "s1",
                    "records": [
                        {"id": "r1", "relevance": 0.9, "raw": json.dumps({"a": "1", "b": "1"}, ensure_ascii=False)},
                        {"id": "r2", "relevance": 0.8, "raw": json.dumps({"a": "1", "b": "2"}, ensure_ascii=False)},
                    ],
                    "field_mappings": [],
                    "extra_fields": [],
                },
                {
                    "source_id": "s2",
                    "records": [
                        {"id": "r3", "relevance": 0.7, "raw": json.dumps({"a": "1", "b": "1"}, ensure_ascii=False)},
                    ],
                    "field_mappings": [],
                    "extra_fields": [],
                },
            ],
            "merge_strategy": "union",
            "dedup_rules": [{"field_name": "a"}, {"field_name": "b"}],
            "dedup_keep": "first",
        }
    )
    assert result["code"] == 200
    assert result["data"]["total_count"] == 2  # (1,1) and (1,2)


def test_raw_non_object_returns_parse_error_in_stats():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "data_sources": [
                {
                    "source_id": "s1",
                    "records": [
                        {"id": "r1", "relevance": 0.9, "raw": "[1, 2, 3]"},
                        {"id": "r2", "relevance": 0.8, "raw": '"a string"'},
                    ],
                    "field_mappings": [],
                    "extra_fields": [],
                },
            ],
        }
    )
    assert result["code"] == 200
    assert result["data"]["total_count"] == 0
    stats = result["data"]["source_stats"][0]
    assert stats["parse_errors"] == 2


def test_duplicate_source_id_returns_400():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "data_sources": [
                {
                    "source_id": "dup",
                    "records": [{"id": "r1", "relevance": 0.9, "raw": json.dumps({"x": 1}, ensure_ascii=False)}],
                    "field_mappings": [],
                    "extra_fields": [],
                },
                {
                    "source_id": "dup",
                    "records": [{"id": "r2", "relevance": 0.8, "raw": json.dumps({"x": 2}, ensure_ascii=False)}],
                    "field_mappings": [],
                    "extra_fields": [],
                },
            ],
        }
    )
    assert result["code"] == 400
    assert "不能重复" in result["msg"]


def test_sort_with_missing_field_puts_records_last():
    main = load_operator_main(OPERATOR_DIR)
    result = main.run(
        {
            "data_sources": [
                {
                    "source_id": "s1",
                    "records": [
                        {"id": "r1", "relevance": 0.9, "raw": json.dumps({"score": 30}, ensure_ascii=False)},
                        {"id": "r2", "relevance": 0.5, "raw": json.dumps({"name": "no_score"}, ensure_ascii=False)},
                        {"id": "r3", "relevance": 0.7, "raw": json.dumps({"score": 10}, ensure_ascii=False)},
                    ],
                    "field_mappings": [],
                    "extra_fields": [],
                },
            ],
            "sort_by": "score",
            "sort_order": "desc",
        }
    )
    assert result["code"] == 200
    merged_data = result["data"]["merged_data"]
    assert len(merged_data) == 3
    # Records with score field should come first (sorted desc), missing field last
    assert json.loads(merged_data[0]["raw"])["score"] == 30
    assert json.loads(merged_data[1]["raw"])["score"] == 10
    assert "score" not in json.loads(merged_data[2]["raw"])
