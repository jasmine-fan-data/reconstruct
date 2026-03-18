import base64
import json
import re
import time
from typing import Any

from log import logger

AES_KEY_BASE64 = "YOGzIwUprLGuknUriwkVyw=="
SUPPORTED_DRIVERS = {"mysql", "goldendb"}
ALLOWED_PREFIXES = ("select", "with")
FORBIDDEN_SQL_PATTERNS = [
    re.compile(r";"),
    re.compile(r"--"),
    re.compile(r"/\*"),
    re.compile(r"#"),
    re.compile(
        r"\b(insert|update|delete|replace|merge|create|alter|drop|truncate|grant|revoke|commit|rollback|savepoint|call|show|desc|describe|explain|use|set|sleep|benchmark|load_file)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\binto\s+(outfile|dumpfile)\b", re.IGNORECASE),
    re.compile(r"\bload\s+data\b", re.IGNORECASE),
]
TABLE_PATTERN = re.compile(
    r"\b(?:from|join)\s+((?:(?:`[^`]+`|\w+)\.)?(?:`[^`]+`|\w+))",
    re.IGNORECASE,
)
CTE_PATTERN = re.compile(r"\bwith\s+([a-zA-Z_][\w]*)\s+as\s*\(", re.IGNORECASE)
NAMED_PARAM_PATTERN = re.compile(r":([a-zA-Z_]\w*)")
STRING_LITERAL_PATTERN = re.compile(r"'(?:[^'\\]|\\.)*'")
WHERE_CLAUSE_PATTERN = re.compile(
    r"\bwhere\b(?P<where_body>.*?)(?=\bgroup\s+by\b|\border\s+by\b|\bhaving\b|\blimit\b|\bunion\b|$)",
    re.IGNORECASE | re.DOTALL,
)
WHERE_NON_PARAM_VALUE_PATTERN = re.compile(
    r"""(
        (?:=|<>|!=|>=|<=|<|>)\s*            # comparison operator
        (?:\d+(?:\.\d+)?\b|true\b|false\b)  # numeric/boolean literal
    )
    |
    (?:\bin\s*\(\s*\d)                      # IN (1,2,3) style
    """,
    re.IGNORECASE | re.VERBOSE,
)


class ParamValidationError(ValueError):
    pass


class SqlValidationError(ValueError):
    pass


class LicenseDecodeError(ValueError):
    pass


PARAM_TYPE_CASTERS = {
    "string": lambda value: "" if value is None else str(value),
    "integer": lambda value: int(str(value)),
    "float": lambda value: float(str(value)),
    "boolean": lambda value: str(value).strip().lower() in {"true", "1", "yes", "y"},
    "null": lambda value: None,
    "json": lambda value: json.loads(str(value)),
}


def _import_crypto():
    try:
        from Crypto.Cipher import AES  # type: ignore
        from Crypto.Util.Padding import unpad  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise LicenseDecodeError("缺少 license 解码依赖 Crypto，请在运行环境安装 pycryptodome") from exc
    return AES, unpad


def _import_pymysql():
    try:
        import pymysql  # type: ignore
        from pymysql.cursors import DictCursor  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise RuntimeError("缺少数据库驱动依赖 pymysql，请在运行环境安装 pymysql") from exc
    return pymysql, DictCursor


def _normalize_identifier(value: str) -> str:
    return value.strip().strip("`").lower()


def _extract_username_password(decoded_license: dict[str, Any]) -> tuple[str, str]:
    """从 license 解码结果中提取数据库用户名和密码。

    约定: license 载荷必须包含 ``db_user`` 和 ``db_password`` 两个字段。
    """
    username = decoded_license.get("db_user")
    password = decoded_license.get("db_password")
    if not username or not password:
        raise LicenseDecodeError("license 解码成功，但未获取到 db_user 或 db_password 字段")
    return str(username), str(password)


def _normalize_allowed_tables(allowed_tables: list[dict[str, Any]]) -> set[tuple[str, str]]:
    normalized = set()
    for item in allowed_tables:
        if not isinstance(item, dict):
            raise ParamValidationError("query_policy.allowed_tables 必须是对象数组")
        table = str(item.get("table") or "").strip()
        if not table:
            raise ParamValidationError("query_policy.allowed_tables 中 table 不能为空")
        schema = str(item.get("schema") or "").strip()
        normalized.add((_normalize_identifier(schema), _normalize_identifier(table)))
    return normalized


