## 1. 整体概述

采用“问题理解 → 数据检索 → 回答生成”三阶段架构，将系统的问答流程拆解为 7 个可复用的标准化算子。每个算子均具备独立的输入/输出约束，后续可通过 LangGraph 等编排引擎组合，实现灵活的问答流程。

### 1.1 算子清单

| 序号  | 步骤         | 算子名称     | 英文名                 | 算子组成        |
| --- | ---------- | -------- | ------------------- | ----------- |
| 1   | Step1：问题理解 | 重写扩展算子   | `query_rewriter`    | 上下文重写、问题扩展  |
| 2   |            | 意图识别算子   | `intent_classifier` | 意图识别        |
| 3   | Step2：数据检索 | FAQ 检索算子 | `faq_retriever`     | FAQ匹配、FAQ召回 |
| 4   |            | 混合检索算子   | `hybrid_retriever`  | 全文检索、向量检索   |
| 5   |            | 重排序算子    | `doc_reranker`      | 重排序         |
| 6   | Step3：回答生成 | 筛选过滤算子   | `data_filter`       | 相关性判断、合规筛查  |
| 7   |            | 答案聚合算子   | `answer_aggregator` | 答案聚合        |

### 1.2 算子关系

```
用户输入
   │
   ▼
[Query Rewriter 重写扩展算子]
   │
   ▼
[Intention Classifier 意图识别算子]
   │
   ├──（意图 = 开放域）
   │         │
   │         ▼
   │     [Answer Aggregator 答案聚合算子（无检索文档）]                          
   │         │
   │         ▼
   │      输出答案
   │
   └──（意图 = 需要知识库）
          │
          ├──（FAQ 置信度高）
          │         │  走FAQ
          │         ▼
          │   [FAQ Retriever FAQ 检索算子] 
          │         │                                                     
          │         ▼                                                   
          │   [Answer Aggregator 答案聚合算子]                             
          │         │                                                   
          │         ▼                                                   
          │       输出答案                                               
          │                                                            
          └──（FAQ 置信度不高）                                            
                    │  走检索                                            
                    ▼                                                   
        [Hybrid Retriever 混合检索算子]                                   
                    │                                                   
                    ▼                                                   
        [Doc Reranker 重排序算子]
                    │
                    ▼
        [Data Filter 筛选过滤算子]
                    │
                    ▼
        [Answer Aggregator 答案聚合算子]
                    │
                    ▼
                 输出答案
```

## 2. 统一说明

### 2.1 模型服务

#### 2.1.1 LLM服务

```json
"llm_service": {
    "base_url": "https://api.xxx.com/v1",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
}
```

多轮对话的格式规范：

```json
"messages": [
    {
        "role": "system",
        "content": "我将为您提供一个在职业生涯中寻求指导的人，您的任务是帮助他们根据自己的技能、兴趣和经验确定最适合的职业。您还应该对可用的各种选项进行研究，解释不同行业的就业市场趋势，并就哪些资格对追求特定领域有益提出建议。"
    },
    {
        "role": "user",
        "content": "我目前是一名软件开发人员，我对数据分析和人工智能感兴趣，想转向这个方向。您能给我一些建议吗？"
    },
    {
        "role": "assistant",
        "content": "根据您的背景，转向数据分析和人工智能是一个很自然的选择。以下是一些建议和方向，您可以考虑：\n\n1. **数据科学家/数据分析师**：结合您现有的编程技能，您可以进一步学习数据分析工具和技术（如SQL、Pandas、NumPy）。同时，学习如何使用统计学和数据可视化工具（如Tableau、PowerBI）也非常有帮助。市场上对数据分析师的需求在不断增长，尤其是在金融、科技和健康等行业。\n\n2. **机器学习工程师**：如果您对人工智能尤其感兴趣，机器学习工程师是一个有前景的职业。您可以开始学习常用的机器学习框架，如TensorFlow和PyTorch，进一步掌握机器学习算法（如回归、分类、聚类等）。\n\n3. **行业趋势**：目前，数据科学和人工智能在多个行业都具有良好的就业前景，特别是在科技、金融、医疗和电商领域。根据不同国家的就业市场，这些职位的薪资和需求都有增长趋势，特别是对拥有编程和数据处理能力的人才需求旺盛。\n\n4. **资格建议**：为了增强您的竞争力，建议您获得相关的认证或文凭，例如数据科学、机器学习或人工智能领域的课程认证（Coursera、edX 等平台提供很多相关课程）。您还可以考虑参加 Kaggle 等平台上的数据竞赛，提升实战经验。"
    },
    {
        "role": "user",
        "content": "那关于上一个的第二个方向，是否需要精通数学和统计学？"
    },
    {
        "role": "assistant",
        "content": "是的，机器学习工程师的职位需要掌握一定的数学和统计学知识。特别是线性代数、概率论和微积分是核心基础。虽然上手可以依赖框架，但理解这些理论会帮助您更好地优化模型和调试算法。因此，建议至少掌握这些领域的基本概念，再通过实际项目逐步深化。"
    }
]
```

