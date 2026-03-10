# hybrid_retriever_1_0_0 — 混合检索算子

## 功能说明

执行向量检索与全文检索，并融合两路召回结果，返回候选文档列表。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `rewritten_query` | string | 否 | 无 | - | 问题重写后的输入 | 上游传入（来自重写扩展算子） |
| `expanded_queries` | array | 否 | 无 | - | 问题扩展后的输入 | 上游传入（来自重写扩展算子） |
| `messages` | array | 是 | 无 | - | 原始输入（支持多轮会话） | 上游传入（来自用户原始对话） |
| `vector_store` | json | 是 | 无 | - | 向量检索库连接信息 | 本轮配置 |
| `embedding_service` | json | 是 | 无 | - | Embedding 服务连接信息 | 本轮配置 |
| `index_config` | json | 是 | 无 | - | 文档向量库索引（含名称和配置） | 本轮配置 |

`index_config` 示例：

```json
[
  { "index_name": "document_index1", "top_k": 5 },
  { "index_name": "document_index2", "top_k": 10 }
]
```

## 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `candidate_docs` | array[json] | 候选文档列表（字段见示例） |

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
  "vector_store": {
    "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
    "TRS_DATABASE_DB": "index_qa_db",
    "TRS_DATABASE_LICENSE": "xxxx"
  },
  "embedding_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "sk-xxxx",
    "ApiName": "bge-m3-fengxian-new"
  },
  "index_config": [
    { "index_name": "document_index1", "top_k": 5 },
    { "index_name": "document_index2", "top_k": 10 }
  ]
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
      "score": 0.86,
      "metadata": {
        "doc_id": "xxxx",
        "name": "信用卡风险管理办法.pdf",
        "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。"
      }
    }
  ]
}
```

注：`metadata.corpus` 是带上下文的切片，通常用于下游大模型总结。
