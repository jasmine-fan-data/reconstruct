"""generic_filter automated tests.

Run: ./.venv/bin/pytest -s operators_test/generic_filter_1_0_0/test_operator.py
"""

from __future__ import annotations

import json
from pathlib import Path

from operators_test.utils import load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("generic_filter_1_0_0", ROOT_DIR)

# ── helpers ───────────────────────────────────────────────────

_ONE_DOC = json.dumps([{"doc_id": "d1", "category": "finance", "word_count": 1500}])


def _run(inputs):
    main = load_operator_main(OPERATOR_DIR)
    return main.run(inputs)


def _load_docs(result):
    return (
        json.loads(result["data"]["filtered_docs"]),
        json.loads(result["data"]["unfiltered_docs"]),
    )


def _ids(docs):
    return [d["doc_id"] for d in docs]


def _make_input(docs_json, conditions, expression):
    return {
        "input_docs": docs_json,
        "filter_config": {"conditions": conditions, "expression": expression},
    }


# ═══════════════════════════════════════════════════════════════
#  核心逻辑 — 各操作符
# ═══════════════════════════════════════════════════════════════

class TestCoreOperators:
    """覆盖所有 12 种操作符的基本行为。"""

    DOCS = json.dumps([
        {"doc_id": "d1", "category": "finance", "word_count": 1500, "score": 0.92, "active": True, "tags": ["a", "b"]},
        {"doc_id": "d2", "category": "weather", "word_count": 300, "score": 0.45, "active": False, "tags": ["c"]},
        {"doc_id": "d3", "category": "finance", "word_count": 800, "score": 0.78, "active": True},
    ])

    def _filter(self, conditions, expression):
        return _run(_make_input(self.DOCS, conditions, expression))

    def test_eq_string(self):
        r = self._filter([{"condition_id": "c1", "field": "category", "operator": "==", "value_type": "string", "value": "finance"}], "c1")
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d1", "d3"]

    def test_ne_string(self):
        r = self._filter([{"condition_id": "c1", "field": "category", "operator": "!=", "value_type": "string", "value": "finance"}], "c1")
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d2"]

    def test_gt_integer(self):
        r = self._filter([{"condition_id": "c1", "field": "word_count", "operator": ">", "value_type": "integer", "value": "800"}], "c1")
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d1"]

    def test_lt_float(self):
        r = self._filter([{"condition_id": "c1", "field": "score", "operator": "<", "value_type": "float", "value": "0.5"}], "c1")
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d2"]

    def test_ge_integer(self):
        r = self._filter([{"condition_id": "c1", "field": "word_count", "operator": ">=", "value_type": "integer", "value": "800"}], "c1")
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d1", "d3"]

    def test_le_float(self):
        r = self._filter([{"condition_id": "c1", "field": "score", "operator": "<=", "value_type": "float", "value": "0.78"}], "c1")
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d2", "d3"]

    def test_in_array(self):
        r = self._filter([{"condition_id": "c1", "field": "category", "operator": "in", "value_type": "array", "value": '["finance", "tech"]'}], "c1")
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d1", "d3"]

    def test_not_in_array(self):
        r = self._filter([{"condition_id": "c1", "field": "category", "operator": "not_in", "value_type": "array", "value": '["finance"]'}], "c1")
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d2"]

    def test_contains_string(self):
        r = self._filter([{"condition_id": "c1", "field": "category", "operator": "contains", "value_type": "string", "value": "nan"}], "c1")
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d1", "d3"]

    def test_not_contains_string(self):
        r = self._filter([{"condition_id": "c1", "field": "category", "operator": "not_contains", "value_type": "string", "value": "nan"}], "c1")
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d2"]

    def test_contains_list_member(self):
        r = self._filter([{"condition_id": "c1", "field": "tags", "operator": "contains", "value_type": "string", "value": "a"}], "c1")
        assert r["code"] == 200
        # d3 没有 tags 字段 → 字段不存在返回 False
        assert _ids(_load_docs(r)[0]) == ["d1"]

    def test_not_contains_list_member(self):
        r = self._filter([{"condition_id": "c1", "field": "tags", "operator": "not_contains", "value_type": "string", "value": "a"}], "c1")
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d2"]

    def test_exists(self):
        r = self._filter([{"condition_id": "c1", "field": "tags", "operator": "exists", "value_type": "", "value": ""}], "c1")
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d1", "d2"]

    def test_not_exists(self):
        r = self._filter([{"condition_id": "c1", "field": "tags", "operator": "not_exists", "value_type": "", "value": ""}], "c1")
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d3"]

    def test_eq_boolean(self):
        r = self._filter([{"condition_id": "c1", "field": "active", "operator": "==", "value_type": "boolean", "value": "true"}], "c1")
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d1", "d3"]