角色解释：

- system：这是用于设定对话规则或提供对话指导的角色。它通常定义了对话的初始状态和期望的行为，比如要求助手如何处理用户的输入。
- user：这个角色表示用户的输入，通常是提问、查询或某种交互请求。用户可以发送各种消息，比如问题、命令或需求。
- assistant：这是对话中的助手角色，负责根据 `system` 定义的规则和 `user` 的输入，提供相关的回应或解答。

#### 2.1.2 Embedding服务

```json
"embedding_service": {
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "sk-xxxx",
    "ApiName": "bge-m3-fengxian-new",
}
```

#### 2.1.3 Rerank服务

```json
"rerank_service": {
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "sk-xxxx",
    "ApiName": "bge-rerank-fengxian-new",
}
```

### 2.2 向量检索库

```json
"vector_store": {
    "TRS_DATABASE_IP": "127.0.0.1",
    "TRS_DATABASE_PORT": 19530,
    "TRS_DATABASE_USER": "root",
    "TRS_DATABASE_PD": "xxxx",
    "TRS_DATABASE_DB": "xxxx"
    "TRS_DATABASE_LICENSE": "xxxx"
}
```

含义说明：

| 序号 | 配置项               | 说明     |
| ---- | -------------------- | -------- |
| 1    | TRS_DATABASE_IP      | IP地址   |
| 2    | TRS_DATABASE_PORT    | 端口     |
| 3    | TRS_DATABASE_USER    | 用户名   |
| 4    | TRS_DATABASE_PD      | 密码     |
| 5    | TRS_DATABASE_DB      | schema名 |
| 6    | TRS_DATABASE_LICENSE | 许可证   |

## 3. 算子定义

### 3.1 问题理解步骤

#### 3.1.1 重写扩展算子

**算子名称：**query_rewriter

**功能说明**：对用户输入进行重写（多轮对话指代消歧），提高检索的准确率。对问题进行扩展，可以走多数投票，并提高检索的召回率。

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明          |
| ---------------- | ---- | ---- | --- | ---- | ----------- |
| `messages`       | json | 是    | 无   | -    | 多轮对话消息      |
| `llm_service`    | json | 是    | 无   | -    | 使用的大模型连接信息  |
| `rewrite_rounds` | int  | 否    | 1   | ≥1   | 问题重写使用的消息轮数 |
| `expand_size`    | int  | 否    | 3   | ≥1   | 生成的扩展查询数量   |

**输入示例：**

