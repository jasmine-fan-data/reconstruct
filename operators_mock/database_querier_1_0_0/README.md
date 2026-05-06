## 1. 基本信息

算子名称：数据库查询算子

算子编号：database_querier

## 2. 功能概述

受控执行 MySQL/GoldenDB 只读查询，返回结构化结果。SQL 使用 `:param_name` 占位符进行参数化查询，算子内部自动转换，可防止 SQL 注入攻击。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `db_config` | object | 是 | 无 | - | 数据库连接配置 |
| `sql_text` | string | 是 | 无 | - | 单条只读 SQL 语句，仅支持 SELECT / WITH...SELECT |
| `query_params` | array | 否 | `[]` | - | 参数化查询绑定列表 |
| `query_policy` | object | 是 | 无 | - | 查询安全与结果控制策略 |

`db_config` 子结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `host` | string | 是 | 数据库主机地址 |
| `port` | integer | 是 | 数据库端口，范围 1～65535 |
| `database` | string | 是 | 数据库名称 |
| `license` | string | 是 | 数据库访问许可证（AES 加密），解码后载荷必须包含 `db_user` 和 `db_password` 字段 |
| `charset` | string | 否 | `utf8mb4` | 数据库连接字符集 |

`query_params` 中每项的结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `param_name` | string | 是 | SQL 绑定参数名称 |
| `param_type` | string | 是 | 参数类型：`string` / `integer` / `float` / `boolean` / `null` / `json` |
| `param_value` | string | 是 | 参数值，统一使用字符串传入 |

`query_policy` 子结构如下：

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `allowed_tables` | array | 是 | 无 | 允许访问的表白名单 |
| `max_rows` | integer | 否 | `200` | 最大返回行数，范围 1～1000 |
| `timeout_seconds` | integer | 否 | `30` | 查询超时时间（秒），范围 1～120 |
| `max_field_length` | integer | 否 | `2000` | 单字段最大返回长度，范围 1～10000 |

`allowed_tables` 中每项的结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `schema` | string | 否 | schema 名称，可为空 |
| `table` | string | 是 | 允许访问的表名 |

输入参数示例：

```json
{
  "db_config": {
    "host": "172.18.132.71",
    "port": 3306,
    "database": "znwd",
    "license": "U2++FjvUHFX5SVUPTjXsMNWBRu7T1/YuoQ//pRiorNV2k7kv4FGLltg5ZNP/nTl8J6weWrZBkUICOzTMyopnllWhheU783nuZs60rv8mWyE=",
    "charset": "utf8mb4"
  },
  "sql_text": "select id, name from znwd.qa_eval_task where status = :status and start_time > :start_time limit 3",
  "query_params": [
    {"param_name": "status", "param_type": "string", "param_value": "COMPLETED"},
    {"param_name": "start_time", "param_type": "string", "param_value": "2026-01-15 00:00:00"}
  ],
  "query_policy": {
    "allowed_tables": [{"schema": "znwd", "table": "qa_eval_task"}],
    "max_rows": 200,
    "timeout_seconds": 30,
    "max_field_length": 2000
  }
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `rows` | array | 查询返回的结果行数组 |
| `columns` | array | 返回列信息 |
| `row_count` | integer | 查询返回的行数 |
| `truncated` | boolean | 结果是否发生截断 |
| `execution_time_ms` | integer | 查询执行耗时（毫秒） |
| `database` | string | 实际查询的数据库名称 |
| `tables` | array | SQL 实际访问到的表列表 |

`rows` 中每项的结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `row_index` | integer | 结果行序号 |
| `cells` | array | 结果行单元格数组 |

`cells` 中每项的结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `column_name` | string | 列名 |
| `column_index` | integer | 列序号 |
| `value` | string | 单元格值，统一输出为字符串 |
| `is_null` | boolean | 原始数据库值是否为 null |

`columns` 中每项的结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `column_name` | string | 列名 |
| `column_type` | string | 数据库返回的列类型 |
| `column_index` | integer | 列序号 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "rows": [
      {
        "row_index": 0,
        "cells": [
          {"column_name": "id", "column_index": 0, "value": "1001", "is_null": false},
          {"column_name": "name", "column_index": 1, "value": "张三", "is_null": false}
        ]
      }
    ],
    "columns": [
      {"column_name": "id", "column_type": 3, "column_index": 0},
      {"column_name": "name", "column_type": 253, "column_index": 1}
    ],
    "row_count": 1,
    "truncated": false,
    "execution_time_ms": 45,
    "database": "znwd",
    "tables": [{"schema": "znwd", "table": "qa_eval_task"}]
  }
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import json
from database_querier_1_0_0.main import run


if __name__ == "__main__":
    demo_input = {
        "db_config": {
            "host": "172.18.132.71",
            "port": 3306,
            "database": "znwd",
            "license": "U2++FjvUHFX5SVUPTjXsMNWBRu7T1/YuoQ//pRiorNV2k7kv4FGLltg5ZNP/nTl8J6weWrZBkUICOzTMyopnllWhheU783nuZs60rv8mWyE=",
            "charset": "utf8mb4"
        },
        "sql_text": "select id, name from znwd.qa_eval_task where status = :status limit 3",
        "query_params": [
            {"param_name": "status", "param_type": "string", "param_value": "COMPLETED"}
        ],
        "query_policy": {
            "allowed_tables": [{"schema": "znwd", "table": "qa_eval_task"}],
            "max_rows": 200,
            "timeout_seconds": 30,
            "max_field_length": 2000
        }
    }

    out = run(demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```
