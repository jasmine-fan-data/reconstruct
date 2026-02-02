# Deep Research - 深度研究系统

## 📖 项目简介

Deep Research 是一个基于 **Agentic RAG（检索增强生成）** 架构的智能深度研究系统算子，使用 LangGraph 构建多步骤推理流程。系统能够自动规划研究步骤、迭代检索知识、执行深度推理，并根据执行质量进行反思和重新规划，最终生成高质量的研究报告。

### 核心特点

- 🧠 **智能规划**：根据问题复杂度自动生成 3-5 个研究步骤
- 🔍 **迭代检索**：针对每个步骤进行聚焦式检索，支持多轮优化
- 🤔 **自我反思**：评估每步执行质量，自动决策是否需要补充检索或重新规划
- 🔄 **动态重规划**：当研究方向偏离时自动调整后续步骤
- 📊 **结构化输出**：生成包含中间结果和最终答案的完整研究报告

## 🏗️ 技术架构

```
用户问题 → 规划阶段 → [检索 → 推理 → 反思] × N → 总结阶段 → 最终答案
                ↑_________重规划__________↓
```

### 核心组件

- **LangGraph 工作流引擎**：协调多节点执行流程
- **LLM 服务** (`llm_service.py`)：封装大模型调用接口
- **核心逻辑** (`core.py`)：实现规划、检索、推理、反思等节点
- **配置管理**：通过 YAML 文件管理提示词和系统参数
- **响应处理** (`response.py`)：统一的响应结构封装

## 📁 项目结构

```
deep_research_1_0_0/
├── core.py                      # 核心业务逻辑（LangGraph 节点定义）
├── llm_service.py               # LLM 客户端封装
├── main.py                      # 程序入口
├── log.py                       # 日志配置
├── response.py                  # 响应结构定义
├── operator.yml                 # 算子配置（输入输出参数定义）
├── requirements.txt             # Python 依赖包清单
├── config/
│   ├── config_local.yaml        # 系统配置（迭代次数、检索参数等）
│   └── deep_research_prompt.yaml # 提示词模板
└── __pycache__/                 # Python 缓存目录
```

## 🚀 快速开始

### 环境要求

- Python 3.10+

### 安装步骤

1. **创建虚拟环境**

```bash
conda create -n deep_research python=3.10 -y
conda activate deep_research
```

2. **安装依赖**

```bash
pip install -r requirements.txt
```

主要依赖包：
- `requests>=2.32`：HTTP 请求
- `PyYAML>=6.0`：配置文件解析 
- `langgraph>=0.6.6`：工作流引擎

### 配置说明

#### 1. 系统配置 (`config/config_local.yaml`)

```yaml
deep_research:
  # 迭代控制
  max_total_iterations: 5      # 总迭代次数上限
  max_step_iterations: 2       # 单步骤迭代上限
  
  # 规划参数
  planning:
    min_steps: 3               # 最少研究步骤
    max_steps: 5               # 最多研究步骤
  
  # 检索参数
  retrieval:
    rerank_k: 4                # 重排后保留文档数
    recall_num: 20             # 初始召回数量
    min_context_count: 2       # 最少检索结果数
  
  # 回答风格
  answer:
    style: 'comprehensive'     # 'comprehensive' | 'concise'
    target_length: 800         # 目标字数
    max_length: 2000           # 最大字数
```

#### 2. LLM 服务配置

在 `main.py` 中配置 LLM 服务信息：

```python
llm_service = {
    "base_url": "https://api.siliconflow.cn/v1",
    "api_key": "your-api-key-here",
    "model_name": "Qwen/Qwen2.5-7B-Instruct"
}
```

**注意**：请将 `your-api-key-here` 替换为实际的 API 密钥。

### 运行程序

```bash
python main.py
```

## 📝 算子输入输出

### 输入结构

算子接受以下输入参数（定义在 `operator.yml` 中）：