```json
{
  "messages": [
    {
      "role": "user",
      "content": "信用卡额度提升需要满足哪些条件？"
    },
    {
      "role": "assistant",
      "content": "一般需要良好的用卡记录、按时还款、稳定收入等条件，银行会综合评估。"
    },
    {
      "role": "user",
      "content": "那这个要怎么申请？"
    }
  ],
  "llm_service": {
    "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "rewrite_rounds": 1,
  "expand_size": 3
}
```

**输出参数：**

| 参数名                | 类型     | 说明            |
| ------------------ | ------ | ------------- |
| `rewritten_query`  | string | 改写后的主查询       |
| `expanded_queries` | array  | LLM 生成的扩展查询列表 |

**输出示例：**

```json
{
  "rewritten_query": "如何申请提高信用卡额度？具体需要满足哪些条件？",
  "expanded_queries": [
    "申请信用卡提额需要哪些材料？",
    "银行提高信用卡额度一般看哪些指标？",
    "如何在线申请信用卡固定额度提升？"
  ]
}
```

#### 3.1.2 意图识别算子

**算子名称：** intent_classifier

**功能说明**：识别用户问题意图，决定是走知识库检索还是开放域回答，后续可扩展更多更精细的意图。

**输入参数：**

| 参数名                | 类型     | 是否必填 | 默认值 | 取值范围 | 说明             |
| ------------------ | ------ | ---- | --- | ---- | -------------- |
| `rewritten_query`  | string | 否    | 无   | -    | 问题重写后的输入       |
| `expanded_queries` | array  | 否    | 无   | -    | 问题扩展后的输入       |
| `messages`         | array  | 是    | 无 | - |    用户的原始输入        |
| `llm_service`      | json   | 是    | 无   | -    | LLM 服务连接信息     |
| `schema`           | json   | 否    | 固定值 | -    | 意图类别集合（暂时固定两类） |

intents默认值：

```json
{
  "intents": ["open_domain", "knowledge_base"]
}
```

**输入示例：**

```json
{
    "messages": [
        {
            "role": "user",
            "content": "我银行卡密码忘了怎么办？"
        },
        {
            "role": "assistant",
            "content": "请问您银行卡属于哪个银行？"
        },
        {
            "role": "user",
            "content": "是建设银行的"
        }
    ],
    "rewritten_query": "银行卡密码忘了怎么办？",
    "expanded_queries": [
        "如何重置银行卡密码？",
        "想不起来银行卡密码了",
        "银行卡密码怎么重新设置"
    ],
    "llm_service": {
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "api_key": "sk-xxxx",
        "model_name": "qwen2.5-7b"
    },
    "intents": [
        "open_domain",
        "knowledge_base"
    ]
}
```

**输出参数：**

| 参数名            | 类型     | 说明           |
| -------------- | ------ | ------------ |
| `intent_label` | string | 识别出的意图类型     |
| `confidence`   | float  | 置信度，用于决定流程分支 |

**输出示例：**

```json
{
  "intent_label": "knowledge_base",
  "confidence": 0.92
}
```

### 3.2 数据检索步骤

#### 3.2.1 FAQ 检索算子

**算子名称：**faq_retriever

**功能说明**：根据用户查询在 FAQ 知识库中进行匹配，若置信度足够高，直接返回 FAQ 标准答案。

**输入参数：**

| 参数名                 | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                     |
| ---------------------- | ------ | -------- | ------ | -------- | ---------------------------------------- |
| `rewritten_query`      | string | 否       | 无     | -        | 问题重写后的输入                         |
| `expanded_queries`     | array  | 否       | 无     | -        | 问题扩展后的输入                         |
| `messages`             | array  | 是       | 无     | -        | 用户的原始输入                           |
| `vector_store`         | json   | 是       | 无     | -        | 向量检索库连接信息                       |
| `index_config`         | json   | 是       | 无     | -        | FAQ向量库索引（含名称和配置）            |
| `confidence_threshold` | float  | 否       | 0.9    | 0–1      | 置信度阈值，最高得分低于此值则视为未命中 |
| `embedding_service`    | json   | 是       | 无     | -        | Embedding服务连接信息                    |