# ═══════════════════════════════════════════════════════════════
#  核心逻辑 — 表达式组合
# ═══════════════════════════════════════════════════════════════

class TestExpressions:
    DOCS = json.dumps([
        {"doc_id": "d1", "x": 1, "y": "a"},
        {"doc_id": "d2", "x": 2, "y": "b"},
        {"doc_id": "d3", "x": 3, "y": "a"},
    ])

    def _filter(self, conditions, expression):
        return _run(_make_input(self.DOCS, conditions, expression))

    def test_and_expression(self):
        conds = [
            {"condition_id": "c1", "field": "y", "operator": "==", "value_type": "string", "value": "a"},
            {"condition_id": "c2", "field": "x", "operator": ">=", "value_type": "integer", "value": "2"},
        ]
        r = self._filter(conds, "c1 AND c2")
        assert _ids(_load_docs(r)[0]) == ["d3"]

    def test_or_expression(self):
        conds = [
            {"condition_id": "c1", "field": "x", "operator": "==", "value_type": "integer", "value": "1"},
            {"condition_id": "c2", "field": "x", "operator": "==", "value_type": "integer", "value": "3"},
        ]
        r = self._filter(conds, "c1 OR c2")
        assert _ids(_load_docs(r)[0]) == ["d1", "d3"]

    def test_not_expression(self):
        conds = [
            {"condition_id": "c1", "field": "y", "operator": "==", "value_type": "string", "value": "a"},
        ]
        r = self._filter(conds, "NOT c1")
        assert _ids(_load_docs(r)[0]) == ["d2"]

    def test_double_not(self):
        conds = [
            {"condition_id": "c1", "field": "y", "operator": "==", "value_type": "string", "value": "a"},
        ]
        r = self._filter(conds, "NOT NOT c1")
        assert _ids(_load_docs(r)[0]) == ["d1", "d3"]

    def test_grouped_expression(self):
        conds = [
            {"condition_id": "c1", "field": "y", "operator": "==", "value_type": "string", "value": "a"},
            {"condition_id": "c2", "field": "x", "operator": ">", "value_type": "integer", "value": "1"},
            {"condition_id": "c3", "field": "x", "operator": "<", "value_type": "integer", "value": "3"},
        ]
        # (y=="a") AND (x>1 OR x<3) → d1(a,1): a=T, x>1=F|x<3=T → T; d2(b,2): a=F → F; d3(a,3): a=T, x>1=T → T
        r = self._filter(conds, "c1 AND (c2 OR c3)")
        assert _ids(_load_docs(r)[0]) == ["d1", "d3"]


# ═══════════════════════════════════════════════════════════════
#  嵌套路径和数组下标
# ═══════════════════════════════════════════════════════════════

class TestFieldPaths:
    def test_nested_dot_path(self):
        docs = json.dumps([{"doc_id": "d1", "meta": {"info": {"level": 5}}}])
        r = _run(_make_input(docs, [{"condition_id": "c1", "field": "meta.info.level", "operator": ">=", "value_type": "integer", "value": "5"}], "c1"))
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d1"]

    def test_array_index_path(self):
        docs = json.dumps([
            {"doc_id": "d1", "items": [{"name": "alpha"}]},
            {"doc_id": "d2", "items": [{"name": "beta"}]},
            {"doc_id": "d3", "items": []},
        ])
        r = _run(_make_input(docs, [{"condition_id": "c1", "field": "items[0].name", "operator": "contains", "value_type": "string", "value": "alp"}], "c1"))
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d1"]

    def test_missing_nested_field_returns_false(self):
        docs = json.dumps([{"doc_id": "d1", "a": {}}, {"doc_id": "d2", "a": {"b": 10}}])
        r = _run(_make_input(docs, [{"condition_id": "c1", "field": "a.b", "operator": ">=", "value_type": "integer", "value": "5"}], "c1"))
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d2"]


# ═══════════════════════════════════════════════════════════════
#  边界情况
# ═══════════════════════════════════════════════════════════════

