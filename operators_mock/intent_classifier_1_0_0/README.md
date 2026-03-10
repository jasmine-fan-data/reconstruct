# intent_classifier_1_0_0 — 意图识别算子

## 功能说明

识别用户问题意图，决定是走知识库检索还是开放域回答，用户可以配置自定义意图。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `rewritten_query` | string | 否 | 无 | - | 问题重写后的输入 | 上游传入（来自重写扩展算子） |
| `expanded_queries` | array | 否 | 无 | - | 问题扩展后的输入 | 上游传入（来自重写扩展算子） |
| `messages` | array | 是 | 无 | - | 原始输入（支持多轮会话） | 上游传入（来自用户原始对话） |
| `llm_service` | json | 是 | 无 | - | LLM 服务连接信息 | 本轮配置 |
| `intents` | array | 否 | 固定值 | - | 意图类别集合 | 本轮配置 |
| `custom_intents` | array | 否 | [] | - | 自定义意图配置列表 | 本轮配置 |

`intents` 默认可选值：

```json
["open_domain", "knowledge_base", "index_base"]
```

| 取值 | 含义 | 描述 |
| --- | --- | --- |
| `open_domain` | 开放问答 | 处理广泛的、非限定领域的通用问题 |
| `knowledge_base` | 知识问答 | 基于内部知识库与 FAQ 内容进行回答 |
| `index_base` | 指标问答 | 基于特定的业务指标进行查询和回答 |

`custom_intents` 结构：

| 字段 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `label` | string | 是 | 意图唯一标识符（英文） |
| `name` | string | 是 | 意图显示名称 |
| `description` | string | 是 | 意图描述，用于 LLM 理解 |
| `few_shots` | array | 否 | 示例问题列表（每项包含 `query`） |

## 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `intent_label` | string | 识别出的意图类型 |
| `confidence` | float | 置信度，用于决定流程分支 |

## 输入示例

```json
{
  "messages": [
    { "role": "user", "content": "我银行卡密码忘了怎么办？" },
    { "role": "assistant", "content": "请问您银行卡属于哪个银行？" },
    { "role": "user", "content": "是建设银行的" }
  ],
  "rewritten_query": "银行卡密码忘了怎么办？",
  "expanded_queries": [
    { "query": "如何重置银行卡密码" },
    { "query": "想不起来银行卡密码了" }
  ],
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "intents": ["open_domain", "knowledge_base", "index_base"],
  "custom_intents": [
    {
      "label": "product_inquiry",
      "name": "产品咨询",
      "description": "用户询问银行产品的详细信息、办理条件、收费标准等",
      "few_shots": [
        { "query": "信用卡年费是多少？" },
        { "query": "理财产品的收益率怎么样？" }
      ]
    }
  ]
}
```

## 输出示例

```json
{
  "intent_label": "knowledge_base",
  "confidence": 0.92
}
```