**index_config示例：**

```json
{
  "index_config": [
    {
      "index_name": "faq_index1",
      "top_k": 5
    },
    {
      "index_name": "faq_index2",
      "top_k": 10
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
            "content": "我银行卡密码忘了怎么办？"
        },
        {
            "role": "assistant",
            "content": "请问您银行卡属于哪个银行？"
        },
        {
            "role": "user",
            "content": "是建设银行的"
        }
    ],
    "rewritten_query": "银行卡密码忘了怎么办？",
    "expanded_queries": [
        "如何重置银行卡密码？",
        "想不起来银行卡密码了",
        "银行卡密码怎么重新设置"
    ],
    "vector_store": {
        "TRS_DATABASE_IP": "127.0.0.1",
        "TRS_DATABASE_PORT": 19530,
        "TRS_DATABASE_USER": "root",
        "TRS_DATABASE_PD": "xxxx",
        "TRS_DATABASE_DB": "xxxx"
        "TRS_DATABASE_LICENSE": "xxxx"
    },
    "embedding_service": {
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "sk-xxxx",
        "ApiName": "bge-m3-fengxian-new",
    }
    "index_config": [
        {
            "index_name": "faq_index1",
            "top_k": 5
        },
        {
            "index_name": "faq_index2",
            "top_k": 10
        }
    ],
    "confidence_threshold": 0.9
}
```

**输出参数：**

| 参数名       | 类型   | 说明                                                  |
| ------------ | ------ | ----------------------------------------------------- |
| `hit`        | bool   | 是否命中 FAQ（最高相似度 ≥ 置信度阈值）               |
| `faq_id`     | string | 若命中，返回命中的 FAQ ID；未命中时为空字符串         |
| `faq_answer` | string | 若命中，输出最高分 FAQ 的标准答案；未命中时为空字符串 |
| `candidates` | array  | 召回的所有 FAQ 候选                                   |

**输出示例：**

