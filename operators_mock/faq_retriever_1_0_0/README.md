# faq_retriever_1_0_0 — FAQ 检索算子

## 功能说明

根据用户查询在 FAQ 知识库中进行匹配，若置信度足够高，直接返回 FAQ 标准答案。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `intent_label` | string | 是 | 无 | - | 意图标签 | 上游传入（来自意图识别算子） |
| `rewritten_query` | string | 否 | 无 | - | 问题重写后的输入 | 上游传入（来自重写扩展算子） |
| `expanded_queries` | array | 否 | 无 | - | 问题扩展后的输入 | 上游传入（来自重写扩展算子） |
| `messages` | array | 是 | 无 | - | 原始输入（支持多轮会话） | 上游传入（来自用户原始对话） |
| `vector_store` | json | 是 | 无 | - | 向量检索库连接信息 | 本轮配置 |
| `index_config` | json | 是 | 无 | - | FAQ 向量库索引（含名称和配置） | 本轮配置 |
| `confidence_threshold` | float | 否 | 0.9 | 0-1 | 置信度阈值，最高得分低于此值则视为未命中 | 本轮配置 |
| `embedding_service` | json | 是 | 无 | - | Embedding 服务连接信息 | 本轮配置 |

`index_config` 示例：

```json
[
  { "index_name": "faq_index1", "top_k": 5 },
  { "index_name": "faq_index2", "top_k": 10 }
]
```

## 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `hit` | bool | 是否命中 FAQ（最高相似度 >= 置信度阈值） |
| `faq_id` | string | 若命中，返回命中的 FAQ ID；未命中时为空字符串 |
| `faq_answer` | string | 若命中，输出最高分 FAQ 的标准答案；未命中时为空字符串 |
| `candidates` | array | 召回的所有 FAQ 候选 |

## 输入示例

```json
{
  "intent_label": "knowledge_base",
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
    { "index_name": "faq_index1", "top_k": 5 },
    { "index_name": "faq_index2", "top_k": 10 }
  ],
  "confidence_threshold": 0.9
}
```

## 输出示例

```json
{
  "hit": true,
  "faq_id": "doc_3421",
  "faq_answer": "请携带身份证前往任意营业网点办理密码重置。",
  "candidates": [
    {
      "retriever_from": "faq_res",
      "content_no": "doc_3421",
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