def _extract_tables(sql_text: str, default_schema: str) -> list[dict[str, str]]:
    tables = []
    seen = set()
    cte_names = {_normalize_identifier(name) for name in CTE_PATTERN.findall(sql_text)}
    for raw_ref in TABLE_PATTERN.findall(sql_text):
        cleaned = raw_ref.replace("`", "").strip()
        if not cleaned:
            continue
        if "." in cleaned:
            schema, table = cleaned.split(".", 1)
        else:
            schema, table = default_schema, cleaned
        normalized_table = _normalize_identifier(table)
        if normalized_table in cte_names:
            continue
        item = {
            "schema": _normalize_identifier(schema),
            "table": normalized_table,
        }
        key = (item["schema"], item["table"])
        if key not in seen:
            seen.add(key)
            tables.append(item)
    return tables


def _validate_sql(sql_text: str, allowed_tables: set[tuple[str, str]], default_schema: str) -> list[dict[str, str]]:
    stripped = sql_text.strip()
    if not stripped:
        raise SqlValidationError("sql_text 不能为空")
    if not stripped.lower().startswith(ALLOWED_PREFIXES):
        raise SqlValidationError("仅允许执行 SELECT 或 WITH ... SELECT 查询")

    for pattern in FORBIDDEN_SQL_PATTERNS:
        if pattern.search(stripped):
            raise SqlValidationError("SQL 包含不被允许的语法或关键字")

    tables = _extract_tables(stripped, default_schema)
    if not tables:
        raise SqlValidationError("未能从 SQL 中识别访问表，请检查 SQL 是否符合支持范围")

    for item in tables:
        table_key = (item["schema"], item["table"])
        table_only_key = ("", item["table"])
        if table_key not in allowed_tables and table_only_key not in allowed_tables:
            raise SqlValidationError(f"访问了未授权表: {item['schema']}.{item['table']}")
    return tables