```json
{
  "hit": true,
  "faq_id": "doc_3421",
  "faq_answer": "请携带身份证前往任意营业网点办理密码重置。",
  "candidates": [
        {  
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

#### 3.2.2 混合检索算子

**算子名称：**hybrid_retriever

**功能说明**：执行向量检索与全文检索（目前先双路召回，后续可再扩展），并融合两者结果，返回候选文档列表。

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                           |
| ------------------- | ------ | -------- | ------ | -------- | ------------------------------ |
| `rewritten_query`   | string | 否       | 无     | -        | 问题重写后的输入               |
| `expanded_queries`  | array  | 否       | 无     | -        | 问题扩展后的输入               |
| `messages`          | array  | 是       | 无     | -        | 用户的原始输入                 |
| `vector_store`      | json   | 是       | 无     | -        | 向量检索库连接信息             |
| `embedding_service` | json   | 是       | 无     | -        | Embedding服务连接信息          |
| `index_config`      | json   | 是       | 无     | -        | 文档向量库索引（含名称和配置） |

index_config示例：

```json
{
  "index_config": [
    {
      "index_name": "document_index1",
      "top_k": 5
    },
    {
      "index_name": "document_index2",
      "top_k": 10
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
            "content": "我银行卡密码忘了怎么办？"
        },
        {
            "role": "assistant",
            "content": "请问您银行卡属于哪个银行？"
        },
        {
            "role": "user",
            "content": "是建设银行的"
        }
    ],
    "rewritten_query": "银行卡密码忘了怎么办？",
    "expanded_queries": [
        "如何重置银行卡密码？",
        "想不起来银行卡密码了",
        "银行卡密码怎么重新设置"
    ],
    "vector_store": {
        "TRS_DATABASE_IP": "127.0.0.1",
        "TRS_DATABASE_PORT": 19530,
        "TRS_DATABASE_USER": "root",
        "TRS_DATABASE_PD": "xxxx",
        "TRS_DATABASE_DB": "xxxx"
        "TRS_DATABASE_LICENSE": "xxxx"
    },
    "embedding_service": {
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "sk-xxxx",
        "ApiName": "bge-m3-fengxian-new",
    },
    "index_config": [
        {
            "index_name": "document_index1",
            "top_k": 5
        },
        {
            "index_name": "document_index2",
            "top_k": 10
        }
    ]
}
```

**输出参数：**

| 参数名              | 类型          | 说明               |
| ---------------- | ----------- | ---------------- |
| `candidate_docs` | array[JSON] | 候选文档列表（包含的字段见示例） |

**输出示例：**

```json
{
    "candidate_docs": [
        {  
            "retriever_from":"emb_res",
            "content_no": "doc_3422",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "relevance": 0.86,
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
            "relevance": 0.704,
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

注：corpus是带上下文的切片，是实际给大模型用于总结的字段。

#### 3.2.3 重排序算子

**算子名称：**doc_reranker

**功能说明**：通过 Rerank 模型对每条候选文档与查询进行逐对评分，得到更精确的排序结果，精排后的结果将用于后续的筛选过滤与答案生成。

**输入参数：**

| 参数名             | 类型        | 是否必填 | 默认值 | 取值范围 | 说明                       |
| ------------------ | ----------- | -------- | ------ | -------- | -------------------------- |
| `rewritten_query`  | string      | 否       | 无     | -        | 问题重写后的输入           |
| `expanded_queries` | array       | 否       | 无     | -        | 问题扩展后的输入           |
| `messages`         | array       | 是       | 无     | -        | 用户的原始输入             |
| `candidate_docs`   | array[json] | 是       | 无     | -        | 候选文档列表               |
| `rerank_service`   | json        | 是       | 无     | -        | Rerank 服务连接信息        |
| `top_k`            | int         | 否       | 5      | ≥1       | 重排序后返回的最终文档数量 |

**输入示例：**

```json
{
    "rewritten_query": "信用卡被冻结后怎么解除？",
    "expanded_queries": [
        "信用卡为什么会被冻结？如何解冻？",
        "信用卡被暂停使用怎么办？"
    ],
    "messages": [
        {
            "role": "user",
            "content": "信用卡被冻结后怎么解除？"
        }
    ],
    "candidate_docs": [
        {  
            "retriever_from":"emb_res",
            "content_no": "doc_3422",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "relevance": 0.86,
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
            "relevance": 0.704,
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
    ],
    "rerank_service": {
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "sk-xxxx",
        "ApiName": "bge-rerank-fengxian-new",
    },
    "top_k": 5
}
```

注：candidate_docs 里的 type 取值为 faq 或 doc。

**输出参数：**

| 参数名             | 类型          | 说明                 |
| --------------- | ----------- | ------------------ |
| `candidate_docs` | array[json] | 精排后的文档列表（包含的字段见示例） |

**输出示例：**

```json
{
    "candidate_docs": [
        {  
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

### 3.3 回答生成步骤

#### 3.3.1 筛选过滤算子

**算子名称：**data_filter

**功能说明**：对候选文档执行过滤处理，包括相关性判断、合规筛选（如敏感信息、违规内容、涉政涉黄等）等。用于去除不相关、不可用或不合规的文档，确保最终进入答案生成的内容安全、干净且与问题高度一致。

**输入参数：**

| 参数名             | 类型        | 是否必填 | 默认值 | 说明                                            |
| ------------------ | ----------- | -------- | ------ | ----------------------------------------------- |
| `rewritten_query`  | string      | 否       | 无     | 重写后的问题                                    |
| `expanded_queries` | array       | 否       | 无     | 扩展后的问题                                    |
| `messages`         | array       | 是       | 无     | 原始输入（支持多轮会话）                        |
| `candidate_docs`   | array[json] | 是       | 无     | 上游传入的候选文档列表                          |
| `filter_types`     | array       | 是       | 无     | 过滤类型（可多选，例如：relevance、compliance） |

过滤类型可选值（复选）：

- `relevance`：相关性过滤（如内容与 query 不符的去掉）
- `compliance`：合规过滤（涉政、涉黄、涉暴、敏感词等）

**输入示例**

```json
{
    "messages": [
        {
            "role": "user",
            "content": "我信用卡被冻结了咋办啊？"
        }
    ],
    "rewritten_query": "我信用卡被冻结了怎么办？",
    "expanded_queries": [
        "我信用卡被冻结了如何去办？",
        "信用卡被冻结了如何解冻",
        "信用卡被冻结了如何处理"
    ],
    "candidate_docs": [
        {  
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
    ],
    "filter_types": [
        "relevance",
        "compliance"
    ]
}
```

**输出参数：**

| 参数名              | 类型          | 说明         |
| ---------------- | ----------- | ---------- |
| `candidate_docs` | array[json] | 过滤后的候选文档列表 |

**输出示例：**

```json
{
    "candidate_docs": [
        {  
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

#### 3.3.2 答案聚合算子

**算子名称：**answer_aggregator

**功能说明**：对 FAQ、RAG等多来源答案进行融合，按照用户的风格需求，生成最终输出答案。

**输入参数：**

| 参数名             | 类型        | 是否必填 | 默认值 | 说明                               |
| ------------------ | ----------- | -------- | ------ | ---------------------------------- |
| `rewritten_query`  | string      | 否       | 无     | 重写后的问题                       |
| `expanded_queries` | array       | 否       | 无     | 扩展后的问题                       |
| `messages`         | array       | 是       | 无     | 原始输入（支持多轮会话）           |
| `candidate_docs`   | array[json] | 是       | 无     | 筛选后的候选文档，用于最终答案生成 |
| `llm_service`      | json        | 是       | 无     | LLM 调用配置，用于生成最终答案     |

注：llm_service 的结构如下，会包含 stream、temperature、is_think、system_prompt 等参数。

```json
"llm_service": {
    "base_url": "https://api.xxx.com/v1",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
}
```

| 字段名             | 类型     | 必填  | 默认值  | 说明                |
| --------------- | ------ | --- | ---- | ----------------- |
| `base_url`      | string | 是   | 无    | LLM 服务地址          |
| `api_key`       | string | 是   | 无    | LLM 调用密钥          |
| `model_name`    | string | 是   | 无    | 模型名称              |
| `stream`        | bool   | 否   | true | 是否开启 streaming 输出 |
| `temperature`   | float  | 否   | 0.3  | 温度，控制回答随机性（0–1）   |
| `is_think`      | bool   | 否   | true | 是否启用思维链（如支持）      |
| `system_prompt` | string | 否   | 固定值  | 系统提示词，用于控制生成风格与行为 |

**输入示例：**

```json
{
    "messages": [
        {
            "role": "user",
            "content": "我信用卡被冻结了咋办啊？"
        }
    ],
    "rewritten_query": "我信用卡被冻结了怎么办？",
    "expanded_queries": [
        "我信用卡被冻结了如何去办？",
        "信用卡被冻结了如何解冻",
        "信用卡被冻结了如何处理"
    ],
    "candidate_docs": [
        {  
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
    ],
    "llm_service": {
        "base_url": "https://api.xxx.com/v1",
        "api_key": "sk-xxxx",
        "model_name": "qwen2.5-7b"
    }
}
```

**流式输出示例：** 整体遵循OpenAI输出格式，数据流里附加上reference即可。

```shell
data: {"id":"0d19d5f1-88aa-4eaa-8b46-5685c602c345","model":"qwq-32b","choices":[{"index":0,"delta":{"role": "assistant","content":"","message":"","reference":[{  "content_no": "doc_3422","content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。","score": 0.86,"metadata":{"doc_id":"xxxx","name": "信用卡风险管理办法.pdf","corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。","sharing_scope":"面向员工知识","department":"xxx","knowledge_field":"xxx", "knowledge_type":"xxx","knowledge_column":"xxx","type":"xxx","is_valid":"xxx","datetime":"xxx",}},{"content_no": "doc_3421", "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。","score": 0.704,"metadata":{"doc_id":"xxxx","name": "信用卡风险管理办法.pdf","corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。","sharing_scope":"面向员工知识","department":"xxx","knowledge_field":"xxx","knowledge_type":"xxx", "knowledge_column":"xxx","type":"xxx","is_valid":"xxx","datetime":"xxx",}}]},"finish_reason":null}]}

data: {"id":"0d19d5f1-88aa-4eaa-8b46-5685c602c345","model":"qwq-32b","choices":[{"index":0,"delta":{"role": "assistant","content":"<think>","message":"正在总结...","reference":[]},"finish_reason":null}]}

data: {"id":"0d19d5f1-88aa-4eaa-8b46-5685c602c345","model":"qwq-32b","choices":[{"index":0,"delta":{"role": "assistant","content":"思考过程（省略）","message":"正在总结...","reference":[]},"finish_reason":null}]}

data: {"id":"0d19d5f1-88aa-4eaa-8b46-5685c602c345","model":"qwq-32b","choices":[{"index":0,"delta":{"role": "assistant","content":"</think>","message":"正在总结...","reference":[]},"finish_reason":null}]}

data: {"id":"0d19d5f1-88aa-4eaa-8b46-5685c602c345","model":"qwq-32b","choices":[{"index":0,"delta":{"role": "assistant","content":"\n\n","message":"正在总结...","reference":[]},"finish_reason":null}]}

data: {"id":"0d19d5f1-88aa-4eaa-8b46-5685c602c345","model":"qwq-32b","choices":[{"index":0,"delta":{"role": "assistant","content":"您的信用卡被冻结通常是由于风险监控触发，或长时间未激活造成。","message":"正在总结...","reference":[]},"finish_reason":null}]}

data: {"id":"0d19d5f1-88aa-4eaa-8b46-5685c602c345","model":"qwq-32b","choices":[{"index":0,"delta":{"role": "assistant","content":"您可以尝试：","message":"正在总结...","reference":[]},"finish_reason":null}]}

data: {"id":"0d19d5f1-88aa-4eaa-8b46-5685c602c345","model":"qwq-32b","choices":[{"index":0,"delta":{"role": "assistant","content":"1. 拨打客服热线或前往营业网点进行身份核验以解除冻结；","message":"正在总结...","reference":[]},"finish_reason":null}]}

data: {"id":"0d19d5f1-88aa-4eaa-8b46-5685c602c345","model":"qwq-32b","choices":[{"index":0,"delta":{"role": "assistant","content":"2. 若因未激活导致冻结，可通过手机银行进行在线解冻。","message":"正在总结...","reference":[]},"finish_reason":null}]}

data: {"id":"0d19d5f1-88aa-4eaa-8b46-5685c602c345","model":"qwq-32b","choices":[{"index":0,"delta":{"role": "assistant","content":null,"message":"回答完成","reference":[]},"finish_reason":"stop"}]}

data: [DONE]
```

**非流式输出示例：** 整体遵循OpenAI输出格式，附加上reference即可。

```json
{
  "id": "resp-3b7df8c2",
  "object": "chat.completion",
  "model": "qwq-32b",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "您的信用卡被冻结可能由于风险监控触发或长期未激活。您可以采取以下方式解除冻结：\n\n1. 拨打客服热线或携带身份证前往银行营业网点进行身份核验；\n2. 若因未激活导致冻结，可登录手机银行进行在线申请解冻。",
        "reference": [
        {  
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