```python
inputs = {
    # 必填参数
    "messages": [                      # 用户消息历史
        {"role": "user", "content": "养殖行业的研究报告对于普惠业务有什么启示？"}
    ],
    
    # 可选参数
    "rewritten_query": "养殖行业融资需求与普惠产品设计",  # 改写后的查询（如未提供则使用 messages 最后一条）
    
    # 向量检索相关配置
    "vector_store": {                  # 向量存储配置（TRS数据库）
        "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
        "TRS_DATABASE_DB": "index_qa_db",
        "TRS_DATABASE_LICENSE": "xxxx"
    },
    
    "embedding_service": {             # 向量化服务配置
        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "AIIfcCptyGtwStmSvc",
        "ApiName": "bge-m3-fengxian-new"
    },
    
    "rerank_service": {                # 重排序服务配置
        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "AIIfcCptyGtwStmSvc",
        "ApiName": "bge-rerank-fengxian-new"
    },
    
    "index_config": [                  # 检索索引配置
        {"index_name": "index_metadata", "top_k": 5}
    ],
    
    "rerank_num": 3,                   # 重排序后保留的文档数量
    "retrieval_score": 0.7,             # 检索分数阈值（过滤低分文档）
    
    "deep_research_config": {          # 深度研究配置（可选，未传入则使用默认值）
        "max_total_iterations": 5,     # 总迭代轮次上限
        "max_step_iterations": 2,      # 单个步骤迭代上限
        "planning": {
            "min_steps": 3,            # 最少推理步骤数
            "max_steps": 5             # 最多推理步骤数
        },
        "reasoning": {
            "max_answer_length": 500   # 单步推理答案长度限制
        },
        "answer": {
            "target_length": 800,      # 目标字数
            "max_length": 2000         # 最大字数
        },
        "replanning": {
            "enable_replan": True,     # 是否启用重规划
            "max_replan_count": 2,     # 最多重规划次数
            "replan_scope": "remaining" # 重规划范围: remaining(仅调整剩余步骤,推荐)/step(只调整当前步骤)/reset(重置全部步骤)
        }
    },
    
    "llm_service": {                   # LLM 服务配置
        "base_url": "https://api.siliconflow.cn/v1",
        "api_key": "your-api-key",
        "model_name": "Qwen/Qwen2.5-7B-Instruct"
    }
}
```

**参数说明：**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `messages` | array | 是 | 用户消息历史，至少包含一条用户消息 |
| `rewritten_query` | string | 否 | 改写后的查询，未提供则从 messages 提取 |
| `vector_store` | object | 是 | 向量存储配置（TRS数据库连接信息） |
| `embedding_service` | object | 是 | 向量化服务配置（用于文本向量化） |
| `rerank_service` | object | 是 | 重排序服务配置（用于结果重排序） |
| `index_config` | array | 是 | 检索索引配置 |
| `rerank_num` | int | 否 | 重排序后保留文档数，默认 3 |
| `retrieval_score` | float | 否 | 检索分数阈值，默认 0.7 |
| `deep_research_config` | object | 否 | 深度研究配置（迭代次数、规划步骤、重规划范围等），未传入使用默认值 |
| `llm_service` | object | 是 | LLM 服务配置（base_url, api_key, model_name） |

### 输出结构

算子执行完成后返回标准响应结构：

```python
{
    "code": 200,                       # 响应码：200成功，400参数错误，500业务失败
    "msg": "请求成功",                 # 响应消息
    "data": {
        "answer": "### 摘要\n本报告旨在评估和优化针对中国养殖行业的普惠金融产品设计...",  # 最终研究报告（800-2000字）
        
        "retrieved_items": [             # 检索到的知识文档列表（去重后）
            {
                "retriever_from": "emb_res",
                "content_no": "chunk_deep_1002",
                "content": "2023年中国养殖行业市场规模超过1.5万亿元...",
                "score": 0.951,
                "metadata": {
                    "doc_id": "doc_deep_1002",
                    "name": "养殖行业市场分析报告.pdf",
                    "corpus": "养殖行业是传统农业的重要组成部分...",
                    "department": "研究部门",
                    "knowledge_field": "行业研究",
                    "datetime": "2024-02-10 14:30:00"
                }
            }
            # ... 更多检索文档
        ],
        
        "plan": [                       # 研究计划
            {"step": "步骤1", "description": "定义研究目标和范围"},
            {"step": "步骤2", "description": "收集养殖行业融资需求数据"},
            {"step": "步骤3", "description": "分析现有普惠金融产品特点"},
            {"step": "步骤4", "description": "设计针对性的普惠金融产品方案"}
        ],
        
        "intermediate_results": {        # 各步骤的中间结果
            "0": "当前步骤为定义研究目标和范围。基于检索信息...",
            "1": "当前步骤为收集养殖行业融资需求数据...",
            "2": "当前研究步骤为分析现有普惠金融产品特点...",
            "3": "基于检索信息，设计普惠金融产品方案时应考虑..."
        }
    }
}
```
**输出字段说明：**

