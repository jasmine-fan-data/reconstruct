#### 通用知识检索算子

**算子名称：**generic_knowledge_retriever

**功能说明**：通用知识检索算子，支持多表配置、灵活过滤条件、多种检索策略（向量/全文/混合）、阈值控制。与 `hybrid_retriever` 相比，提供更灵活的配置能力，结果以 JSON 字符串透传，适配不同表结构。

**设计特点：**

1. **多表独立配置**：每张表可独立设置 `top_k`、`threshold`、`retrieval_mode`、`vector_field`、`text_field`、`id_field`
2. **灵活过滤条件**：`filter_emb` 和 `filter_text` 分别用于向量和全文过滤，直接透传给向量库和全文库
3. **多检索策略**：支持 `vector`（向量）、`fulltext`（全文）、`hybrid`（混合）三种模式
4. **结果透传**：`raw_results` 为 Array[Object]，每项含 `id`、`relevance`、表查询原始结果的 JSON 字符串（`raw`）
5. **部分失败容错**：支持部分索引失败场景，失败的索引不影响其他索引的检索结果
6. **字段级控制**：可配置向量字段名、文本字段名，支持从结果中移除向量字段

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                           | 来源                         |
| ------------------- | ------ | -------- | ------ | -------- | ------------------------------ | ---------------------------- |
| `rewritten_query`   | string | 否       | 无     | -        | 问题重写后的输入               | 上游传入（来自重写扩展算子） |
| `expanded_queries`  | array  | 否       | 无     | -        | 问题扩展后的输入               | 上游传入（来自重写扩展算子） |
| `messages`          | array  | 是       | 无     | -        | 原始输入（支持多轮会话）       | 上游传入（来自用户原始对话） |
| `embedding_service` | json   | 是       | 无     | -        | Embedding服务连接信息          | 本轮配置                     |
| `index_config`      | array  | 是       | 无     | -        | 索引配置列表，每项包含对应的向量库连接信息 | 本轮配置                     |

**index_config 配置项说明：**

| 字段名                | 类型    | 是否必填 | 默认值   | 说明                                       |
| --------------------- | ------- | -------- | -------- | ------------------------------------------ |
| `index_name`          | string  | 是       | -        | 索引名称                                   |
| `top_k`               | integer | 否       | 5        | 返回结果数量                               |
| `threshold`           | float   | 否       | 0.7      | 相似度阈值，低于此值的结果将被过滤（0-1） |
| `retrieval_mode`      | string  | 否       | vector   | 检索模式：vector/fulltext/hybrid           |
| `vector_field`       | string  | 否       | feature  | 向量/混合检索时使用的向量字段名            |
| `text_field`          | string  | 否       | content  | 全文检索时使用的文本字段名                  |
| `id_field`            | string  | 否       | content_no | 表主键/唯一标识字段名，用于去重（如 hybrid 合并按此字段去重） |
| `remove_vector_field` | boolean | 否       | true     | 是否从结果中移除向量字段内容               |
| `filter_emb`          | string  | 否       | 空字符串 | 向量过滤条件表达式，直接透传给向量库           |
| `filter_text`         | string  | 否       | 空字符串 | 全文过滤条件表达式，直接透传给全文库           |
| `vector_store`        | object  | 是       | -        | 当前索引对应的向量检索库连接信息，包含 `TRS_DATABASE_HOSTS`、`TRS_DATABASE_DB`、`TRS_DATABASE_LICENSE` |

**参数校验规则：**

1. 每个 `index_config` 都必须提供自己的 `vector_store`
2. 当 `retrieval_mode` 为 `vector` 或 `hybrid` 时，`vector_field` 必须不为空
3. 当 `retrieval_mode` 为 `fulltext` 时，`text_field` 或 `filter_text` 至少有一项不能为空

index_config 示例：

```json
{
  "index_config": [
    {
      "index_name": "knowledge_base_1",
      "top_k": 5,
      "threshold": 0.7,
      "retrieval_mode": "hybrid",
      "vector_field": "feature",
      "text_field": "content",
      "id_field": "content_no",
      "remove_vector_field": true,
      "filter_emb": "is_valid='有效' AND sharing_scope IN ('面向客户','面向员工')",
      "filter_text": "",
      "vector_store": {
        "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
        "TRS_DATABASE_DB": "knowledge_qa_db",
        "TRS_DATABASE_LICENSE": "xxxx"
      }
    },
    {
      "index_name": "faq_index",
      "top_k": 3,
      "threshold": 0.8,
      "retrieval_mode": "vector",
      "vector_field": "feature",
      "text_field": "content",
      "id_field": "content_no",
      "remove_vector_field": true,
      "filter_emb": "",
      "filter_text": "",
      "vector_store": {
        "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
        "TRS_DATABASE_DB": "knowledge_base_db",
        "TRS_DATABASE_LICENSE": "xxxx"
      }
    }
  ]
}
```

**输入示例：**

