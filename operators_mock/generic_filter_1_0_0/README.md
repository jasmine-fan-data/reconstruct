# generic_filter_1_0_0 — 通用过滤算子

## 功能说明

基于预设的逻辑表达式或条件规则，对输入的结构化数据或文档集合进行通用过滤。符合条件的数据将被保留并输出到指定集合，不符合条件的数据将被分离，便于下游流程对不同的数据子集进行针对性的分流与处理。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- |
| `input_docs` | string（list json） | 是 | 无 | 待过滤的结构化文档或数据对象列表 | 上游传入 |
| `filter_config` | json | 是 | 无 | 过滤规则配置信息（包含目标字段、判断操作符及设定值等逻辑表达式配置） | 本轮配置 |

## 输入示例

```json
{
  "input_docs":[
    {
      "doc_id": "doc_001",
      "title": "2023年信用卡办理指南",
      "category": "finance",
      "word_count": 1500
    },
    {
      "doc_id": "doc_002",
      "title": "今日天气与出行建议",
      "category": "weather",
      "word_count": 300
    },
    {
      "doc_id": "doc_003",
      "title": "个人信用贷款申请要求",
      "category": "finance",
      "word_count": 800
    }
  ],
  "filter_config": {
    "logic": "AND",
    "rules":[
      {
        "field": "category",
        "operator": "==",
        "value": "finance"
      },
      {
        "field": "word_count",
        "operator": ">=",
        "value": 500
      }
    ]
  }
}
```
## 输出格式

返回包含 filtered_docs（满足过滤规则的文档列表）和 unfiltered_docs（不满足过滤规则的文档列表）字段的 JSON 结果：

```json
{
  "filtered_docs":[
    {
      "doc_id": "doc_001",
      "title": "2023年信用卡办理指南",
      "category": "finance",
      "word_count": 1500
    },
    {
      "doc_id": "doc_003",
      "title": "个人信用贷款申请要求",
      "category": "finance",
      "word_count": 800
    }
  ],
  "unfiltered_docs":[
    {
      "doc_id": "doc_002",
      "title": "今日天气与出行建议",
      "category": "weather",
      "word_count": 300
    }
  ]
}
```