| 字段 | 类型 | 说明 |
|------|------|------|
| `code` | int | HTTP 状态码（200/400/500）|
| `msg` | string | 响应消息 |
| `data.answer` | string | 最终研究报告，包含摘要、背景、关键发现、证据、结论等 |
| `data.retrieved_items` | array | 全局检索文档列表，包含内容、得分和元数据 |
| `data.plan` | array | LLM 生成的研究计划，3-5个步骤 |
| `data.intermediate_results` | dict | 各步骤的推理结果，键为步骤索引 |

## 📝 使用示例

### 算子用法（通过 main.py 入口）

```python
from main import run

# 构造输入
inputs = {
    "messages": [
        {"role": "user", "content": "养殖行业的融资需求是什么？"}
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
        {"index_name": "index_metadata", "top_k": 5}
    ],
    "rerank_num": 3,
    "retrieval_score": 0.7,
    "deep_research_config": {
        "max_total_iterations": 5,
        "max_step_iterations": 2,
        "planning": {
            "min_steps": 3,
            "max_steps": 5
        },
        "reasoning": {
            "max_answer_length": 500
        },
        "answer": {
            "target_length": 800,
            "max_length": 2000
        },
        "replanning": {
            "enable_replan": True,
            "max_replan_count": 2,
            "replan_scope": "remaining"  # 可选: remaining(推荐)/step/reset
        }
    },
    "llm_service": {
        "base_url": "https://api.siliconflow.cn/v1",
        "api_key": "your-api-key",
        "model_name": "Qwen/Qwen2.5-7B-Instruct"
    }
}

# 执行算子
result = run(inputs)

# 输出结果
if result["code"] == 200:
    print("研究报告：", result["data"]["answer"])
    print("研究步骤：", len(result["data"]["plan"]))
else:
    print("错误：", result["msg"])
```

## 🔧 开发指南

### 工作流程节点

系统使用 LangGraph 定义了以下节点：

| 节点 | 功能 | 输入 | 输出 |
|------|------|------|------|
| `node_plan` | 规划研究步骤 | 用户问题 | 研究计划列表 |
| `node_sub_retrieve` | 执行检索 | 当前步骤 | 检索结果 |
| `node_execute` | 推理分析 | 检索结果 | 步骤答案 |
| `node_reflect_step` | 反思评估 | 步骤答案 | 决策（继续/重检/重规划） |
| `node_next_step` | 进入下一步 | 当前状态 | 更新状态 |
| `node_replan` | 重新规划 | 执行历史 | 新计划 |
| `node_synthesize` | 总结答案 | 所有中间结果 | 最终答案 |

### 自定义提示词

编辑 `config/deep_research_prompt.yaml` 来定制各阶段的提示词：

```yaml
plan_system: |
  你是资深研究规划专家。根据用户问题，制定{{min_steps}}-{{max_steps}}个具体的研究步骤...

execute_system: |
  你是专业的研究分析师。基于检索到的信息，对当前研究步骤进行深入分析...
```

### 扩展知识库

在 `core.py` 中修改 `_KNOWLEDGE_STORE` 列表来添加自定义知识文档：

```python
_KNOWLEDGE_STORE = [
    {
        "doc_id": "doc_001",
        "chunk_id": "chunk_001",
        "source_file": "文档名称.pdf",
        "content": "文档内容...",
        "corpus": "扩展内容...",
        "metadata": {...}
    }
]
```

### 调整检索策略

修改 `_hybrid_retrieval()` 函数来实现真实的检索逻辑（当前使用模拟数据）：

```python
def _hybrid_retrieval(query: str) -> List[Dict[str, Any]]:
    # TODO: 接入真实的向量检索服务
    # 例如：Elasticsearch, Milvus, Pinecone 等
    pass
```

## 🐛 调试与日志

系统使用 Python 内置的 logging 模块。日志级别在 `log.py` 中配置：

```python
logger.setLevel(logging.INFO)  # 可改为 DEBUG 查看详细信息
```

查看执行流程：

```bash
python main.py 2>&1 | tee execution.log
```

## ⚙️ 未来性能优化建议

1. **并行检索**：对多个步骤的检索请求进行批量并行处理
2. **缓存机制**：对相同查询缓存检索结果和 LLM 响应
3. **早停策略**：当答案质量足够高时提前结束迭代
4. **模型选择**：根据任务复杂度选择合适的 LLM 模型

## 📋 系统要求

- **最低配置**：4GB RAM，双核 CPU
- **推荐配置**：8GB+ RAM，四核+ CPU
- **网络要求**：需要稳定的互联网连接（调用 LLM API）

---

**最后更新时间**：2026年2月2日