class TestEdgeCases:
    def test_empty_input_docs_array(self):
        """空文档数组应返回两个空数组。"""
        r = _run(_make_input("[]", [{"condition_id": "c1", "field": "x", "operator": "exists", "value_type": "", "value": ""}], "c1"))
        assert r["code"] == 200
        filtered, unfiltered = _load_docs(r)
        assert filtered == []
        assert unfiltered == []

    def test_all_docs_match(self):
        docs = json.dumps([{"doc_id": "d1", "x": 1}, {"doc_id": "d2", "x": 2}])
        r = _run(_make_input(docs, [{"condition_id": "c1", "field": "x", "operator": "exists", "value_type": "", "value": ""}], "c1"))
        assert r["code"] == 200
        filtered, unfiltered = _load_docs(r)
        assert len(filtered) == 2
        assert len(unfiltered) == 0

    def test_no_docs_match(self):
        docs = json.dumps([{"doc_id": "d1", "x": 1}, {"doc_id": "d2", "x": 2}])
        r = _run(_make_input(docs, [{"condition_id": "c1", "field": "x", "operator": "not_exists", "value_type": "", "value": ""}], "c1"))
        assert r["code"] == 200
        filtered, unfiltered = _load_docs(r)
        assert len(filtered) == 0
        assert len(unfiltered) == 2

    def test_doc_field_value_is_null(self):
        """文档字段值为 null(None) 时，比较操作应安全处理不崩溃。"""
        docs = json.dumps([{"doc_id": "d1", "x": None}])
        r = _run(_make_input(docs, [{"condition_id": "c1", "field": "x", "operator": "==", "value_type": "string", "value": "hello"}], "c1"))
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == []

    def test_type_mismatch_comparison_returns_false_not_error(self):
        """文档字段为字符串，condition 做数值大小比较时，应视为不匹配而非报错。"""
        docs = json.dumps([{"doc_id": "d1", "x": "hello"}, {"doc_id": "d2", "x": 100}])
        r = _run(_make_input(docs, [{"condition_id": "c1", "field": "x", "operator": ">=", "value_type": "integer", "value": "50"}], "c1"))
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == ["d2"]

    def test_contains_on_non_string_non_list_field(self):
        """对非 string/list 字段做 contains 应返回 False。"""
        docs = json.dumps([{"doc_id": "d1", "x": 12345}])
        r = _run(_make_input(docs, [{"condition_id": "c1", "field": "x", "operator": "contains", "value_type": "integer", "value": "123"}], "c1"))
        assert r["code"] == 200
        assert _ids(_load_docs(r)[0]) == []


# ═══════════════════════════════════════════════════════════════
#  参数校验 — 各种 400 场景
# ═══════════════════════════════════════════════════════════════