.
├── README.md
├── core.py
├── main.py
├── operator.yml
└── response.py
```

**公共服务说明**：

本算子不适用 `llm_service` 等公共服务字段，使用自定义的 `db_config` 数据库连接配置。

**安全特性**：

1. **参数化查询**：强制使用 `:param_name` 占位符，WHERE 子句中禁止直接写死字符串/数值字面量
2. **表白名单**：`query_policy.allowed_tables` 限制 SQL 只能访问指定的表
3. **只读限制**：仅允许 SELECT 和 WITH...SELECT 语句，禁止 INSERT/UPDATE/DELETE 等操作
4. **SQL 关键字过滤**：自动拦截危险关键字和注释符号，防止 SQL 注入
5. **结果截断**：超过 `max_rows` 的结果自动截断，并标记 `truncated=true`

**License 解码说明**：

- 不暴露 `user/password` 入参，统一通过 `license` 解码
- 解码流程：`Base64 -> AES-ECB -> Base64 -> JSON`
- 解码后的字典必须包含 `db_user` 和 `db_password` 两个字段

**异常处理说明**：

| 异常类型 | 状态码 | 说明 |
| --- | --- | --- |
| `ValueError` (ParamValidationError) | 400 | 参数校验失败，如缺少必填项、license 解码失败 |
| `ValueError` (SqlValidationError) | 400 | SQL 安全校验失败，如访问未授权表、WHERE 子句含字面量 |
| `ValueError` (LicenseDecodeError) | 400 | license 解码失败 |
| `RuntimeError` | 500 | 数据库连接或执行失败 |
| 其他 `Exception` | 500 | 业务处理失败，记录异常堆栈 |

**状态码说明**：

| 状态码 | 说明 | 使用场景 |
| --- | --- | --- |
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 206 | 请求部分成功 | 查询执行成功但结果被截断 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或 SQL 安全校验失败 |
| 500 | 业务处理失败 | 数据库连接失败或执行异常 |

**处理逻辑说明**：

1. 校验 `db_config`、`sql_text`、`query_policy` 必填项
2. 解码 license 获取数据库用户名和密码
3. 校验 SQL 语法和安全性（只允许 SELECT/WITH SELECT、表白名单校验、禁止字面量）
4. 校验命名占位符与 `query_params` 的一致性
5. 建立数据库连接，执行参数化查询
6. 按 `max_rows` 截断结果，按 `max_field_length` 截断字段
7. 组装结构化返回结果

**依赖说明**：

| 库名 | 说明 |
| --- | --- |
| pymysql | MySQL 数据库驱动 |
| pycryptodome | License AES 解码依赖 |
