# data_filter_1_0_0 — 筛选过滤算子

## 功能说明

对候选文档执行过滤处理，包括相关性判断和合规筛选，去除不相关或不合规内容。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- |
| `rewritten_query` | string | 否 | 无 | 重写后的问题 | 上游传入（来自重写扩展算子） |
| `expanded_queries` | array | 否 | 无 | 扩展后的问题 | 上游传入（来自重写扩展算子） |
| `messages` | array | 是 | 无 | 原始输入（支持多轮会话） | 上游传入（来自用户原始对话） |
| `candidate_docs` | array[json] | 是 | 无 | 候选文档列表 | 上游传入（来自 FAQ 检索/混合检索算子） |
| `filter_types` | array | 是 | 无 | 过滤类型（可多选） | 本轮配置 |
| `llm_service` | json | 是 | 无 | LLM 调用配置 | 本轮配置 |

`filter_types` 可选值：

- `relevance`：相关性过滤（内容与 query 不符时剔除）
- `compliance`：合规过滤（涉政、涉黄、涉暴、敏感词等）

## 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `candidate_docs` | array[json] | 过滤后的候选文档列表 |

## 输入示例

```json
{
    "llm_service": {
        "base_url": "https://api.siliconflow.cn/v1",
        "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
        "model_name": "Qwen/Qwen3-14B"
    },
    "messages": [
        {
            "role": "user",
            "content": "我信用卡被冻结了咋办啊？"
        }
    ],
    "rewritten_query": "我信用卡被冻结了怎么办？",
    "expanded_queries": [
        {
            "query": "信用卡为什么会被冻结？如何解冻？"
        },
        {
            "query": "信用卡被暂停使用怎么办？"
        }
    ],
    "candidate_docs": [
        {
            "retriever_from": "emb_res",
            "content_no": "doc_3422",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.86,
            "metadata": {
                "doc_id": "xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope": "面向员工知识",
                "department": "xxx",
                "knowledge_field": "xxx",
                "knowledge_type": "xxx",
                "knowledge_column": "xxx",
                "type": "xxx",
                "is_valid": "xxx",
                "datetime": "xxx",
            }
        },
        {
            "retriever_from": "text_res",
            "content_no": "doc_3421",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.704,
            "metadata": {
                "doc_id": "xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope": "面向员工知识",
                "department": "xxx",
                "knowledge_field": "xxx",
                "knowledge_type": "xxx",
                "knowledge_column": "xxx",
                "type": "xxx",
                "is_valid": "xxx",
                "datetime": "xxx",
            }
        }
    ],
    "filter_types": [
        "relevance",
        "compliance"
    ]
}
```

## 输出示例

```json
{
    "candidate_docs": [
        {  
            "retriever_from":"emb_res",
            "content_no": "doc_3422",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.86,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        },
        {
            "retriever_from":"text_res",
            "content_no": "doc_3421",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.704,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        }   
    ]
}
```