class TestParamValidation:
    def test_inputs_not_dict(self):
        r = _run("not a dict")
        assert r["code"] == 400

    def test_inputs_none(self):
        r = _run(None)
        assert r["code"] == 400

    def test_input_docs_not_string(self):
        r = _run({"input_docs": [1, 2], "filter_config": {"conditions": [], "expression": ""}})
        assert r["code"] == 400
        assert "input_docs" in r["msg"]

    def test_input_docs_malformed_json(self):
        r = _run({"input_docs": "{bad json", "filter_config": {"conditions": [{"condition_id": "c1", "field": "x", "operator": "exists", "value_type": "", "value": ""}], "expression": "c1"}})
        assert r["code"] == 400
        assert "JSON" in r["msg"]

    def test_input_docs_not_array(self):
        r = _run({"input_docs": '{"a":1}', "filter_config": {"conditions": [{"condition_id": "c1", "field": "x", "operator": "exists", "value_type": "", "value": ""}], "expression": "c1"}})
        assert r["code"] == 400

    def test_input_docs_array_element_not_object(self):
        r = _run({"input_docs": '[1, 2, 3]', "filter_config": {"conditions": [{"condition_id": "c1", "field": "x", "operator": "exists", "value_type": "", "value": ""}], "expression": "c1"}})
        assert r["code"] == 400

    def test_filter_config_missing(self):
        r = _run({"input_docs": "[]"})
        assert r["code"] == 400
        assert "filter_config" in r["msg"]

    def test_filter_config_not_dict(self):
        r = _run({"input_docs": "[]", "filter_config": "string"})
        assert r["code"] == 400

    def test_conditions_empty_array(self):
        r = _run({"input_docs": "[]", "filter_config": {"conditions": [], "expression": "c1"}})
        assert r["code"] == 400
        assert "conditions" in r["msg"]

    def test_expression_empty_string(self):
        r = _run({"input_docs": "[]", "filter_config": {"conditions": [{"condition_id": "c1", "field": "x", "operator": "exists", "value_type": "", "value": ""}], "expression": "  "}})
        assert r["code"] == 400
        assert "expression" in r["msg"]

    def test_condition_missing_operator(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "category", "value_type": "string", "value": "x"}], "c1"))
        assert r["code"] == 400
        assert "operator" in r["msg"]

    def test_condition_unsupported_operator(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "category", "operator": "regex", "value_type": "string", "value": "x"}], "c1"))
        assert r["code"] == 400
        assert "operator" in r["msg"]

    def test_condition_missing_field(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "operator": "==", "value_type": "string", "value": "x"}], "c1"))
        assert r["code"] == 400
        assert "field" in r["msg"]

    def test_duplicate_condition_id(self):
        conds = [
            {"condition_id": "c1", "field": "category", "operator": "==", "value_type": "string", "value": "a"},
            {"condition_id": "c1", "field": "category", "operator": "!=", "value_type": "string", "value": "b"},
        ]
        r = _run(_make_input(_ONE_DOC, conds, "c1"))
        assert r["code"] == 400
        assert "重复" in r["msg"]

    def test_condition_id_reserved_word_and(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "AND", "field": "category", "operator": "==", "value_type": "string", "value": "finance"}], "AND"))
        assert r["code"] == 400
        assert "保留字" in r["msg"]

    def test_condition_id_reserved_word_or_case_insensitive(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "Or", "field": "category", "operator": "==", "value_type": "string", "value": "finance"}], "Or"))
        assert r["code"] == 400
        assert "保留字" in r["msg"]

    def test_invalid_field_path_double_dot(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "a..b", "operator": "exists", "value_type": "", "value": ""}], "c1"))
        assert r["code"] == 400
        assert "字段路径" in r["msg"] or "field" in r["msg"].lower()

    def test_invalid_integer_value(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "word_count", "operator": ">=", "value_type": "integer", "value": "abc"}], "c1"))
        assert r["code"] == 400

    def test_invalid_boolean_value(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "category", "operator": "==", "value_type": "boolean", "value": "yes"}], "c1"))
        assert r["code"] == 400
        assert "boolean" in r["msg"]

    def test_invalid_array_value(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "category", "operator": "in", "value_type": "array", "value": "not json"}], "c1"))
        assert r["code"] == 400
        assert "array" in r["msg"] or "JSON" in r["msg"]

    def test_gt_operator_with_string_value_type(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "category", "operator": ">", "value_type": "string", "value": "a"}], "c1"))
        assert r["code"] == 400
        assert "value_type" in r["msg"]

    def test_in_operator_with_non_array_value_type(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "category", "operator": "in", "value_type": "string", "value": "x"}], "c1"))
        assert r["code"] == 400


# ═══════════════════════════════════════════════════════════════
#  表达式语法错误
# ═══════════════════════════════════════════════════════════════

class TestExpressionSyntaxErrors:
    def test_expression_starts_with_and(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "category", "operator": "==", "value_type": "string", "value": "finance"}], "AND c1"))
        assert r["code"] == 400

    def test_expression_trailing_operator(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "category", "operator": "==", "value_type": "string", "value": "finance"}], "c1 AND"))
        assert r["code"] == 400

    def test_expression_unmatched_paren(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "category", "operator": "==", "value_type": "string", "value": "finance"}], "(c1"))
        assert r["code"] == 400

    def test_expression_empty_parens(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "category", "operator": "==", "value_type": "string", "value": "finance"}], "()"))
        assert r["code"] == 400

    def test_expression_illegal_char(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "category", "operator": "==", "value_type": "string", "value": "finance"}], "c1 & c1"))
        assert r["code"] == 400

    def test_expression_references_unknown_id(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "category", "operator": "==", "value_type": "string", "value": "finance"}], "c1 AND c_unknown"))
        assert r["code"] == 400
        assert "condition_id" in r["msg"]


# ═══════════════════════════════════════════════════════════════
#  规范一致性
# ═══════════════════════════════════════════════════════════════

class TestSpecCompliance:
    def test_output_keys_match_operator_yml(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "category", "operator": "==", "value_type": "string", "value": "finance"}], "c1"))
        assert r["code"] == 200
        assert sorted(r["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))

    def test_response_has_code_msg_data(self):
        r = _run(_make_input(_ONE_DOC, [{"condition_id": "c1", "field": "category", "operator": "==", "value_type": "string", "value": "finance"}], "c1"))
        assert "code" in r
        assert "msg" in r
        assert "data" in r

    def test_error_response_has_code_msg_data(self):
        r = _run(None)
        assert "code" in r
        assert "msg" in r
        assert "data" in r
