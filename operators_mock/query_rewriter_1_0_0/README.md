# query_rewriter_1_0_0 — 重写扩展算子

## 功能说明

对用户输入进行重写（多轮对话指代消歧），提高检索准确率；同时对问题进行扩展，提升召回率。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `messages` | json | 是 | 无 | - | 原始输入（支持多轮会话） | 上游传入（来自用户原始对话） |
| `llm_service` | json | 是 | 无 | - | 使用的大模型连接信息 | 本轮配置 |
| `rewrite_rounds` | int | 否 | 1 | >=1 | 问题重写使用的消息轮数 | 本轮配置 |
| `expand_size` | int | 否 | 3 | >=1 | 生成的扩展查询数量 | 本轮配置 |

## 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `rewritten_query` | string | 改写后的主查询 |
| `expanded_queries` | array | LLM 生成的扩展查询列表 |

## 输入示例

```json
{
  "messages": [
    { "role": "user", "content": "信用卡额度提升需要满足哪些条件？" },
    { "role": "assistant", "content": "一般需要良好的用卡记录、按时还款、稳定收入等条件，银行会综合评估。" },
    { "role": "user", "content": "那这个要怎么申请？" }
  ],
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "rewrite_rounds": 1,
  "expand_size": 2
}
```

## 输出示例

```json
{
  "rewritten_query": "如何申请提高信用卡额度？具体需要满足哪些条件？",
  "expanded_queries": [
    { "query": "信用卡为什么会被冻结？如何解冻？" },
    { "query": "信用卡被暂停使用怎么办？" }
  ]
}
```