```json
{
    "messages": [
        {
            "role": "user",
            "content": "信用卡被冻结了怎么办？"
        }
    ],
    "rewritten_query": "信用卡冻结解除方法",
    "expanded_queries": [
        {"query": "如何解冻信用卡"},
        {"query": "信用卡被冻结的原因"}
    ],
    "embedding_service": {
        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "sk-xxxx",
        "ApiName": "bge-m3-fengxian-new"
    },
    "index_config": [
        {
            "index_name": "knowledge_base_1",
            "top_k": 5,
            "threshold": 0.7,
            "retrieval_mode": "hybrid",
            "vector_field": "feature",
            "text_field": "content",
            "remove_vector_field": true,
            "filter_emb": "is_valid='有效'",
            "filter_text": "",
            "id_field": "content_no",
            "vector_store": {
                "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
                "TRS_DATABASE_DB": "knowledge_qa_db",
                "TRS_DATABASE_LICENSE": "xxxx"
            }
        },
        {
            "index_name": "faq_index",
            "top_k": 3,
            "threshold": 0.8,
            "retrieval_mode": "vector",
            "vector_field": "feature",
            "text_field": "content",
            "id_field": "content_no",
            "remove_vector_field": true,
            "filter_emb": "",
            "filter_text": "",
            "vector_store": {
                "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
                "TRS_DATABASE_DB": "knowledge_base_db",
                "TRS_DATABASE_LICENSE": "xxxx"
            }
        }
    ]
}
```

**输出参数：**

| 参数名              | 类型          | 说明                               |
| ------------------- | ------------- | ---------------------------------- |
| `code`              | integer       | HTTP状态码：200（全部成功）/206（部分成功）/400（参数错误）/500（全部失败或业务错误） |
| `msg`               | string        | 响应消息                           |
| `retrieval_results` | array[json]   | 各索引的检索结果列表               |
| `total_count`       | integer       | 所有索引检索结果的总数量           |

**状态码说明：**

| 状态码 | 含义         | 说明                           |
| ------ | ------------ | ------------------------------ |
| 200    | 全部成功     | 所有索引都检索成功             |
| 206    | 部分成功     | 部分索引检索成功，部分失败     |
| 400    | 参数错误     | 必填参数缺失或格式错误         |
| 500    | 全部失败     | 所有索引检索失败或业务异常     |

retrieval_results 中每项包含：

| 字段名           | 类型        | 说明                                     |
| ---------------- | ----------- | ---------------------------------------- |
| `index_name`     | string      | 检索的索引名称                           |
| `retrieval_mode` | string      | 使用的检索模式                           |
| `count`          | integer     | 该索引返回的结果数量（失败时为0）      |
| `raw_results`    | array[object] | 数组，每项包含 `id`（表主键值）、`relevance`（相关度）、`raw`（该条表记录的 JSON 字符串） |
| `error`          | object      | 错误信息对象：成功时为 `{}`，失败时包含错误代码和消息 |

**输出示例：**

**场景 1：全部成功（code=200）**

```json
{
    "code": 200,
    "msg": "请求成功",
    "data": {
        "retrieval_results": [
            {
                "index_name": "knowledge_base_1",
                "retrieval_mode": "hybrid",
                "count": 4,
                "raw_results": [
                    {"id": "doc_001", "relevance": 0.92, "raw": "{\"text\":\"信用卡被冻结通常是由于风险监控触发...\",\"score\":0.92,\"doc_id\":\"doc_001\"}"},
                    {"id": "doc_002", "relevance": 0.88, "raw": "{\"text\":\"...\",\"score\":0.88,\"doc_id\":\"doc_002\"}"}
                ],
                "error": {}
            },
            {
                "index_name": "faq_index",
                "retrieval_mode": "vector",
                "count": 2,
                "raw_results": [
                    {"id": "faq_101", "relevance": 0.88, "raw": "{\"question\":\"信用卡冻结怎么办\",\"answer\":\"可通过以下方式解冻...\",\"score\":0.88}"}
                ],
                "error": {}
            }
        ],
        "total_count": 6
    }
}
```

**场景 2：部分成功（code=206）**

```json
{
    "code": 206,
    "msg": "部分成功: 1/2 个索引检索完成",
    "data": {
        "retrieval_results": [
            {
                "index_name": "knowledge_base_1",
                "retrieval_mode": "hybrid",
                "count": 4,
                "raw_results": [
                    {"id": "doc_001", "relevance": 0.92, "raw": "{\"text\":\"...\",\"score\":0.92,\"doc_id\":\"doc_001\"}"}
                ],
                "error": {}
            },
            {
                "index_name": "faq_index",
                "retrieval_mode": "vector",
                "count": 0,
                "raw_results": [],
                "error": {
                    "code": 510,
                    "message": "ConnectionError: 索引连接超时"
                }
            }
        ],
        "total_count": 4
    }
}
```

**场景 3：全部失败（code=500）**

```json
{
    "code": 500,
    "msg": "所有索引检索失败",
    "data": {
        "retrieval_results": [
            {
                "index_name": "knowledge_base_1",
                "retrieval_mode": "hybrid",
                "count": 0,
                "raw_results": [],
                "error": {
                    "code": 513,
                    "message": "ValueError: Embedding服务调用失败"
                }
            },
            {
                "index_name": "faq_index",
                "retrieval_mode": "vector",
                "count": 0,
                "raw_results": [],
                "error": {
                    "code": 511,
                    "message": "IndexError: 索引不存在"
                }
            }
        ],
        "total_count": 0
    }
}
```

**说明：**

- `raw_results` 为数组，每项包含 `id`（表主键字段取值）、`relevance`（相关度）、`raw`（该条表记录的 JSON 字符串），下游算子可根据需要解析 `raw`，适配不同表结构
- `error` 字段在成功时为空对象 `{}`，失败时包含错误代码和消息
- `error` 字段的结构：`{"code": int, "message": string}`，其中 `code` 对应错误代码（510-515, 599）
- 若 `remove_vector_field=true`，结果中将移除向量字段，避免输出过大的字符串
- 部分失败时，成功的检索结果不会丢失，上层系统可以选择使用所有成功的结果或只使用没有错误的结果


