## 1. 基本信息

算子名称：深度研究算子 

算子编号：deep_researcher

## 2. 功能概述

Deep Researcher 是一个基于 Agentic RAG 架构的智能深度研究系统算子，使用 LangGraph 构建多步骤推理流程。系统能够自动规划研究步骤、迭代检索知识、执行深度推理，并根据执行质量进行反思和重新规划，最终生成高质量的研究报告。

**核心特点：**
- **智能规划**：根据问题复杂度自动生成 3-5 个研究步骤
- **迭代检索**：针对每个步骤进行聚焦式检索，支持多轮优化
- **自我反思**：评估每步执行质量，自动决策是否需要补充检索或重新规划
- **动态重规划**：当研究方向偏离时自动调整后续步骤
- **结构化输出**：生成包含中间结果和最终答案的完整研究报告

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
|--------|------|----------|--------|----------|------|
| `messages` | array | 是 | [] | - | 用户输入消息历史，含上下文对话 |
| `rewritten_query` | string | 否 | "" | - | 经过改写处理的用户查询，用于深度研究 |
| `vector_store` | object | 是 | {} | - | 向量检索库连接信息（TRS数据库配置） |
| `embedding_service` | object | 是 | {} | - | Embedding服务连接信息（用于向量检索） |
| `rerank_service` | object | 是 | {} | - | Rerank服务连接信息（用于重排序） |
| `index_config` | array | 是 | [] | - | 向量库索引配置，包含索引名称和召回数量 |
| `rerank_num` | int | 否 | 5 | ≥1 | Rerank精排后取前N条结果 |
| `retrieval_score` | float | 否 | 0.7 | 0-1 | 向量检索的相似度阈值 |
| `deep_research_config` | object | 否 | {} | - | 深度研究配置（迭代次数、规划步骤、答案长度、重规划范围等） |
| `llm_service` | object | 是 | {} | - | LLM服务连接信息（用于规划、推理、生成） |

**deep_research_config 结构：**

| 字段名 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `max_total_iterations` | int | 5 | 总迭代轮次上限 |
| `max_step_iterations` | int | 2 | 单个步骤迭代上限 |
| `planning.min_steps` | int | 3 | 最少推理步骤数 |
| `planning.max_steps` | int | 5 | 最多推理步骤数 |
| `reasoning.max_answer_length` | int | 500 | 单步推理答案长度限制 |
| `answer.target_length` | int | 800 | 最终报告目标字数 |
| `answer.max_length` | int | 2000 | 最终报告最大字数 |
| `replanning.enable_replan` | bool | true | 是否启用重规划 |
| `replanning.max_replan_count` | int | 2 | 最多重规划次数 |
| `replanning.replan_scope` | string | "remaining" | remaining/step/reset |

**输入示例：**
```json
{
  "messages": [
    {
      "role": "user",
      "content": "养殖行业的研究报告对于普惠业务有什么启示？"
    }
  ],
  "rewritten_query": "养殖行业融资需求与普惠产品设计",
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
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-m3-fengxian-new"
  },
  "rerank_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-rerank-fengxian-new"
  },
  "index_config": [
    {
      "index_name": "index_metadata",
      "top_k": 5,
      "retrieval_mode": "hybrid",
      "vector_field": "feature",
      "text_field": "content",
      "id_field": "content_no",
      "filter_emb": "is_valid='有效'"
    }
  ],
  "rerank_num": 3,
  "retrieval_score": 0.7,
  "deep_research_config": {
    "max_total_iterations": 5,
    "max_step_iterations": 2,
    "planning": { "min_steps": 3, "max_steps": 5 },
    "reasoning": { "max_answer_length": 500 },
    "answer": { "target_length": 800, "max_length": 2000 },
    "replanning": { "enable_replan": true, "max_replan_count": 2, "replan_scope": "remaining" }
  },
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "your-api-key",
    "model_name": "Qwen/Qwen2.5-7B-Instruct"
  }
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `code` | int | 响应状态码（200为成功） |
| `msg` | string | 响应消息 |
| `data` | object | 研究结果数据 |

**data 对象结构：**

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `answer` | string | 深度研究生成的最终报告/答案 |
| `retrieved_items` | array | 研究过程中检索到的所有文档 |
| `plan` | array | 生成的分步研究计划 |
| `intermediate_results` | object | 各研究步骤的中间推理结果 |

**输出示例：**
```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "answer": "### 摘要\n本报告旨在评估和优化针对中国养殖行业的普惠金融产品设计...",
    "retrieved_items": [
      {
        "retrieve_from": "emb_res",
        "content_no": "chunk_deep_1002",
        "content": "2023年中国养殖行业市场规模超过1.5万亿元...",
        "score": 0.951,
        "metadata": "{\"doc_id\": \"doc_deep_1002\", \"name\": \"养殖行业市场分析报告.pdf\", \"corpus\": \"养殖行业是传统农业的重要组成部分...\", \"department\": \"研究部门\", \"knowledge_field\": \"行业研究\", \"datetime\": \"2024-02-10 14:30:00\"}"
      }
    ],
    "plan": [
      { "step": "步骤1", "description": "定义研究目标和范围" },
      { "step": "步骤2", "description": "收集养殖行业融资需求数据" },
      { "step": "步骤3", "description": "分析现有普惠金融产品特点" },
      { "step": "步骤4", "description": "设计针对性的普惠金融产品方案" }
    ],
    "intermediate_results": {
      "0": "当前步骤为定义研究目标和范围。基于检索信息...",
      "1": "当前步骤为收集养殖行业融资需求数据...",
      "2": "当前研究步骤为分析现有普惠金融产品特点...",
      "3": "基于检索信息，设计普惠金融产品方案时应考虑..."
    }
  }
}
```

## 4. 使用示例

```python
# -*- coding: utf-8 -*-

