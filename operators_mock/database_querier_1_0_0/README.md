#### 数据库查询算子

**算子名称：** `database_querier`

**功能说明：** 轻量通用的数据库查询算子，用于在编排流程中受控地访问外部 `mysql`、`goldendb` 数据源，执行常见的只读查询并返回结构化结果。

**能力边界：**

- 支持：单次同步查询、单条 `SELECT`、单条 `WITH ... SELECT`、参数化查询、结果裁剪。
- 不支持：写操作、DDL、DCL、事务、存储过程、临时表、变量赋值、多语句、文件导入导出、流式返回、多结果集。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| ------ | ---- | -------- | ------ | -------- | ---- | ---- |
| `db_config` | object | 是 | 无 | - | 数据库连接配置 | 本轮配置 |
| `sql_text` | string | 是 | 无 | 单条 `SELECT` / `WITH ... SELECT` | 待执行的 SQL 语句 | 本轮配置 |
| `query_params` | array | 否 | `[]` | 固定结构对象数组 | SQL 参数绑定列表 | 本轮配置 |
| `query_policy` | object | 是 | 无 | - | 查询约束策略 | 本轮配置 |

**db_config 结构说明：**

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
| ------ | ---- | -------- | ------ | ---- |
| `driver` | string | 是 | 无 | 数据源逻辑类型，取值 `mysql/goldendb` |
| `host` | string | 是 | 无 | 数据库主机地址 |
| `port` | int | 是 | 无 | 数据库端口 |
| `database` | string | 是 | 无 | 数据库名称 |
| `license` | string | 是 | 无 | 数据库访问许可证，用于解码真实凭据 |
| `charset` | string | 否 | `utf8mb4` | 连接字符集 |

**query_policy 结构说明：**

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
| ------ | ---- | -------- | ------ | ---- |
| `allowed_tables` | array | 是 | 无 | 表白名单，元素结构为 `{ "schema": "...", "table": "..." }` |
| `max_rows` | int | 否 | `200` | 最大返回行数，允许范围 `1-1000` |
| `timeout_seconds` | int | 否 | `30` | 查询超时时间 |
| `max_field_length` | int | 否 | `2000` | 单字段最大返回长度，允许范围 `1-10000` |

**license 解码说明：**

- 不暴露 `user/password` 入参，统一通过 `license` 解码。
- `decrypt_license()` 解码流程：`Base64 -> AES-ECB -> Base64 -> JSON`。
- 解码后的字典**必须**包含 `db_user` 和 `db_password` 两个字段（固定字段名约定）。

**输入示例：**

```json
{
  "db_config": {
    "driver": "goldendb",
    "host": "21.36.14.105",
    "port": 8888,
    "database": "applet_backend",
    "license": "jdlas3wb5WXDQMtK5AdCt2JaeKlcmG4c4R8EYmmBpvpCylQ7xtLFtOmP+Zyc8272"
  },
  "sql_text": "SELECT id, name, salary FROM employees WHERE department = :department AND salary > :min_salary",
  "query_params": [
    {
      "param_name": "department",
      "param_type": "string",
      "param_value": "Engineering"
    },
    {
      "param_name": "min_salary",
      "param_type": "integer",
      "param_value": "80000"
    }
  ],
  "query_policy": {
    "allowed_tables": [
      {
        "schema": "applet_backend",
        "table": "employees"
      }
    ],
    "max_rows": 200,
    "timeout_seconds": 30,
    "max_field_length": 2000
  }
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `rows` | array | 查询结果行数组，元素结构为 `{ "row_index": 0, "cells": [...] }` |
| `columns` | array | 列信息，元素结构为 `{ "column_name": "...", "column_type": "...", "column_index": 0 }` |
| `row_count` | integer | 实际返回的行数 |
| `truncated` | boolean | 是否发生截断 |
| `execution_time_ms` | integer | 执行耗时，单位毫秒 |
| `driver` | string | 实际使用的数据源逻辑类型 |
| `database` | string | 实际查询的数据库名称 |
| `tables` | array | 实际访问到的表列表 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "rows": [
      {
        "row_index": 0,
        "cells": [
          {
            "column_name": "id",
            "column_index": 0,
            "value": "101",
            "is_null": false
          },
          {
            "column_name": "name",
            "column_index": 1,
            "value": "Alice",
            "is_null": false
          },
          {
            "column_name": "salary",
            "column_index": 2,
            "value": "95000",
            "is_null": false
          }
        ]
      }
    ],
    "columns": [
      {
        "column_name": "id",
        "column_type": "LONG",
        "column_index": 0
      },
      {
        "column_name": "name",
        "column_type": "VARCHAR",
        "column_index": 1
      },
      {
        "column_name": "salary",
        "column_type": "LONG",
        "column_index": 2
      }
    ],
    "row_count": 1,
    "truncated": false,
    "execution_time_ms": 18,
    "driver": "goldendb",
    "database": "applet_backend",
    "tables": [
      {
        "schema": "applet_backend",
        "table": "employees"
      }
    ]
  }
}
```

**说明：**

- 只允许单条只读查询。
- 强制表白名单校验。
- 强制参数化执行，SQL 使用 `:param_name` 占位符，算子内部自动转换后执行，禁止直接拼接用户输入。
- 算子会校验 SQL 中的占位符与 `query_params` 的一致性，缺少参数或存在字符串字面量时会拒绝执行。
- `query_params` 采用固定字段数组，避免输入对象的动态 key。
- `rows` 采用 `row_index + cells` 固定结构，避免输出对象字段随 SQL 变化。
- `max_rows` 与 `max_field_length` 都有算子内置上限，不允许无限放大。
- 日志不得输出 `license` 或解码后的凭据。