def _validate_db_config(db_config: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(db_config, dict):
        raise ParamValidationError("db_config 必须是对象")
    driver = str(db_config.get("driver") or "").strip().lower()
    host = str(db_config.get("host") or "").strip()
    database = str(db_config.get("database") or "").strip()
    license_text = str(db_config.get("license") or "").strip()
    charset = str(db_config.get("charset") or "utf8mb4").strip() or "utf8mb4"
    port = db_config.get("port")

    if driver not in SUPPORTED_DRIVERS:
        raise ParamValidationError("db_config.driver 仅支持 mysql 或 goldendb")
    if not host:
        raise ParamValidationError("db_config.host 不能为空")
    if not database:
        raise ParamValidationError("db_config.database 不能为空")
    if not license_text:
        raise ParamValidationError("db_config.license 不能为空")
    if not isinstance(port, int) or not (1 <= port <= 65535):
        raise ParamValidationError("db_config.port 必须是 1-65535 的整数")

    return {
        "driver": driver,
        "host": host,
        "port": port,
        "database": database,
        "license": license_text,
        "charset": charset,
    }


def _validate_query_policy(query_policy: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(query_policy, dict):
        raise ParamValidationError("query_policy 必须是对象")
    allowed_tables = query_policy.get("allowed_tables")
    if not isinstance(allowed_tables, list) or not allowed_tables:
        raise ParamValidationError("query_policy.allowed_tables 不能为空，且必须是数组")

    max_rows = query_policy.get("max_rows", 200)
    timeout_seconds = query_policy.get("timeout_seconds", 30)
    max_field_length = query_policy.get("max_field_length", 2000)

    if not isinstance(max_rows, int) or not (1 <= max_rows <= 1000):
        raise ParamValidationError("query_policy.max_rows 必须是 1-1000 的整数")
    if not isinstance(timeout_seconds, int) or not (1 <= timeout_seconds <= 120):
        raise ParamValidationError("query_policy.timeout_seconds 必须是 1-120 的整数")
    if not isinstance(max_field_length, int) or not (1 <= max_field_length <= 10000):
        raise ParamValidationError("query_policy.max_field_length 必须是 1-10000 的整数")

    return {
        "allowed_tables": allowed_tables,
        "max_rows": max_rows,
        "timeout_seconds": timeout_seconds,
        "max_field_length": max_field_length,
    }


def _normalize_query_params(query_params: Any) -> dict[str, Any]:
    if query_params is None:
        return {}
    if not isinstance(query_params, list):
        raise ParamValidationError("query_params 必须是数组")

    normalized = {}
    for item in query_params:
        if not isinstance(item, dict):
            raise ParamValidationError("query_params 中每个元素都必须是对象")
        param_name = str(item.get("param_name") or "").strip()
        param_type = str(item.get("param_type") or "string").strip().lower()
        param_value = item.get("param_value", "")
        if not param_name:
            raise ParamValidationError("query_params 中 param_name 不能为空")
        if param_type not in PARAM_TYPE_CASTERS:
            raise ParamValidationError("query_params.param_type 仅支持 string/integer/float/boolean/null/json")
        try:
            normalized[param_name] = PARAM_TYPE_CASTERS[param_type](param_value)
        except Exception as exc:
            raise ParamValidationError(f"query_params 参数类型转换失败: {param_name}") from exc
    return normalized


def _convert_named_params(sql_text: str) -> str:
    """将 ``:param_name`` 风格占位符转换为 pymysql 的 ``%(param_name)s`` 格式。"""
    return NAMED_PARAM_PATTERN.sub(r"%(\1)s", sql_text)


def _check_param_consistency(sql_text: str, query_params: dict[str, Any]) -> None:
    """校验 SQL 中的命名占位符与 query_params 键的一致性。

    Args:
        sql_text: 使用 ``:param_name`` 占位符的原始 SQL。
        query_params: 经 ``_normalize_query_params`` 转换后的参数字典。

    Raises:
        ParamValidationError: 占位符与参数不匹配时抛出。
    """
    placeholders = set(NAMED_PARAM_PATTERN.findall(sql_text))
    if not placeholders:
        raise ParamValidationError("SQL 必须至少使用 1 个命名参数占位符 :param_name")
    param_keys = set(query_params.keys())
    missing = placeholders - param_keys
    unused = param_keys - placeholders
    if missing:
        raise ParamValidationError(f"SQL 中引用了未提供的参数: {', '.join(sorted(missing))}")
    if unused:
        raise ParamValidationError(f"query_params 中存在未被 SQL 使用的参数: {', '.join(sorted(unused))}")


def _check_where_clause_parameterized(sql_text: str) -> None:
    """检测 WHERE 子句中是否存在直接写死的非参数化值。

    目标是强制用户使用参数化 SQL（``:param_name``），避免在 WHERE 中直接写字符串/数字/布尔值。

    注意:
        - 字符串字面量由 ``_check_string_literals`` 负责拦截。
        - 这里额外拦截数值/布尔字面量，但只针对 WHERE 子句，避免误伤 LIMIT/OFFSET 等位置。
        - 允许 ``IS NULL`` / ``IS NOT NULL``（不视为“写死值”）。
    """
    match = WHERE_CLAUSE_PATTERN.search(sql_text)
    if not match:
        return
    where_body = match.group("where_body") or ""

    # 移除参数占位符，避免把 ":1" 之类误判；再移除 "is null" 这种允许模式。
    scrubbed = NAMED_PARAM_PATTERN.sub("", where_body)
    scrubbed = re.sub(r"\bis\s+not\s+null\b|\bis\s+null\b", "", scrubbed, flags=re.IGNORECASE)

    if WHERE_NON_PARAM_VALUE_PATTERN.search(scrubbed):
        raise SqlValidationError("WHERE 子句中检测到非参数化的字面量值，请使用 :param_name 进行参数绑定")


def _check_string_literals(sql_text: str) -> None:
    """检测 SQL 中是否包含非参数化的字符串字面量（单引号包裹）。

    Raises:
        SqlValidationError: 检测到字符串字面量时抛出。
    """
    matches = STRING_LITERAL_PATTERN.findall(sql_text)
    if matches:
        raise SqlValidationError(
            f"SQL 中检测到字符串字面量 {matches[0]}，请使用参数化占位符 :param_name 代替直接拼接"
        )


def _build_connection_kwargs(
    db_config: dict[str, Any],
    username: str,
    password: str,
    timeout_seconds: int,
) -> dict[str, Any]:
    pymysql, DictCursor = _import_pymysql()
    return {
        "client": pymysql,
        "connect_kwargs": {
            "host": db_config["host"],
            "port": db_config["port"],
            "user": username,
            "password": password,
            "database": db_config["database"],
            "charset": db_config["charset"],
            "cursorclass": DictCursor,
            "connect_timeout": timeout_seconds,
            "read_timeout": timeout_seconds,
            "write_timeout": timeout_seconds,
        },
    }


def _truncate_value(value: Any, max_field_length: int) -> tuple[Any, bool]:
    if isinstance(value, str) and len(value) > max_field_length:
        return value[:max_field_length], True
    return value, False


def _serialize_cell_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def decrypt_license(license_b64: str) -> dict:
    """
    使用 AES-ECB 模式解密 License 字符串
    Args:
        license_b64: Base64 编码的加密 License 字符串
    """
    try:
        AES, unpad = _import_crypto()
        encrypted_bytes = base64.b64decode(license_b64)
        aes_key = base64.b64decode(AES_KEY_BASE64)
        cipher = AES.new(aes_key, AES.MODE_ECB)
        decrypted = unpad(cipher.decrypt(encrypted_bytes), AES.block_size, style="pkcs7")
        decoded_json = base64.b64decode(decrypted).decode("utf-8")
        decoded_dict = json.loads(decoded_json)
        if not isinstance(decoded_dict, dict):
            raise LicenseDecodeError("license 解码结果不是对象")
        return decoded_dict
    except LicenseDecodeError:
        raise
    except Exception as exc:
        raise LicenseDecodeError(f"License 解密失败: {exc}") from exc


def _sanitize_message(message: str, secrets: list[str]) -> str:
    """将消息中可能出现的敏感字符串替换为 ``***``。"""
    for secret in secrets:
        if secret and secret in message:
            message = message.replace(secret, "***")
    return message


def execute_query(
    db_config: dict[str, Any],
    sql_text: str,
    query_params: dict[str, Any] | None,
    query_policy: dict[str, Any],
) -> dict[str, Any]:
    """执行受控的只读数据库查询并返回结构化结果。

    Args:
        db_config: 数据库连接配置。
        sql_text: 使用 ``:param_name`` 占位符的单条只读 SQL。
        query_params: 参数绑定列表（原始数组格式）。
        query_policy: 查询约束策略。

    Returns:
        包含 rows/columns/row_count 等字段的结构化结果字典。

    Raises:
        ParamValidationError: 参数校验失败。
        SqlValidationError: SQL 安全校验失败。
        LicenseDecodeError: license 解码失败。
        RuntimeError: 数据库连接或执行失败。
    """
    username, password = "", ""
    try:
        validated_db_config = _validate_db_config(db_config)
        validated_query_policy = _validate_query_policy(query_policy)
        normalized_query_params = _normalize_query_params(query_params)

        allowed_tables = _normalize_allowed_tables(validated_query_policy["allowed_tables"])
        tables = _validate_sql(sql_text, allowed_tables, validated_db_config["database"])
        _check_string_literals(sql_text)
        _check_where_clause_parameterized(sql_text)
        _check_param_consistency(sql_text, normalized_query_params)

        executable_sql = _convert_named_params(sql_text)

        decoded_license = decrypt_license(validated_db_config["license"])
        username, password = _extract_username_password(decoded_license)

        connection_meta = _build_connection_kwargs(
            validated_db_config,
            username,
            password,
            validated_query_policy["timeout_seconds"],
        )
        pymysql = connection_meta["client"]
        connect_kwargs = connection_meta["connect_kwargs"]

        start = time.perf_counter()
        truncated = False
        with pymysql.connect(**connect_kwargs) as conn:
            with conn.cursor() as cursor:
                cursor.execute(executable_sql, normalized_query_params)
                fetched_rows = cursor.fetchmany(validated_query_policy["max_rows"] + 1)
                if len(fetched_rows) > validated_query_policy["max_rows"]:
                    truncated = True
                    fetched_rows = fetched_rows[: validated_query_policy["max_rows"]]

                columns = []
                if cursor.description:
                    for index, desc in enumerate(cursor.description):
                        columns.append(
                            {
                                "column_name": str(desc[0]),
                                "column_type": str(desc[1]),
                                "column_index": index,
                            }
                        )

        rows = []
        for row_index, row in enumerate(fetched_rows):
            cells = []
            for column in columns:
                raw_value = row.get(column["column_name"])
                serialized_value = _serialize_cell_value(raw_value)
                normalized_value, value_truncated = _truncate_value(
                    serialized_value,
                    validated_query_policy["max_field_length"],
                )
                if value_truncated:
                    truncated = True
                cells.append(
                    {
                        "column_name": column["column_name"],
                        "column_index": column["column_index"],
                        "value": normalized_value,
                        "is_null": raw_value is None,
                    }
                )
            rows.append({"row_index": row_index, "cells": cells})

        execution_time_ms = int((time.perf_counter() - start) * 1000)
        return {
            "rows": rows,
            "columns": columns,
            "row_count": len(rows),
            "truncated": truncated,
            "execution_time_ms": execution_time_ms,
            "driver": validated_db_config["driver"],
            "database": validated_db_config["database"],
            "tables": tables,
        }
    except (ParamValidationError, SqlValidationError, LicenseDecodeError):
        logger.exception("execute_query 校验阶段失败")
        raise
    except Exception as exc:
        safe_msg = _sanitize_message(str(exc), [username, password])
        logger.error("execute_query 数据库执行失败: %s", safe_msg)
        raise RuntimeError(f"数据库查询执行失败: {safe_msg}") from None
