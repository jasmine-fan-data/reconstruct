# doc_reranker_1_0_0 — 重排序算子

## 功能说明

通过 Rerank 模型对候选文档和查询逐对打分，输出更精确的文档排序结果。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `rewritten_query` | string | 否 | 无 | - | 问题重写后的输入 | 上游传入（来自重写扩展算子） |
| `expanded_queries` | array | 否 | 无 | - | 问题扩展后的输入 | 上游传入（来自重写扩展算子） |
| `messages` | array | 是 | 无 | - | 原始输入（支持多轮会话） | 上游传入（来自用户原始对话） |
| `candidate_docs` | array[json] | 是 | 无 | - | 候选文档列表 | 上游传入（来自 FAQ 检索/混合检索算子） |
| `rerank_service` | json | 是 | 无 | - | Rerank 服务连接信息 | 本轮配置 |
| `top_k` | int | 否 | 5 | >=1 | 重排序后返回的最终文档数量 | 本轮配置 |

注：`candidate_docs` 里 `type` 取值为 `faq` 或 `doc`。

## 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `candidate_docs` | array[json] | 精排后的文档列表（字段见示例） |

## 输入示例

```json
{
  "rewritten_query": "信用卡被冻结后怎么解除？",
  "expanded_queries": [
    { "query": "如何重置银行卡密码" },
    { "query": "想不起来银行卡密码了" }
  ],
  "messages": [{ "role": "user", "content": "信用卡被冻结后怎么解除？" }],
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
  "rerank_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "sk-xxxx",
    "ApiName": "bge-rerank-fengxian-new"
  },
  "top_k": 5
}
```

## 输出示例

```json
{
  "candidate_docs": [
    {
      "retriever_from": "emb_res",
      "content_no": "doc_3422",
      "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
      "score": 0.91
    },
    {
      "retriever_from": "text_res",
      "content_no": "doc_3421",
      "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
      "score": 0.83
    }
  ]
}
```
