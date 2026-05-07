## 1. 基本信息

算子名称：意图识别算子

算子编号：intent_classifier

## 2. 功能概述

识别用户问题的意图类型，为下游检索和回答模块提供路由依据。算子支持三种内置意图：开放问答（闲聊、百科等非限定领域问题）、知识问答（银行业务咨询、操作指南等内部知识库问题）、指标问答（财务指标、统计数据等业务指标查询）。同时支持用户通过 `custom_intents` 参数自定义额外意图，并提供 Few-shot 示例增强识别准确率。内部还内置了关键词匹配规则，当检测到指标相关关键词时，会优先返回指标问答意图，提升响应速度，例如：

- 输入：`查询2023年通用设备制造业小型企业的流动资产周转率客群均值`
- 输出：`{"intent_label": "index_base", "confidence": 0.95}`

- 输入：`我银行卡密码忘了怎么办？`
- 输出：`{"intent_label": "knowledge_base", "confidence": 0.88}`

- 输入：`今天的天气怎么样？`
- 输出：`{"intent_label": "open_domain", "confidence": 0.92}`

## 3. 参数说明

### 3.1 输入参数

| 参数名            | 类型   | 是否必填 | 默认值 | 取值范围                     |     说明                                                                       |
| ----------------- | ------ | -------- | ------ | ---------------------------- | --------------------------------------------------------------------------- |
| `messages`        | array  | 是       | `[]`   | -                            | 用户消息历史，包含多轮对话上下文，每项含 `role` 和 `content` 字段               |
| `rewritten_query` | string | 否       | `""`   | -                            | 经上游算子重写后的用户问题，优先级最高                                         |
| `expanded_queries`| array  | 否       | `[]`   | -                            | 扩展问题列表，结构为 `[{"query": "..."}]` 或 `["..."]`，当无 `rewritten_query` 时取第一项作为输入 |
| `llm_service`     | object | 是       | `{}`   | -                            | 大模型连接配置，含 `base_url`、`api_key`、`model_name`                         |
| `intents`         | array  | 是       | `[]`   | 内置意图子集                 | 启用的内置意图列表，可选值：`open_domain`（开放问答，如闲聊、百科）、`knowledge_base`（知识问答，如银行业务咨询、操作指南）、`index_base`（指标问答，如财务数据、统计报表查询） |
| `custom_intents`  | array  | 否       | `[]`   | -                            | 自定义意图配置，每项含 `label`、`name`、`description`、`few_shots` 字段         |

输入参数示例：

```json
{
  "messages": [
    { "role": "user", "content": "查询2023年通用设备制造业小型企业的流动资产周转率客群均值" }
  ],
  "rewritten_query": "",
  "expanded_queries": [],
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-xxx",
    "model_name": "Qwen/Qwen3-14B"
  },
  "intents": ["open_domain", "knowledge_base", "index_base"],
  "custom_intents": [
    {
      "label": "product_inquiry",
      "name": "产品咨询",
      "description": "用户询问银行产品的详细信息、办理条件、收费标准等",
      "few_shots": [
        {"query": "信用卡年费是多少？"},
        {"query": "理财产品的收益率怎么样？"}
      ]
    }
  ]
}
```

### 3.2 输出参数

| 参数名        | 类型   | 说明                                                   |
| ------------- | ------ | ------------------------------------------------------ |
| `intent_label`| string | 识别出的意图标签，取值来自内置意图或自定义意图的 `label` |
| `confidence`  | float  | 置信度（0.0～1.0），用于下游分支决策                   |

输出参数示例：

```json
{
  "intent_label": "index_base",
  "confidence": 0.95
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import znwd_operators
import json

if __name__ == "__main__":
    demo_input = {
        "messages": [
            {"role": "user", "content": "查询2023年通用设备制造业小型企业的流动资产周转率客群均值"}
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen3-14B"
        },
        "intents": ["open_domain", "knowledge_base", "index_base"]
    }

    out = znwd_operators.run("intent_classifier_1_0_0", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```
.
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

处理逻辑说明：

1. 提取有效查询：优先使用 `rewritten_query`，其次为 `expanded_queries` 第一项，最后从 `messages` 中取最后一条 `user` 消息。
2. 关键词快速匹配：检测查询中是否包含“指标”、“周转率”、“均值”等金融指标关键词，若命中且支持 `index_base` 意图，则直接返回高置信度结果，无需调用 LLM。
3. 构建大模型提示词：根据内置意图 `intents` 和用户自定义意图 `custom_intents` 生成系统提示词，并加入 Few-shot 示例辅助分类。
4. 调用大模型分类：将用户查询及上下文发送给 `llm_service` 指定的模型，获取 JSON 格式的分类结果。
5. 结果校验与返回：确保返回的 `intent_label` 在支持列表中，否则回退为 `open_domain`，并统一封装为 `{ "intent_label": "...", "confidence": ... }` 格式。