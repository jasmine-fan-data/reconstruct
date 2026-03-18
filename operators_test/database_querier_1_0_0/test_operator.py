"""database_querier automated tests.

Run: uv run pytest operators_test/database_querier_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest

from operators_test.utils import load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("database_querier_1_0_0", ROOT_DIR)


def _load_modules():
    main = load_operator_main(OPERATOR_DIR)
    import core  # type: ignore

    return main, core


def _base_input() -> dict:
    return {
        "db_config": {
            "driver": "goldendb",
            "host": "127.0.0.1",
            "port": 3306,
            "database": "demo_db",
            "license": "demo-license",
            "charset": "utf8mb4",
        },
        "sql_text": "SELECT id, name FROM employees WHERE department = :department",
        "query_params": [
            {
                "param_name": "department",
                "param_type": "string",
                "param_value": "Retail",
            }
        ],
        "query_policy": {
            "allowed_tables": [{"schema": "demo_db", "table": "employees"}],
            "max_rows": 200,
            "timeout_seconds": 30,
            "max_field_length": 2000,
        },
    }


# ---------------------------------------------------------------------------
# operator.yml
# ---------------------------------------------------------------------------

def test_operator_yml_outputs_match_runtime_payload():
    output_ids = output_param_ids(OPERATOR_DIR)
    assert output_ids == [
        "rows",
        "columns",
        "row_count",
        "truncated",
        "execution_time_ms",
        "driver",
        "database",
        "tables",
    ]


# ---------------------------------------------------------------------------
# main.py entry-level parameter validation (item 9)
# ---------------------------------------------------------------------------

class TestRunParamValidation:
    """run() 入口层参数校验。"""

    def test_inputs_not_dict(self):
        main, _core = _load_modules()
        result = main.run("not a dict")
        assert result["code"] == 400
        assert "inputs 必须是对象" in result["msg"]

    def test_inputs_is_list(self):
        main, _core = _load_modules()
        result = main.run([1, 2, 3])
        assert result["code"] == 400

    def test_missing_db_config(self):
        main, _core = _load_modules()
        inp = _base_input()
        del inp["db_config"]
        result = main.run(inp)
        assert result["code"] == 400
        assert "必填项" in result["msg"]

    def test_missing_sql_text(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["sql_text"] = ""
        result = main.run(inp)
        assert result["code"] == 400
        assert "必填项" in result["msg"]

    def test_missing_query_policy(self):
        main, _core = _load_modules()
        inp = _base_input()
        del inp["query_policy"]
        result = main.run(inp)
        assert result["code"] == 400
        assert "必填项" in result["msg"]

    def test_execute_query_value_error_returns_400(self, monkeypatch):
        main, _core = _load_modules()

        def _raise_value_error(*args, **kwargs):
            raise ValueError("db_config.driver 仅支持 mysql 或 goldendb")

        monkeypatch.setattr(main, "execute_query", _raise_value_error)
        result = main.run(_base_input())
        assert result["code"] == 400

    def test_execute_query_runtime_error_returns_500(self, monkeypatch):
        main, _core = _load_modules()

        def _raise_runtime_error(*args, **kwargs):
            raise RuntimeError("数据库查询执行失败: Connection refused")

        monkeypatch.setattr(main, "execute_query", _raise_runtime_error)
        result = main.run(_base_input())
        assert result["code"] == 500


# ---------------------------------------------------------------------------
# run() happy path & truncation
# ---------------------------------------------------------------------------

class TestRunHappyPath:

    def test_run_success(self, monkeypatch):
        main, _core = _load_modules()

        monkeypatch.setattr(
            main,
            "execute_query",
            lambda db_config, sql_text, query_params, query_policy: {
                "rows": [
                    {
                        "row_index": 0,
                        "cells": [
                            {"column_name": "id", "column_index": 0, "value": "1", "is_null": False},
                            {"column_name": "name", "column_index": 1, "value": "Alice", "is_null": False},
                        ],
                    }
                ],
                "columns": [
                    {"column_name": "id", "column_type": "LONG", "column_index": 0},
                    {"column_name": "name", "column_type": "VARCHAR", "column_index": 1},
                ],
                "row_count": 1,
                "truncated": False,
                "execution_time_ms": 12,
                "driver": db_config["driver"],
                "database": db_config["database"],
                "tables": [{"schema": "demo_db", "table": "employees"}],
            },
        )

        result = main.run(_base_input())
        assert result["code"] == 200
        assert result["data"]["row_count"] == 1
        assert result["data"]["rows"][0]["cells"][1]["value"] == "Alice"

    def test_run_partial_success_when_truncated(self, monkeypatch):
        main, _core = _load_modules()

        monkeypatch.setattr(
            main,
            "execute_query",
            lambda *args, **kwargs: {
                "rows": [
                    {
                        "row_index": 0,
                        "cells": [
                            {"column_name": "id", "column_index": 0, "value": "1", "is_null": False},
                        ],
                    }
                ],
                "columns": [{"column_name": "id", "column_type": "LONG", "column_index": 0}],
                "row_count": 1,
                "truncated": True,
                "execution_time_ms": 9,
                "driver": "goldendb",
                "database": "demo_db",
                "tables": [{"schema": "demo_db", "table": "employees"}],
            },
        )

        result = main.run(_base_input())
        assert result["code"] == 206
        assert result["data"]["truncated"] is True


# ---------------------------------------------------------------------------
# SQL validation & injection protection (item 8)
# ---------------------------------------------------------------------------

class TestSqlValidation:
    """SQL 安全校验与注入防护。"""

    def _allowed(self):
        _main, core = _load_modules()
        return core, core._normalize_allowed_tables([{"schema": "demo_db", "table": "employees"}])

    def test_valid_select(self):
        core, allowed = self._allowed()
        tables = core._validate_sql("SELECT id FROM employees WHERE id = :id", allowed, "demo_db")
        assert tables == [{"schema": "demo_db", "table": "employees"}]

    def test_valid_with_cte(self):
        core, allowed = self._allowed()
        sql = (
            "WITH cte AS (SELECT id FROM employees) "
            "SELECT * FROM cte JOIN employees ON cte.id = employees.id"
        )
        tables = core._validate_sql(sql, allowed, "demo_db")
        assert tables == [{"schema": "demo_db", "table": "employees"}]

    def test_reject_delete(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="仅允许执行 SELECT"):
            core._validate_sql("DELETE FROM employees", allowed, "demo_db")

    def test_reject_insert(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="不被允许"):
            core._validate_sql("SELECT 1 FROM employees WHERE 1=1 AND (SELECT insert INTO x)", allowed, "demo_db")

    def test_reject_update(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="仅允许执行 SELECT"):
            core._validate_sql("UPDATE employees SET name = :n WHERE id = :id", allowed, "demo_db")

    def test_reject_drop(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="仅允许执行 SELECT"):
            core._validate_sql("DROP TABLE employees", allowed, "demo_db")

    def test_reject_semicolon_multi_statement(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="不被允许"):
            core._validate_sql("SELECT 1 FROM employees; DROP TABLE employees", allowed, "demo_db")

    def test_reject_double_dash_comment(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="不被允许"):
            core._validate_sql("SELECT 1 FROM employees -- malicious", allowed, "demo_db")

    def test_reject_block_comment(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="不被允许"):
            core._validate_sql("SELECT /* bypass */ 1 FROM employees", allowed, "demo_db")

    def test_reject_hash_comment(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="不被允许"):
            core._validate_sql("SELECT 1 FROM employees # comment", allowed, "demo_db")

    def test_reject_into_outfile(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="不被允许"):
            core._validate_sql("SELECT * FROM employees INTO OUTFILE '/tmp/x'", allowed, "demo_db")

    def test_reject_into_dumpfile(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="不被允许"):
            core._validate_sql("SELECT * FROM employees INTO DUMPFILE '/tmp/x'", allowed, "demo_db")

    def test_reject_load_data(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="不被允许"):
            core._validate_sql("SELECT 1 FROM employees WHERE load data LOCAL INFILE", allowed, "demo_db")

    def test_reject_sleep(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="不被允许"):
            core._validate_sql("SELECT sleep(5) FROM employees", allowed, "demo_db")

    def test_reject_benchmark(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="不被允许"):
            core._validate_sql("SELECT benchmark(1000000, MD5(:x)) FROM employees", allowed, "demo_db")

    def test_reject_load_file(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="不被允许"):
            core._validate_sql("SELECT load_file('/etc/passwd') FROM employees", allowed, "demo_db")

    def test_reject_unauthorized_table(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="未授权表"):
            core._validate_sql("SELECT * FROM salaries", allowed, "demo_db")

    def test_reject_union_unauthorized_table(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="未授权表"):
            core._validate_sql(
                "SELECT id FROM employees UNION SELECT password FROM users",
                allowed,
                "demo_db",
            )

    def test_reject_subquery_unauthorized_table(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="未授权表"):
            core._validate_sql(
                "SELECT * FROM employees WHERE id IN (SELECT emp_id FROM salaries)",
                allowed,
                "demo_db",
            )

    def test_reject_join_unauthorized_table(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="未授权表"):
            core._validate_sql(
                "SELECT e.id FROM employees e JOIN departments d ON e.dept_id = d.id",
                allowed,
                "demo_db",
            )

    def test_reject_empty_sql(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="不能为空"):
            core._validate_sql("", allowed, "demo_db")

    def test_reject_whitespace_only_sql(self):
        core, allowed = self._allowed()
        with pytest.raises(core.SqlValidationError, match="不能为空"):
            core._validate_sql("   ", allowed, "demo_db")


# ---------------------------------------------------------------------------
# String literal detection
# ---------------------------------------------------------------------------

class TestStringLiteralDetection:

    def test_reject_string_literal_in_where(self):
        _main, core = _load_modules()
        with pytest.raises(core.SqlValidationError, match="字符串字面量"):
            core._check_string_literals("SELECT id FROM employees WHERE name = 'admin'")

    def test_reject_string_literal_empty(self):
        _main, core = _load_modules()
        with pytest.raises(core.SqlValidationError, match="字符串字面量"):
            core._check_string_literals("SELECT id FROM employees WHERE name = ''")

    def test_accept_parameterized_sql(self):
        _main, core = _load_modules()
        core._check_string_literals("SELECT id FROM employees WHERE name = :name AND age > :age")


# ---------------------------------------------------------------------------
# Named param conversion & consistency
# ---------------------------------------------------------------------------

class TestNamedParamConversion:

    def test_convert_single_param(self):
        _main, core = _load_modules()
        result = core._convert_named_params("SELECT * FROM t WHERE col = :name")
        assert result == "SELECT * FROM t WHERE col = %(name)s"

    def test_convert_multiple_params(self):
        _main, core = _load_modules()
        result = core._convert_named_params(
            "SELECT * FROM t WHERE a = :x AND b > :y ORDER BY :z"
        )
        assert "%(x)s" in result
        assert "%(y)s" in result
        assert "%(z)s" in result

    def test_no_params_unchanged(self):
        _main, core = _load_modules()
        sql = "SELECT COUNT(*) FROM t"
        assert core._convert_named_params(sql) == sql

    def test_consistency_missing_param(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="未提供的参数"):
            core._check_param_consistency(
                "SELECT * FROM t WHERE a = :x AND b = :y",
                {"x": 1},
            )

    def test_consistency_all_present(self):
        _main, core = _load_modules()
        core._check_param_consistency(
            "SELECT * FROM t WHERE a = :x AND b = :y",
            {"x": 1, "y": 2},
        )

    def test_consistency_unused_param_no_error(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="未被 SQL 使用"):
            core._check_param_consistency(
                "SELECT * FROM t WHERE a = :x",
                {"x": 1, "extra": 2},
            )

    def test_consistency_require_at_least_one_param(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="至少使用 1 个"):
            core._check_param_consistency(
                "SELECT * FROM t",
                {},
            )


class TestWhereClauseParameterized:

    def test_reject_numeric_literal_in_where(self):
        _main, core = _load_modules()
        with pytest.raises(core.SqlValidationError, match="WHERE 子句"):
            core._check_where_clause_parameterized("SELECT id FROM t WHERE age >= 18")

    def test_reject_boolean_literal_in_where(self):
        _main, core = _load_modules()
        with pytest.raises(core.SqlValidationError, match="WHERE 子句"):
            core._check_where_clause_parameterized("SELECT id FROM t WHERE is_active = true")

    def test_reject_in_list_numeric_literal(self):
        _main, core = _load_modules()
        with pytest.raises(core.SqlValidationError, match="WHERE 子句"):
            core._check_where_clause_parameterized("SELECT id FROM t WHERE status IN (1, 2, 3)")

    def test_accept_is_null(self):
        _main, core = _load_modules()
        core._check_where_clause_parameterized("SELECT id FROM t WHERE deleted_at IS NULL")

    def test_accept_parameterized_where(self):
        _main, core = _load_modules()
        core._check_where_clause_parameterized("SELECT id FROM t WHERE age >= :min_age AND is_active = :active")


# ---------------------------------------------------------------------------
# db_config validation
# ---------------------------------------------------------------------------

class TestDbConfigValidation:

    def test_reject_unsupported_driver(self):
        _main, core = _load_modules()
        cfg = {"driver": "postgres", "host": "h", "port": 3306, "database": "d", "license": "l"}
        with pytest.raises(core.ParamValidationError, match="driver"):
            core._validate_db_config(cfg)

    def test_reject_empty_host(self):
        _main, core = _load_modules()
        cfg = {"driver": "mysql", "host": "", "port": 3306, "database": "d", "license": "l"}
        with pytest.raises(core.ParamValidationError, match="host"):
            core._validate_db_config(cfg)

    def test_reject_invalid_port_zero(self):
        _main, core = _load_modules()
        cfg = {"driver": "mysql", "host": "h", "port": 0, "database": "d", "license": "l"}
        with pytest.raises(core.ParamValidationError, match="port"):
            core._validate_db_config(cfg)

    def test_reject_invalid_port_too_high(self):
        _main, core = _load_modules()
        cfg = {"driver": "mysql", "host": "h", "port": 99999, "database": "d", "license": "l"}
        with pytest.raises(core.ParamValidationError, match="port"):
            core._validate_db_config(cfg)

    def test_reject_port_string(self):
        _main, core = _load_modules()
        cfg = {"driver": "mysql", "host": "h", "port": "3306", "database": "d", "license": "l"}
        with pytest.raises(core.ParamValidationError, match="port"):
            core._validate_db_config(cfg)

    def test_reject_empty_database(self):
        _main, core = _load_modules()
        cfg = {"driver": "mysql", "host": "h", "port": 3306, "database": "", "license": "l"}
        with pytest.raises(core.ParamValidationError, match="database"):
            core._validate_db_config(cfg)

    def test_reject_empty_license(self):
        _main, core = _load_modules()
        cfg = {"driver": "mysql", "host": "h", "port": 3306, "database": "d", "license": ""}
        with pytest.raises(core.ParamValidationError, match="license"):
            core._validate_db_config(cfg)

    def test_reject_non_dict(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="必须是对象"):
            core._validate_db_config("not a dict")

    def test_accept_valid_config(self):
        _main, core = _load_modules()
        result = core._validate_db_config(
            {"driver": "mysql", "host": "h", "port": 3306, "database": "d", "license": "l"}
        )
        assert result["driver"] == "mysql"
        assert result["charset"] == "utf8mb4"


# ---------------------------------------------------------------------------
# query_params normalization
# ---------------------------------------------------------------------------

class TestQueryParamsNormalization:

    def test_normalize_all_types(self):
        _main, core = _load_modules()
        params = core._normalize_query_params(
            [
                {"param_name": "s", "param_type": "string", "param_value": "hello"},
                {"param_name": "i", "param_type": "integer", "param_value": "42"},
                {"param_name": "f", "param_type": "float", "param_value": "3.14"},
                {"param_name": "b", "param_type": "boolean", "param_value": "true"},
                {"param_name": "n", "param_type": "null", "param_value": "anything"},
                {"param_name": "j", "param_type": "json", "param_value": '{"a":1}'},
            ]
        )
        assert params == {
            "s": "hello",
            "i": 42,
            "f": 3.14,
            "b": True,
            "j": {"a": 1},
            "n": None,
        }

    def test_none_returns_empty(self):
        _main, core = _load_modules()
        assert core._normalize_query_params(None) == {}

    def test_reject_non_list(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="必须是数组"):
            core._normalize_query_params({"key": "val"})

    def test_reject_non_dict_element(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="必须是对象"):
            core._normalize_query_params(["not_a_dict"])

    def test_reject_empty_param_name(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="param_name 不能为空"):
            core._normalize_query_params([{"param_name": "", "param_type": "string", "param_value": "x"}])

    def test_reject_unsupported_type(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="param_type"):
            core._normalize_query_params([{"param_name": "a", "param_type": "date", "param_value": "2024-01-01"}])

    def test_reject_type_cast_failure(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="类型转换失败"):
            core._normalize_query_params([{"param_name": "a", "param_type": "integer", "param_value": "not_int"}])


# ---------------------------------------------------------------------------
# query_policy validation
# ---------------------------------------------------------------------------

class TestQueryPolicyValidation:

    def test_reject_max_rows_over_limit(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="max_rows"):
            core._validate_query_policy({
                "allowed_tables": [{"schema": "", "table": "t"}],
                "max_rows": 1001,
            })

    def test_reject_max_rows_zero(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="max_rows"):
            core._validate_query_policy({
                "allowed_tables": [{"schema": "", "table": "t"}],
                "max_rows": 0,
            })

    def test_reject_timeout_over_limit(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="timeout_seconds"):
            core._validate_query_policy({
                "allowed_tables": [{"schema": "", "table": "t"}],
                "timeout_seconds": 121,
            })

    def test_reject_max_field_length_over_limit(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="max_field_length"):
            core._validate_query_policy({
                "allowed_tables": [{"schema": "", "table": "t"}],
                "max_field_length": 10001,
            })

    def test_reject_empty_allowed_tables(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="allowed_tables"):
            core._validate_query_policy({"allowed_tables": []})

    def test_reject_non_dict(self):
        _main, core = _load_modules()
        with pytest.raises(core.ParamValidationError, match="必须是对象"):
            core._validate_query_policy("not a dict")

    def test_defaults(self):
        _main, core = _load_modules()
        result = core._validate_query_policy({"allowed_tables": [{"schema": "", "table": "t"}]})
        assert result["max_rows"] == 200
        assert result["timeout_seconds"] == 30
        assert result["max_field_length"] == 2000


# ---------------------------------------------------------------------------
# License decryption
# ---------------------------------------------------------------------------

class TestLicenseDecryption:

    def test_roundtrip_with_fixed_fields(self):
        _main, core = _load_modules()
        try:
            from Crypto.Cipher import AES  # type: ignore
            from Crypto.Util.Padding import pad  # type: ignore
        except Exception:
            pytest.skip("pycryptodome not installed")

        payload = {"db_user": "test_user", "db_password": "test_pass"}
        payload_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        encoded_payload = base64.b64encode(payload_bytes)
        aes_key = base64.b64decode(core.AES_KEY_BASE64)
        cipher = AES.new(aes_key, AES.MODE_ECB)
        license_text = base64.b64encode(
            cipher.encrypt(pad(encoded_payload, AES.block_size, style="pkcs7"))
        ).decode("utf-8")

        decoded = core.decrypt_license(license_text)
        assert decoded["db_user"] == "test_user"
        assert decoded["db_password"] == "test_pass"

    def test_extract_username_password(self):
        _main, core = _load_modules()
        username, password = core._extract_username_password(
            {"db_user": "alice", "db_password": "secret123"}
        )
        assert username == "alice"
        assert password == "secret123"

    def test_extract_missing_user_raises(self):
        _main, core = _load_modules()
        with pytest.raises(core.LicenseDecodeError, match="db_user"):
            core._extract_username_password({"db_password": "secret123"})

    def test_extract_missing_password_raises(self):
        _main, core = _load_modules()
        with pytest.raises(core.LicenseDecodeError, match="db_user.*db_password"):
            core._extract_username_password({"db_user": "alice"})


# ---------------------------------------------------------------------------
# Data serialization helpers
# ---------------------------------------------------------------------------

class TestDataHelpers:

    def test_serialize_cell_value_none(self):
        _main, core = _load_modules()
        assert core._serialize_cell_value(None) == ""

    def test_serialize_cell_value_dict(self):
        _main, core = _load_modules()
        assert core._serialize_cell_value({"a": 1}) == '{"a": 1}'

    def test_serialize_cell_value_list(self):
        _main, core = _load_modules()
        assert core._serialize_cell_value([1, 2]) == "[1, 2]"

    def test_serialize_cell_value_string(self):
        _main, core = _load_modules()
        assert core._serialize_cell_value("hello") == "hello"

    def test_serialize_cell_value_int(self):
        _main, core = _load_modules()
        assert core._serialize_cell_value(42) == "42"

    def test_truncate_value_under_limit(self):
        _main, core = _load_modules()
        val, truncated = core._truncate_value("short", 100)
        assert val == "short"
        assert truncated is False

    def test_truncate_value_over_limit(self):
        _main, core = _load_modules()
        val, truncated = core._truncate_value("a" * 200, 50)
        assert len(val) == 50
        assert truncated is True

    def test_truncate_value_non_string_unchanged(self):
        _main, core = _load_modules()
        val, truncated = core._truncate_value(12345, 3)
        assert val == 12345
        assert truncated is False


# ---------------------------------------------------------------------------
# Table extraction edge cases
# ---------------------------------------------------------------------------

class TestTableExtraction:

    def test_multi_join(self):
        _main, core = _load_modules()
        tables = core._extract_tables(
            "SELECT * FROM a JOIN b ON a.id = b.id JOIN c ON b.id = c.id",
            "db",
        )
        names = {t["table"] for t in tables}
        assert names == {"a", "b", "c"}

    def test_schema_qualified(self):
        _main, core = _load_modules()
        tables = core._extract_tables("SELECT * FROM other_db.my_table", "default_db")
        assert tables == [{"schema": "other_db", "table": "my_table"}]

    def test_backtick_quoted(self):
        _main, core = _load_modules()
        tables = core._extract_tables("SELECT * FROM `my_schema`.`my_table`", "db")
        assert tables == [{"schema": "my_schema", "table": "my_table"}]

    def test_cte_excluded(self):
        _main, core = _load_modules()
        tables = core._extract_tables(
            "WITH tmp AS (SELECT 1 FROM real_table) SELECT * FROM tmp JOIN real_table ON 1=1",
            "db",
        )
        names = [t["table"] for t in tables]
        assert "tmp" not in names
        assert "real_table" in names

    def test_deduplication(self):
        _main, core = _load_modules()
        tables = core._extract_tables(
            "SELECT * FROM employees e1 JOIN employees e2 ON e1.id = e2.manager_id",
            "db",
        )
        assert len(tables) == 1


# ---------------------------------------------------------------------------
# Credential sanitization
# ---------------------------------------------------------------------------

class TestCredentialSanitization:

    def test_sanitize_message(self):
        _main, core = _load_modules()
        msg = core._sanitize_message(
            "Access denied for user 'admin' with password 'secret123'",
            ["admin", "secret123"],
        )
        assert "admin" not in msg
        assert "secret123" not in msg
        assert "***" in msg

    def test_sanitize_empty_secrets(self):
        _main, core = _load_modules()
        original = "some error message"
        assert core._sanitize_message(original, ["", None]) == original