import znwd_operators
import json


if __name__ == "__main__":
    demo_input = {
        "messages": [
            {
                "role": "user",
                "content": "养殖行业的研究报告对于普惠业务有什么启示？"
            }
        ],
        "rewritten_query": "养殖行业融资需求与普惠产品设计",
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
            "ServiceAction": "AIIfcCptyGtwStmSvc",
            "ApiName": "bge-m3-fengxian-new"
        },
        "rerank_service": {
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "AIIfcCptyGtwStmSvc",
            "ApiName": "bge-rerank-fengxian-new"
        },
        "index_config": [
            {
                "index_name": "index_metadata",
                "top_k": 5,
                "retrieval_mode": "hybrid",
                "vector_field": "feature",
                "text_field": "content",
                "id_field": "content_no",
                "remove_vector_field": True,
                "filter_emb": "is_valid='有效'"
            }
        ],
        "rerank_num": 3,
        "retrieval_score": 0.7,
        "deep_research_config": {
            "max_total_iterations": 5,
            "max_step_iterations": 2,
            "planning": { "min_steps": 3, "max_steps": 5 },
            "reasoning": { "max_answer_length": 500 },
            "answer": { "target_length": 800, "max_length": 2000 },
            "replanning": { "enable_replan": True, "max_replan_count": 2, "replan_scope": "remaining" }
        },
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "your-api-key",
            "model_name": "Qwen/Qwen2.5-7B-Instruct"
        }
    }

    out = znwd_operators.run("deep_researcher_1_0_0", demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

**目录结构：**
```
.
├── README.md
├── core.py                    # 核心业务逻辑（LangGraph 节点定义：plan、retrieve、execute、reflect、replan、synthesize）
├── deep_research_prompt.py    # 提示词模板配置（规划、检索、推理、反思、重规划、总结等阶段）
├── llm_service.py             # LLM 客户端封装
├── log.py                     # 日志配置
├── main.py                    # 算子入口函数（参数校验、错误捕获）
├── operator.yml               # 算子描述文件
└── response.py                # 标准响应封装
```

**处理逻辑：**
1. 参数校验：验证 messages/rewritten_query、vector_store、embedding_service、llm_service、index_config 等必填参数
2. 规划阶段：LLM 根据用户问题生成 3-5 个研究步骤
3. 迭代循环（对每个步骤）：
   - 检索：生成聚焦子查询，执行混合检索获取相关知识
   - 推理：基于检索结果生成步骤答案
   - 反思：评估答案质量，决策下一步（补充检索/下一步/重规划/总结）
4. 重规划：当方向偏离时动态调整后续步骤
5. 总结阶段：整合所有步骤结果，生成最终研究报告

**异常处理规范：**
- `run()` 函数禁止向外抛出异常，使用 `try-except Exception` 包裹整个函数逻辑
- 使用 `logger.exception()` 记录完整异常堆栈
- 异常时返回 `ResponseCode.BUSINESS_FAIL`（500）
- 在 `msg` 字段中包含具体错误原因，便于问题定位

**标准状态码：**

| 状态码 | 说明 | 使用场景 |
|--------|------|----------|
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 算子执行过程中发生异常或业务逻辑处理失败 |

**使用场景：**
1. 深度行业研究：对特定行业或主题进行全面、深入的调研，生成从现状到趋势的完整报告
2. 复杂问题解答：针对需要多步推理、跨文档综合分析的复杂金融问题提供详尽解答
3. 竞品分析：自动收集并对比竞争对手的产品、策略和市场表现
4. 辅助决策：为管理层提供基于大量数据和逻辑推理的决策支持材料