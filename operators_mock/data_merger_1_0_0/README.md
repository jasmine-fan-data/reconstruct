## 1. 基本信息

算子名称：数据合并算子

算子编号：data_merger

## 2. 功能概述

对多路数据源进行字段映射和合并处理，支持 concat（拼接）、union（并集去重）、intersect（交集）三种合并策略。可对每路数据独立执行字段映射以统一 schema，然后按指定策略合并、去重、排序，输出统一格式的结果。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `data_sources` | array | 是 | 无 | - | 数据源列表，每项包含一路数据及其映射规则 |
| `merge_strategy` | string | 否 | `concat` | concat / union / intersect | 合并策略 |
| `dedup_enabled` | boolean | 否 | `false` | - | 是否启用去重 |
| `dedup_rules` | array | 否 | `[]` | - | 去重依据字段列表，多字段时联合去重 |
| `dedup_keep` | string | 否 | `first` | first / last / highest_score | 去重时保留策略 |
| `score_field` | string | 否 | 空 | - | 分值字段名，用于 `highest_score` 去重和排序 |
| `sort_by` | string | 否 | 空 | - | 排序字段名，为空则不排序 |
| `sort_order` | string | 否 | `desc` | asc / desc | 排序方向 |
| `max_results` | integer | 否 | `0` | >=0 | 最终输出的最大记录数，0 表示不限制 |

`data_sources` 中每项的结构如下：

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `source_id` | string | 是 | 无 | 数据源唯一标识，用于溯源和日志记录 |
| `records` | array | 是 | 无 | 数据内容，每项包含 `id`、`relevance`、`raw` |
| `field_mappings` | array | 否 | `[]` | 字段映射规则列表 |
| `extra_fields` | array | 否 | `[]` | 附加字段列表 |

`records` 中每项的结构如下：

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `id` | string | 否 | 空字符串 | 原始记录唯一标识 |
| `relevance` | float | 否 | `0` | 原始记录相关度 |
| `raw` | string | 是 | 无 | 原始记录的 JSON 字符串 |

`field_mappings` 中每项的结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `source_field` | string | 是 | 原始字段名 |
| `target_field` | string | 是 | 映射后的目标字段名 |

`extra_fields` 中每项的结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `field_name` | string | 是 | 需要补充的字段名 |
| `field_value` | string | 是 | 需要补充的字段值 |

`dedup_rules` 中每项的结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `field_name` | string | 是 | 去重依据的字段名，基于映射完成后结果对象 |

输入参数示例：

```json
{
  "data_sources": [
    {
      "source_id": "knowledge_base_qa",
      "records": [
        {
          "id": "doc_001",
          "relevance": 0.92,
          "raw": "{\"doc_title\": \"信用卡申请流程\", \"content\": \"信用卡申请需要提交身份证、收入证明等材料...\"}"
        }
      ],
      "field_mappings": [
        {"source_field": "doc_title", "target_field": "title"},
        {"source_field": "content", "target_field": "text"}
      ]
    },
    {
      "source_id": "faq_index",
      "records": [
        {
          "id": "faq_101",
          "relevance": 0.88,
          "raw": "{\"question\": \"如何申请信用卡？\", \"answer\": \"您可以通过手机银行申请...\"}"
        }
      ],
      "field_mappings": [
        {"source_field": "question", "target_field": "title"},
        {"source_field": "answer", "target_field": "text"}
      ]
    }
  ],
  "merge_strategy": "concat",
  "dedup_enabled": true,
  "dedup_rules": [{"field_name": "title"}],
  "dedup_keep": "highest_score",
  "score_field": "relevance_score",
  "sort_by": "relevance_score",
  "sort_order": "desc",
  "max_results": 10
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `merged_data` | array | 合并后的数据列表 |
| `total_count` | integer | 合并后的总记录数 |
| `source_stats` | array | 各数据源的统计信息 |
| `dedup_removed` | integer | 去重移除的记录数 |

`merged_data` 中每项的结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `source_id` | string | 数据来源标识 |
| `id` | string | 原始记录唯一标识，直接透传 |
| `relevance` | float | 原始记录相关度，直接透传 |
| `raw` | string | 映射、补充字段后的 JSON 字符串 |

`source_stats` 中每项的结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `source_id` | string | 数据源标识 |
| `input_count` | integer | 该数据源的原始记录数 |
| `output_count` | integer | 该数据源在最终结果中的记录数 |
| `parse_errors` | integer | raw 解析失败的记录数 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "merged_data": [
      {
        "source_id": "knowledge_base_qa",
        "id": "doc_001",
        "relevance": 0.92,
        "raw": "{\"title\": \"信用卡申请流程\", \"text\": \"信用卡申请需要提交身份证...\"}"
      }
    ],
    "total_count": 1,
    "source_stats": [
      {
        "source_id": "knowledge_base_qa",
        "input_count": 1,
        "output_count": 1,
        "parse_errors": 0
      }
    ],
    "dedup_removed": 0
  }
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import json
from data_merger_1_0_0.main import run


if __name__ == "__main__":
    demo_input = {
        "data_sources": [
            {
                "source_id": "table_a",
                "records": [
                    {
                        "id": "001",
                        "relevance": 0.9,
                        "raw": "{\"title\": \"文档A\", \"content\": \"内容A\"}"
                    }
                ],
                "field_mappings": []
            }
        ],
        "merge_strategy": "concat",
        "sort_by": "relevance",
        "sort_order": "desc"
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

本算子不适用 `llm_service` 等公共服务字段，使用自定义的数据合并和去重逻辑。
本算子仅处理数据合并、去重、排序等操作，无需调用外部 LLM 服务。

**合并策略说明**：

| 策略 | 说明 |
| --- | --- |
| `concat` | 简单拼接：将所有数据源的记录按顺序合并，不做去重 |
| `union` | 并集：合并所有记录，按 `dedup_rules` 自动去重（隐含启用去重） |
| `intersect` | 交集：仅保留在所有数据源中都出现的记录（按 `dedup_rules` 匹配） |

**异常处理说明**：

| 异常类型 | 状态码 | 说明 |
| --- | --- | --- |
| `ParamValidationError` | 400 | 参数校验失败，如缺少必填项、参数类型错误、参数值非法 |
| `DataMergerError` | 500 | 业务处理失败，如不支持的合并策略或去重策略 |
| 其他 `Exception` | 500 | 业务处理失败，记录异常堆栈 |

**状态码说明**：

| 状态码 | 说明 | 使用场景 |
| --- | --- | --- |
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 206 | 请求部分成功 | 部分数据源解析失败，但仍有有效结果返回 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 执行过程中发生异常或业务逻辑处理失败 |

**处理逻辑说明**：

1. 校验 `data_sources` 非空，每项包含 `source_id` 和 `records`
2. 逐源处理：解析 `records[].raw` 中的 JSON 字符串，应用 `field_mappings` 重命名字段，应用 `extra_fields` 添加附加字段
3. 按 `merge_strategy` 合并所有数据源的记录
4. 若 `dedup_enabled=true` 或 `merge_strategy=union/intersect`，按 `dedup_rules` 去重，按 `dedup_keep` 策略保留记录
5. 若 `sort_by` 非空，按指定字段和方向排序
6. 若 `max_results > 0`，截取前 N 条记录

**典型编排流水线**：

```
1. generic_knowledge_retriever (表A) → data_merger → doc_reranker
2. generic_knowledge_retriever (表B) → data_merger → doc_reranker
```

**依赖说明**：

| 库名 | 说明 |
| --- | --- |
| `json` | Python 内置库，用于 JSON 解析和序列化 |
