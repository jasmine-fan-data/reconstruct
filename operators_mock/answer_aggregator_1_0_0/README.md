# answer_aggregator_1_0_0 — 答案聚合算子

## 功能说明

对 FAQ、RAG 等多来源答案进行融合，按用户问题生成最终回答。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- |
| `rewritten_query` | string | 否 | 无 | 重写后的问题 | 上游传入（来自重写扩展算子） |
| `expanded_queries` | array | 否 | 无 | 扩展后的问题 | 上游传入（来自重写扩展算子） |
| `messages` | array | 是 | 无 | 原始输入（支持多轮会话） | 上游传入（来自用户原始对话） |
| `candidate_docs` | array[json] | 是 | 无 | 筛选后的候选文档，用于最终答案生成 | 上游传入（来自 FAQ 检索/混合检索算子） |
| `llm_service` | json | 是 | 无 | LLM 调用配置，用于生成最终答案 | 本轮配置 |

## 输入示例

```json
{
  "messages": [{ "role": "user", "content": "我信用卡被冻结了咋办啊？" }],
  "rewritten_query": "我信用卡被冻结了怎么办？",
  "expanded_queries": [
    { "query": "信用卡为什么会被冻结？如何解冻？" },
    { "query": "信用卡被暂停使用怎么办？" }
  ],
  "candidate_docs": [
    {
      "retriever_from": "emb_res",
      "content_no": "doc_3422",
      "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
      "score": 0.86
    },
    {
      "retriever_from": "text_res",
      "content_no": "doc_3421",
      "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
      "score": 0.704
    }
  ],
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  }
}
```

## 输出格式

整体遵循 OpenAI Chat Completions 输出格式，并在 `message.reference` 中附带引用文档：

```json
{
  "id": "resp-3b7df8c2",
  "object": "chat.completion",
  "model": "qwen2.5-7b",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "您的信用卡被冻结可能由于风险监控触发或长期未激活。您可以采取以下方式解除冻结：1）联系客服或前往网点核验身份；2）如因未激活导致冻结，可在手机银行申请解冻。",
        "reference": [
          {
            "retriever_from": "emb_res",
            "content_no": "doc_3422",
            "score": 0.86
          },
          {
            "retriever_from": "text_res",
            "content_no": "doc_3421",
            "score": 0.704
          }
        ]
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 842,
    "completion_tokens": 128,
    "total_tokens": 970
  }
}
```
