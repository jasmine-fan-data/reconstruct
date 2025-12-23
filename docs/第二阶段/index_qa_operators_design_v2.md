# 指标问答算子详细设计文档

**版本**: v1.0  
**日期**: 2025-12-22  
**项目**: znwd-algorithm 指标问答模块  
**参考**: 基于 D:\Zpliu\Work\spdb\index_qa 项目实现

---

## 1. 整体概述

本文档详细设计指标问答系统的个新增算子，这些算子是对现有指标问答项目的抽象和重构。每个算子具备独立的输入/输出约束，可通过编排引擎灵活组合，实现完整的指标问答流程。

### 1.1 算子清单

| 序号 | 算子名称                         | 英文名                            | 功能分类 | 开发类型 |
| ---- | -------------------------------- | --------------------------------- | -------- | -------- |
| 1    | 实体抽取算子                     | `entity_extractor`                | 实体识别 | 🆕 新增   |
| 2    | 指标映射算子                     | `index_mapper`                    | 指标处理 | 🆕 新增   |
| 3    | 函数调用算子                     | `function_call_operator`          | 场景查询 | 🆕 新增   |
| 4    | 参数处理算子                     | `parameter_normalizer`            | 场景查询 | 🆕 新增   |
| 5    | 接口查询算子                     | `api_query_operator`              | 场景查询 | 🆕 新增   |
| 6    | 结果格式化算子                   | `result_formatter`                | 场景查询 | 🆕 新增   |

### 1.2 算子关系图

```
用户输入
   │
   ▼
[FAQ Retriever] ──命中──▶ [Answer Aggregator] ──▶ 输出答案
   │
   │未命中
   ▼
[Query Rewriter] ──▶ [Intent Classifier]
   │                          │
   │                          ├──开放域──▶ [Answer Aggregator] ──▶ 输出答案
   │                          │
   │                          └──指标问答
   ▼                                     │
                                         ▼
                              [Entity Extractor 实体抽取算子]
                                         │
                                         ▼
                              [Index Mapper 指标映射算子]
                                         │
                                         ▼
                              并行执行5个场景（财务分析、财务客群、同业、管会、监管）
                                         │
                              每个场景串行执行以下4个算子：
                                         │
                                         ▼
                              [Function Call Operator 函数调用算子]
                                         │
                                         ▼
                              [Parameter Normalizer 参数处理算子]
                                         │
                                         ▼
                              [API Query Operator 接口查询算子]
                                         │
                                         ▼
                              [Result Formatter 结果格式化算子]
                                         │
                                         ▼
                              合并多场景结果
                                         │
                                         ▼
                              [Answer Aggregator 答案聚合算子]
                                         │
                                         ▼
                              输出最终结果（答案+表格数据）
```

---

## 2. 统一说明

### 2.1 模型服务

#### 2.1.1 LLM服务

```json
{
  "llm_service": {
    "base_url": "https://api.xxx.com/v1",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-72b"
  }
}
```

多轮对话格式规范同 `operators_design_v2.md`。

#### 2.1.2 Embedding服务

```json
{
  "embedding_service": {
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-m3-fengxian-new"
  }
}
```

#### 2.1.3 Rerank服务

```json
{
  "rerank_service": {
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-rerank-fengxian-new"
  }
}
```

### 2.2 向量检索库（Hybase）

```json
{
  "vector_store": {
    "host": "127.0.0.1",
    "port": 9200,
    "index_name": "index_qa_knowledge",
    "api_key": "xxxx"
  }
}
```

**说明**：使用Hybase作为向量检索库，支持向量相似度检索和全文检索。

---

## 3. 算子定义

### 3.1 实体抽取算子

**算子名称：** `entity_extractor`

**功能说明：** 从用户问题中提取指标名称、时间、机构、行业、客群等实体信息，支持多轮对话的指代消解。算子内部自动计算时间上下文（今天、昨天、上月末、上季末、去年末等相对日期）。

**输入参数：**

| 参数名        | 类型   | 是否必填 | 默认值 | 取值范围 | 说明             |
| ------------- | ------ | -------- | ------ | -------- | ---------------- |
| `query`       | string | 是       | 无     | -        | 改写后的问题     |
| `messages`    | array  | 否       | []     | -        | 多轮对话历史     |
| `llm_service` | json   | 是       | 无     | -        | LLM服务连接信息  |

**输入示例：**

```json
{
  "query": "2023年通用设备制造业小型和中型企业在长三角地区的流动资产周转率客群均值怎么样？单位为万元",
  "messages": [
    {
      "role": "user",
      "content": "帮我看一下去年的数据"
    }
  ],
  "llm_service": {
    "base_url": "https://api.xxx.com/v1",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-72b"
  }
}
```

**输出参数：**

| 参数名     | 类型 | 说明                         |
| ---------- | ---- | ---------------------------- |
| `entities` | json | 提取的实体信息               |

**entities 结构：**

```json
{
  "kpi_name": ["流动资产周转率客群均值", "存货周转率客群均值"],
  "statis_dt": ["20231231"],
  "hy_name": ["通用设备制造业"],
  "cust_scale_name": ["小型", "中型"],
  "org_name": [],
  "meter": "万元",
  "province_name": [],
  "area_name": ["长三角地区"],
  "branch_name": []
}
```

**实体字段说明：**

| 字段名            | 类型   | 说明                                                                 |
| ----------------- | ------ | -------------------------------------------------------------------- |
| `kpi_name`        | array  | 指标名称列表，例如：['流动资产周转率客群均值','存货周转率客群均值'] |
| `statis_dt`       | array  | 日期列表，格式：yyyyMMdd                                             |
| `hy_name`         | array  | 行业名称列表，例如：['通用设备制造业']                              |
| `cust_scale_name` | array  | 客群规模名称列表，可选：小型、中型、大型，如无则为空                |
| `org_name`        | array  | 机构名称列表，例如：['招商银行', '浦发银行']，如无则为空            |
| `meter`           | string | 单位，默认：元，可选：十元、百元、千元、万元、百万元等              |
| `province_name`   | array  | 省份或直辖市名称列表，例如：['上海市', '江苏省']，如无则为空        |
| `area_name`       | array  | 区域名称列表，如：['长三角地区', '东北地区']，如无则为空                        |
| `branch_name`     | array  | 分行名称列表，例如：['苏州分行', '南京分行']，如无则为空            |

**输出示例：**

```json
{
  "entities": {
    "kpi_name": ["流动资产周转率客群均值"],
    "statis_dt": ["20231231"],
    "hy_name": ["通用设备制造业"],
    "cust_scale_name": ["小型", "中型"],
    "org_name": [],
    "meter": "万元",
    "province_name": [],
    "area_name": ["长三角地区"],
    "branch_name": []
  }
}
```

**核心逻辑：**

1. 使用LLM提取实体，系统提示词包含：
   - **指标识别规则**：区分指标与机构（如"浦发银行营业收入"中，"营业收入"是指标，"浦发银行"是机构）
   - **日期判断规则**：相对日期转绝对日期，格式为yyyyMMdd（8位数字）
   - **行业识别规则**：提取行业名称（如：通用设备制造业、零售业）
   - **客群规模识别**：识别小型、中型、大型等客群规模
   - **机构识别规则**：识别银行机构名称（如：招商银行、浦发银行）
   - **单位识别规则**：识别问题中的金额单位（元、万元、亿元等），默认为"元"
   - **省份识别规则**：识别省份或直辖市名称（如：上海市、江苏省）
   - **区域识别规则**：从预定义区域列表中识别（长三角地区、东北地区等）
   - **分行识别规则**：识别分行名称（如：苏州分行、南京分行）
   - **多轮对话指代消解规则**：结合历史对话推断指代内容

2. 结构化输出为JSON格式，包含9个实体字段

3. 支持从历史对话中继承上下文信息

4. 所有列表类字段如果没有对应实体则返回空列表[]，单位字段默认为"元"

---

### 3.2 指标映射算子

**算子名称：** `index_mapper`

**功能说明：** 将用户提到的指标名称映射到标准指标ID，支持向量召回+Rerank精排，判断所属场景。

**技术实现：** 
- 向量召回：使用Hybase向量库，通过Embedding模型将指标名称转为向量进行相似度检索
- Rerank精排：使用BGE-Rerank模型对召回结果重新排序
- 场景判断：根据指标metadata中的label_1_id字段确定所属场景

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                           |
| ------------------- | ------ | -------- | ------ | -------- | ------------------------------ |
| `kpi_names`         | array  | 是       | 无     | -        | 提取的指标名称列表             |
| `emp_id`            | string | 是       | 无     | -        | 员工ID（用于权限控制）         |
| `vector_store`      | json   | 是       | 无     | -        | 向量检索库连接信息             |
| `embedding_service` | json   | 是       | 无     | -        | Embedding服务连接信息          |
| `rerank_service`    | json   | 是       | 无     | -        | Rerank服务连接信息             |
| `retrieve_num`      | int    | 否       | 15     | ≥1       | 召回数量                       |
| `rerank_num`        | int    | 否       | 5      | ≥1       | Rerank后取前N条                |
| `retrieval_score`   | float  | 否       | 0.7    | 0-1      | 召回相似度阈值                 |

**输入示例：**

```json
{
  "kpi_names": ["营业利润", "营业收入"],
  "emp_id": "12056243",
  "vector_store": {
    "host": "127.0.0.1",
    "port": 9200,
    "index_name": "index_qa_knowledge",
    "api_key": "xxxx"
  },
  "embedding_service": {
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-m3-fengxian-new"
  },
  "rerank_service": {
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-rerank-fengxian-new"
  },
  "retrieve_num": 15,
  "rerank_num": 5,
  "retrieval_score": 0.7
}
```

**输出参数：**

| 参数名           | 类型  | 说明               |
| ---------------- | ----- | ------------------ |
| `mapped_indices` | array | 成功映射的指标列表 |

**mapped_indices 数组元素字段说明：**

| 字段名      | 类型   | 说明                                             |
| ----------- | ------ | ------------------------------------------------ |
| `kpi_name`  | string | 标准指标名称（从metadata.knowledge_content获取） |
| `kpi_id`    | string | 标准指标ID（从metadata.knowledge_id获取）        |
| `scene`     | string | 场景标识（从metadata.label_1_id获取）            |
| `scene_name`| string | 场景名称（从metadata.label_1_name获取）          |
| `score`     | number | 匹配相似度分数（Rerank后的分数，范围0-1）        |
| `metadata`  | object | 完整的元数据信息（来自向量库）                   |

**mapped_indices 结构：**

```json
[
  {
    "kpi_name": "营业利润行业均值",
    "kpi_id": "gd0200101",
    "scene": "cwfx_index",
    "scene_name": "财务分析指标查询",
    "score": 0.98,
    "metadata": {
      "statis_dt": "20250711",
      "knowledge_type": "INDEX",
      "doc_id": "CWFX_INDEX_METADATA",
      "doc_name": "财务分析指标元数据",
      "is_valid": "1",
      "label_1_name": "财务分析指标查询",
      "label_1_id": "cwfx_index",
      "label_2_name": "行业均值",
      "label_2_id": "HYJZ",
      "knowledge_id": "gd0200101",
      "knowledge_content": "营业利润行业均值",
      "knowledge_sup": "营业利润行业均值",
      "search_method": "MDI",
      "data_source": "财报分析",
      "dep_name": "总行数管",
      "backup_field1": "万元",
      "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围"
    }
  }
]
```

**输出示例：**

```json
{
  "mapped_indices": [
    {
      "kpi_name": "营业利润行业均值",
      "kpi_id": "gd0200101",
      "scene": "cwfx_index",
      "scene_name": "财务分析指标查询",
      "score": 0.98,
      "metadata": {
        "statis_dt": "20250711",
        "knowledge_type": "INDEX",
        "doc_id": "CWFX_INDEX_METADATA",
        "doc_name": "财务分析指标元数据",
        "is_valid": "1",
        "label_1_name": "财务分析指标查询",
        "label_1_id": "cwfx_index",
        "label_2_name": "行业均值",
        "label_2_id": "HYJZ",
        "knowledge_id": "gd0200101",
        "knowledge_content": "营业利润行业均值",
        "knowledge_sup": "营业利润行业均值",
        "search_method": "MDI",
        "data_source": "财报分析",
        "dep_name": "总行数管",
        "backup_field1": "万元",
        "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围"
      }
    },
    {
      "kpi_name": "营业收入行业均值",
      "kpi_id": "gd0200102",
      "scene": "cwfx_index",
      "scene_name": "财务分析指标查询",
      "score": 0.95,
      "metadata": {
        "statis_dt": "20250711",
        "knowledge_type": "INDEX",
        "doc_id": "CWFX_INDEX_METADATA",
        "doc_name": "财务分析指标元数据",
        "is_valid": "1",
        "label_1_name": "财务分析指标查询",
        "label_1_id": "cwfx_index",
        "label_2_name": "行业均值",
        "label_2_id": "HYJZ",
        "knowledge_id": "gd0200102",
        "knowledge_content": "营业收入行业均值",
        "knowledge_sup": "营业收入行业均值",
        "search_method": "MDI",
        "data_source": "财报分析",
        "dep_name": "总行数管",
        "backup_field1": "万元",
        "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围"
      }
    }
  ]
}
```

**核心逻辑：**

1. **向量召回阶段**：
   - 对每个指标名称调用Hybase向量库检索
   - 过滤条件：`metadata['knowledge_type']=='INDEX'`（标识该条记录为指标信息）
   - 按相似度score排序，score越高相似度越高
   - 过滤：保留 `score >= retrieval_score` 的结果

2. **Rerank精排阶段**：
   - 将召回的指标名称与用户输入组成pairs
   - 调用BGE-Rerank模型重新打分
   - 按score降序排序，取前 `rerank_num` 条（默认5条）

3. **场景判断**：
   - 根据召回指标的metadata中的`label_1_id`字段确定所属场景
   - `label_1_name`字段包含场景的中文名称
   - 支持的场景：cwfx_index（财务分析）、cwfxkq_index（财务客群）、tj_ty_index（同业）、ncma_index（管会）、jg_index（监管）

4. **指标ID映射**：
   - `knowledge_id`字段包含标准指标ID（如：gd0200218）
   - `knowledge_content`字段包含标准指标名称
   - `backup_field1`字段包含指标的默认单位（如：元、万元、亿元、%等）

5. **降级策略**：
   - 如果召回为空，返回空列表，由上层决定如何处理
   - 如果Rerank失败，使用原始召回结果

**向量库元数据字段说明：**

向量库中每条指标记录的metadata包含以下关键字段：

| 字段名              | 类型   | 说明                                           | 示例值                   |
| ------------------- | ------ | ---------------------------------------------- | ------------------------ |
| `knowledge_id`      | string | 指标ID（标准唯一标识）                         | gd0200218                |
| `knowledge_content` | string | 指标名称（标准名称）                           | 营业收入行业均值（行内客户） |
| `knowledge_type`    | string | 知识类型，固定为"INDEX"表示这是指标信息        | INDEX                    |
| `label_1_id`        | string | 场景标识（一级分类ID）                         | cwfxkq_index             |
| `label_1_name`      | string | 场景名称（一级分类名称）                       | 财务分析客群指标查询     |
| `label_2_id`        | string | 二级分类ID                                     | KQHYJZ                   |
| `label_2_name`      | string | 二级分类名称                                   | 客群行业均值             |
| `backup_field1`     | string | 指标默认单位                                   | 元、万元、亿元、%        |
| `backup_field4`     | string | 数据可用时间范围                               | 2021年12月31日至2024年12月31日各年末数据范围 |
| `search_method`     | string | 查询方式（MDI或ANJING）                        | MDI                      |
| `data_source`       | string | 数据来源                                       | 财报分析                 |
| `doc_id`            | string | 文档ID（同一场景的指标共享同一个doc_id）       | CWFXKQ_INDEX_METADATA    |
| `doc_name`          | string | 文档名称                                       | 财务分析客群指标元数据   |
| `statis_dt`         | string | 元数据统计日期（格式：yyyyMMdd）               | 20250711                 |
| `is_valid`          | string | 是否有效（1=有效，0=无效）                     | 1                        |

---

### 3.3 函数调用算子

**算子名称：** `function_call_operator`

**功能说明：** 使用LLM的Function Call能力，根据用户问题、实体信息和指标召回结果，规划API调用方案，提取函数参数。支持5个场景（财务分析、财务客群、同业、管会、监管）。

**技术实现：** 
- 基于LLM的Function Calling能力
- 为每个场景定义Function Schema
- 使用Few-shot学习提高参数提取准确率

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围                                      | 说明               |
| ------------------- | ------ | -------- | ------ | --------------------------------------------- | ------------------ |
| `query`             | string | 是       | 无     | -                                             | 改写后的问题       |
| `entities`          | json   | 是       | 无     | -                                             | 实体抽取结果       |
| `mapped_indices`    | array  | 是       | 无     | -                                             | 指标映射结果       |
| `messages`          | array  | 否       | []     | -                                             | 历史记录           |
| `scene`             | string | 是       | 无     | cwfx/cwfxkq/tj_ty/ncma/jg                     | 场景标识           |
| `emp_id`            | string | 是       | 无     | -                                             | 员工ID             |
| `llm_service`       | json   | 是       | 无     | -                                             | LLM服务连接信息    |
| `time_context`      | json   | 否       | {}     | -                                             | 时间上下文         |

**输入示例：**

```json
{
  "query": "2023年通用设备制造业小型企业的流动资产周转率客群均值怎么样？",
  "entities": {
    "kpi_name": ["流动资产周转率客群均值"],
    "statis_dt": ["20231231"],
    "hy_name": ["通用设备制造业"],
    "cust_scale_name": ["小型"],
    "org_name": [],
    "meter": "元",
    "province_name": [],
    "area_name": [],
    "branch_name": []
  },
  "mapped_indices": [
    {
      "kpi_name": "流动资产周转率客群均值",
      "kpi_id": "COCAZ00010013BA1001M_001",
      "scene": "cwfx_index",
      "metadata": {
        "backup_field1": "元"
      }
    }
  ],
  "messages": [],
  "scene": "cwfx",
  "emp_id": "12056243",
  "llm_service": {
    "base_url": "https://api.xxx.com/v1",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-72b"
  },
  "time_context": {
    "last_year": "20231231",
    "last_2year": "20221231",
    "last_3year": "20211231",
    "last_6years": "20191231,20201231,20211231,20221231,20231231,20241130"
  }
}
```

**输出参数：**

| 参数名            | 类型  | 说明               |
| ----------------- | ----- | ------------------ |
| `function_params` | array | 提取的函数参数列表 |

**function_params 结构（财务分析场景示例）：**

```json
[
  {
    "function": "get_index_cwfx",
    "arguments": {
      "kpi_name": "流动资产周转率客群均值",
      "statis_dt": "20231231",
      "hy_name": "通用设备制造业",
      "cust_scale_name": "小型",
      "idx_val": "",
      "orderBy": "",
      "limit": "",
      "meter": "元"
    }
  }
]
```

**输出示例：**

```json
{
  "function_params": [
    {
      "function": "get_index_cwfx",
      "arguments": {
        "kpi_name": "流动资产周转率客群均值",
        "statis_dt": "20231231",
        "hy_name": "通用设备制造业",
        "cust_scale_name": "小型",
        "idx_val": "",
        "orderBy": "",
        "limit": "",
        "meter": "元"
      }
    }
  ]
}
```

**场景Function Schema定义：**

#### 3.4.1 财务分析场景（cwfx）

```json
{
  "name": "get_index_cwfx",
  "description": "查询除银行业之外的各行各业的财务指标信息，如制造业的行业均值、房地产总资产排名、零售业的平均净利率等",
  "parameters": {
    "type": "object",
    "properties": {
      "kpi_name": {
        "type": "string",
        "description": "指标名称，多个指标用逗号分隔"
      },
      "statis_dt": {
        "type": "string",
        "description": "数据日期，格式YYYYMMDD，多个日期用逗号分隔"
      },
      "hy_name": {
        "type": "string",
        "description": "行业名称，多个行业用逗号分隔"
      },
      "idx_val": {
        "type": "string",
        "description": "指标值限制条件，如'>100'、'<1000'、'[100,1000]'"
      },
      "orderBy": {
        "type": "string",
        "description": "排序方式，如'DESC'降序、'ASC'升序"
      },
      "limit": {
        "type": "string",
        "description": "返回数量限制"
      },
      "meter": {
        "type": "string",
        "description": "单位转换，如'亿元'、'万元'"
      }
    },
    "required": ["kpi_name"]
  }
}
```

#### 3.4.2 财务客群场景（cwfxkq）

```json
{
  "name": "get_index_cwfxkq",
  "description": "查询银行内部客群的财务标准值指标，如某客群的资产收益率、净利润等",
  "parameters": {
    "type": "object",
    "properties": {
      "kpi_name": {
        "type": "string",
        "description": "指标名称"
      },
      "statis_dt": {
        "type": "string",
        "description": "数据日期，格式YYYYMMDD"
      },
      "kq_name": {
        "type": "string",
        "description": "客群名称"
      },
      "hy_name": {
        "type": "string",
        "description": "行业名称"
      }
    },
    "required": ["kpi_name"]
  }
}
```

#### 3.4.3 同业场景（tj_ty）

```json
{
  "name": "get_index_tj_ty",
  "description": "查询银行同业对比指标，如各银行的市场份额、存贷款规模等",
  "parameters": {
    "type": "object",
    "properties": {
      "kpi_name": {
        "type": "string",
        "description": "指标名称"
      },
      "statis_dt": {
        "type": "string",
        "description": "数据日期，格式YYYYMMDD"
      },
      "bank_name": {
        "type": "string",
        "description": "银行名称，多个银行用逗号分隔"
      },
      "branch_name": {
        "type": "string",
        "description": "分行名称"
      }
    },
    "required": ["kpi_name"]
  }
}
```

#### 3.4.4 管会场景（ncma）

```json
{
  "name": "get_index_ncma",
  "description": "查询银行内部管理会计指标，如各分行的营业收入、成本费用等",
  "parameters": {
    "type": "object",
    "properties": {
      "kpi_name": {
        "type": "string",
        "description": "指标名称"
      },
      "statis_dt": {
        "type": "string",
        "description": "数据日期，格式YYYYMMDD"
      },
      "branch_name": {
        "type": "string",
        "description": "分行名称"
      },
      "department": {
        "type": "string",
        "description": "部门名称"
      }
    },
    "required": ["kpi_name"]
  }
}
```

#### 3.4.5 监管场景（jg）

```json
{
  "name": "get_index_jg",
  "description": "查询银行监管报表指标，如资本充足率、不良贷款率等",
  "parameters": {
    "type": "object",
    "properties": {
      "kpi_name": {
        "type": "string",
        "description": "指标名称"
      },
      "statis_dt": {
        "type": "string",
        "description": "数据日期，格式YYYYMMDD"
      },
      "report_type": {
        "type": "string",
        "description": "报表类型"
      }
    },
    "required": ["kpi_name"]
  }
}
```

**核心逻辑：**

1. **构建System Prompt**：
   - 场景描述（背景、能力）
   - Function Schema定义
   - Few-shot示例
   - 时间上下文

2. **构建User Prompt**：
   ```
   用户问题：{query}
   参考指标：{mapped_indices中的指标名称列表}
   回答：
   ```

3. **LLM调用**：
   - 使用chat completion接口
   - 启用function calling模式
   - 从响应中提取function_name和arguments

4. **结果解析**：
   - 提取JSON格式的函数调用信息
   - 验证必填参数
   - 返回结构化的function_params

---

### 3.4 参数处理算子

**算子名称：** `parameter_normalizer`

**功能说明：** 对提取的函数参数进行标准化处理，包括日期格式标准化、行业/机构/客群ID映射、单位转化、参数验证等。

**技术实现：** 
- 日期标准化：处理各种日期格式，修正非法日期
- ID映射：通过向量检索或本地数据库映射名称到ID
- 参数验证：检查必填参数、参数格式等

**输入参数：**

| 参数名            | 类型   | 是否必填 | 默认值 | 取值范围                  | 说明               |
| ----------------- | ------ | -------- | ------ | ------------------------- | ------------------ |
| `function_params` | array  | 是       | 无     | -                         | 函数参数列表       |
| `scene`           | string | 是       | 无     | cwfx/cwfxkq/tj_ty/ncma/jg | 场景标识           |
| `emp_id`          | string | 是       | 无     | -                         | 员工ID             |
| `vector_store`    | json   | 否       | null   | -                         | 向量检索库连接信息 |
| `embedding_service`| json  | 否       | null   | -                         | Embedding服务连接信息 |
| `database`        | json   | 否       | null   | -                         | 本地数据库连接信息 |

**输入示例：**

```json
{
  "function_params": [
    {
      "function": "get_index_cwfx",
      "arguments": {
        "kpi_name": "流动资产周转率客群均值",
        "statis_dt": "20231231",
        "hy_name": "通用设备制造业",
        "cust_scale_name": "小型",
        "idx_val": "",
        "orderBy": "",
        "limit": "",
        "meter": "元"
      }
    }
  ],
  "scene": "cwfx",
  "emp_id": "12056243",
  "vector_store": {
    "TRS_DATABASE_IP": "127.0.0.1",
    "TRS_DATABASE_PORT": 19530
  },
  "embedding_service": {
    "ApiName": "bge-m3-fengxian-new"
  },
  "database": {
    "host": "127.0.0.1",
    "database": "index_qa"
  }
}
```

**输出参数：**

| 参数名              | 类型  | 说明               |
| ------------------- | ----- | ------------------ |
| `normalized_params` | array | 标准化后的参数列表 |

**normalized_params 结构：**

```json
[
  {
    "function": "get_index_cwfx",
    "arguments": {
      "kpi_name": "流动资产周转率客群均值",
      "kpi_id": "COCAZ00010013BA1001M_001",
      "statis_dt": "20231231",
      "hy_name": "通用设备制造业",
      "hy_id": "HY001",
      "cust_scale_name": "小型",
      "idx_val": "",
      "orderBy": "",
      "limit": "",
      "meter": "元",
      "meter_type": "元"
    }
  }
]
```

**输出示例：**

```json
{
  "normalized_params": [
    {
      "function": "get_index_cwfx",
      "arguments": {
        "kpi_name": "流动资产周转率客群均值",
        "kpi_id": "COCAZ00010013BA1001M_001",
        "statis_dt": "20231231",
        "hy_name": "通用设备制造业",
        "hy_id": "HY001",
        "cust_scale_name": "小型",
        "idx_val": "",
        "orderBy": "",
        "limit": "",
        "meter": "元",
        "meter_type": "元"
      }
    }
  ]
}
```

**核心逻辑：**

#### 3.4.1 日期标准化（statis_dt_stand）

```python
def statis_dt_stand(date_string: str) -> str:
    """
    剔除非法日期，修正错误日期
    
    处理规则：
    1. 分割逗号分隔的日期列表
    2. 验证每个日期的合法性（年月日范围）
    3. 修正超出范围的日期（如2月30日 -> 2月28/29日）
    4. 如果所有日期都非法，使用上月末日期
    
    参数：
    date_string: 格式为'YYYYMMDD'的日期字符串，多个日期用逗号分隔
    
    返回：
    标准化后的日期字符串
    """
```

**示例**：
- 输入：`"20231231,20230931,20231301"`
- 输出：`"20231231,20230930"`（修正9月31日为9月30日，剔除13月）

#### 3.4.2 指标ID映射（index_stand）

```python
def index_stand(emp_id, index_list: list, index_dict: dict, 
                chat_label: str, index_meter_dict) -> tuple:
    """
    指标标准化，将指标名称映射到指标ID
    
    处理规则：
    1. 先在已有的index_dict中查找
    2. 如果未找到，通过向量检索召回
    3. 使用召回结果的第一个（Rerank后最相关的）
    4. 同时获取指标的单位信息（meter_type）
    
    返回：
    (index_id_list, index_dict_new, index_name_list, 
     index_meter_list, index_meter_dict_new)
    """
```

**示例**：
- 输入指标名称：`["营业利润行业均值", "营业收入行业均值"]`
- 输出指标ID：`"COCAZ00010013BA1001M_001,COCAZ00010013BA1001M_002"`
- 输出单位：`"万元,万元"`

#### 3.4.3 行业ID映射（hy_stand）

```python
def hy_stand(emp_id, hy_name_list: list, chat_label: str) -> tuple:
    """
    行业标准化，将行业名称映射到行业ID
    
    处理规则：
    1. 对每个行业名称调用向量检索
    2. 过滤条件：metadata['knowledge_type']=='HY'
    3. 按相似度排序，取第一个
    
    返回：
    (hy_id_list, hy_name_list_std)
    """
```

**示例**：
- 输入：`["零售业", "制造业"]`
- 输出：`("HY001,HY002", "零售业,制造业")`

#### 3.4.4 机构ID映射（org_stand）

同理，用于财务客群、同业、管会等场景的机构、客群、分行等实体的ID映射。

#### 3.4.5 单位转换（format_currency）

```python
def format_currency(target_unit: str, value: str, original_unit: str) -> str:
    """
    单位转换
    
    支持的单位：元、万元、亿元
    
    示例：
    - 1000000（元） -> 100（万元）
    - 10000（万元） -> 1（亿元）
    """
```

---

### 3.5 接口查询算子

**算子名称：** `api_query_operator`

**功能说明：** 封装MDI/ESF接口调用，处理不同场景的业务逻辑（财务分析、财务客群、同业、管会、监管），进行权限判断和错误处理。

**技术实现：** 
- 调用ESF接口（企业服务总线）
- 封装MDI接口（多维指标查询）
- 处理接口返回码和异常
- 支持数据降级和重试

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围                  | 说明               |
| ------------------- | ------ | -------- | ------ | ------------------------- | ------------------ |
| `normalized_params` | array  | 是       | 无     | -                         | 标准化后的参数     |
| `scene`             | string | 是       | 无     | cwfx/cwfxkq/tj_ty/ncma/jg | 场景标识           |
| `emp_id`            | string | 是       | 无     | -                         | 员工ID（权限控制） |
| `esf_config`        | json   | 是       | 无     | -                         | ESF接口配置        |

**esf_config 示例：**

```json
{
  "esf_config": {
    "url_esf": "http://esb.spdbbiz.com:7603/services/S120021484",
    "sys_code": "03650004",
    "sys2_code": "05600004",
    "rule_name": "get_mdi_index",
    "token": "xxxx"
  }
}
```

**输入示例：**

```json
{
  "normalized_params": [
    {
      "function": "get_index_cwfx",
      "arguments": {
        "kpi_name": "流动资产周转率客群均值",
        "kpi_id": "COCAZ00010013BA1001M_001",
        "statis_dt": "20231231",
        "hy_name": "通用设备制造业",
        "hy_id": "HY001",
        "cust_scale_name": "小型",
        "meter_type": "元"
      }
    }
  ],
  "scene": "cwfx",
  "emp_id": "12056243",
  "esf_config": {
    "url_esf": "http://esb.spdbbiz.com:7603/services/S120021484",
    "sys_code": "03650004",
    "sys2_code": "05600004",
    "rule_name": "get_mdi_index",
    "token": "xxxx"
  }
}
```

**输出参数：**

| 参数名     | 类型  | 说明               |
| ---------- | ----- | ------------------ |
| `raw_data` | array | 接口返回的原始数据 |

**raw_data 结构：**

```json
[
  {
    "msg": "success",
    "code": "200",
    "data": [
      {
        "idx_name": "流动资产周转率客群均值",
        "idx_cd": "COCAZ00010013BA1001M_001",
        "idy_name": "通用设备制造业",
        "idy_cd": "HY001",
        "cust_scale_name": "小型",
        "idx_dt": "2023-12-31",
        "COCAZ00010013BA1001M": "1.23"
      }
    ],
    "mdiIdGroup": ["COCAZ00010013BA1001M"]
  }
]
```

**输出示例：**

```json
{
  "raw_data": [
    {
      "msg": "success",
      "code": "200",
      "data": [
        {
          "idx_name": "流动资产周转率客群均值",
          "idx_cd": "COCAZ00010013BA1001M_001",
          "idy_name": "通用设备制造业",
          "idy_cd": "HY001",
          "cust_scale_name": "小型",
          "idx_dt": "2023-12-31",
          "COCAZ00010013BA1001M": "1.23"
        }
      ],
      "mdiIdGroup": ["COCAZ00010013BA1001M"]
    }
  ]
}
```

**核心逻辑：**

#### 3.5.1 ESF接口调用封装

```python
def api_send_esf(function_args_input: dict, token: str, rule_name: str, 
                 emp_id: str, send_global_seq_no: str) -> tuple:
    """
    发送ESF接口请求
    
    参数：
    - function_args_input: 接口参数
    - token: 接口token
    - rule_name: 规则名称
    - emp_id: 员工ID
    - send_global_seq_no: 全局序列号（用于追踪）
    
    返回：
    (receive_msg, receive_code)
    - receive_msg: 接口返回的JSON字符串
    - receive_code: 状态码（200=成功, 其他=失败）
    """
```

**状态码说明**：
- `100`：初始状态
- `101`：接口连接失败
- `102`：ESF返回失败
- `103`：接口返回为空
- `104`：安鲸接口失败
- `105`：无权限
- `106`：部分权限
- `107`：部分或全部数据缺失
- `200`：返回正常

#### 3.5.2 MDI接口参数构建

```python
def build_mdi_params(function_args: dict, scene: str) -> dict:
    """
    构建MDI接口参数
    
    不同场景的参数构建规则：
    
    1. 财务分析场景（cwfx）：
       - mdiId: 'COCAZ00010013BA1001M'
       - selectWD: 'idx_name,idx_cd,idy_name,idx_dt'
       - selectDL: '000'
       - whereParam: 拼接查询条件
       - orderBy: 排序条件
       - limit: 数量限制
    
    2. 财务客群场景（cwfxkq）：
       类似财务分析，但mdiId不同
    
    3. 同业场景（tj_ty）：
       包含银行对比维度
    
    4. 管会场景（ncma）：
       包含分行、部门维度
    
    5. 监管场景（jg）：
       包含报表类型维度
    """
```

#### 3.5.3 数据降级与重试

```python
def get_index_with_fallback(function_args: dict, emp_id: str, 
                            max_retry: int = 3) -> tuple:
    """
    带降级策略的接口查询
    
    降级策略：
    1. 如果查询失败或无数据，尝试调整日期：
       - 先尝试标准化日期（映射到最近的可用日期）
       - 如果仍失败，尝试上一年同期
       - 如果仍失败，尝试下一年同期
       - 最多重试3次
    
    2. 如果权限不足（code=2），直接返回权限错误
    
    3. 如果数据缺失（code=201），返回"数据未引入"提示
    """
```

**日期降级示例**：
- 用户查询：2024-12-31
- 可用日期：2019-12-31, 2020-12-31, 2021-12-31, 2022-12-31, 2023-12-31
- 第1次查询：2024-12-31（无数据）
- 第2次查询：2023-12-31（最近的可用日期）
- 返回2023年数据

---

### 3.6 结果格式化算子

**算子名称：** `result_formatter`

**功能说明：** 对查询结果进行格式化，包括字段映射、单位转换展示、表格渲染、生成BI链接等。

**技术实现：** 
- 字段映射：将接口返回的字段名映射为中文显示名
- 单位转换：根据指标单位类型进行数值转换
- 表格渲染：生成HTML表格
- BI链接生成：调用BI平台API生成可视化链接

**输入参数：**

| 参数名      | 类型   | 是否必填 | 默认值 | 取值范围                  | 说明           |
| ----------- | ------ | -------- | ------ | ------------------------- | -------------- |
| `raw_data`  | array  | 是       | 无     | -                         | 原始数据       |
| `scene`     | string | 是       | 无     | cwfx/cwfxkq/tj_ty/ncma/jg | 场景标识       |
| `query`     | string | 是       | 无     | -                         | 用户问题       |
| `graph_type`| string | 否       | "柱状图"| -                        | 图表类型       |
| `bi_config` | json   | 否       | null   | -                         | BI配置信息     |
| `emp_id`    | string | 否       | ""     | -                         | 员工ID（用于BI链接） |

**bi_config 示例：**

```json
{
  "bi_config": {
    "work_id": "1",
    "host": "https://bi.example.com",
    "auth_url": "https://bi.example.com/api/auth",
    "key": "bi_api_key_xxxx"
  }
}
```

**输入示例：**

```json
{
  "raw_data": [
    {
      "msg": "success",
      "code": "200",
      "data": [
        {
          "idx_name": "流动资产周转率客群均值",
          "idx_cd": "COCAZ00010013BA1001M_001",
          "idy_name": "通用设备制造业",
          "idy_cd": "HY001",
          "cust_scale_name": "小型",
          "idx_dt": "2023-12-31",
          "COCAZ00010013BA1001M": "1.23"
        }
      ],
      "mdiIdGroup": ["COCAZ00010013BA1001M"]
    }
  ],
  "scene": "cwfx",
  "query": "2023年通用设备制造业小型企业的流动资产周转率客群均值怎么样？",
  "graph_type": "表格",
  "bi_config": {
    "work_id": "1",
    "host": "https://bi.example.com"
  },
  "emp_id": "12056243"
}
```

**输出参数：**

| 参数名             | 类型 | 说明             |
| ------------------ | ---- | ---------------- |
| `formatted_result` | json | 格式化后的结果   |

**formatted_result 结构：**

```json
{
  "table_data": {
    "headers": ["指标名", "行业名", "客群规模", "数据日期", "指标值"],
    "rows": [
      ["流动资产周转率客群均值", "通用设备制造业", "小型", "2023-12-31", "1.23"]
    ]
  },
  "summary": {
    "total_count": 1,
    "date_range": "2023-12-31"
  },
  "bi_link": "https://bi.example.com/view?token=xxxx&work_id=1"
}
```

**输出示例：**

```json
{
  "formatted_result": {
    "table_data": {
      "headers": ["指标名", "行业名", "客群规模", "数据日期", "指标值"],
      "rows": [
        ["流动资产周转率客群均值", "通用设备制造业", "小型", "2023-12-31", "1.23"]
      ]
    },
    "summary": {
      "total_count": 1,
      "date_range": "2023-12-31"
    },
    "bi_link": "https://bi.example.com/view?token=xxxx&work_id=1"
  }
}
```

**核心逻辑：**

#### 3.6.1 字段映射

```python
FIELD_MAPPING = {
    "idx_name": "指标名",
    "idx_cd": "指标代码",  # 通常不展示
    "idy_name": "行业名",
    "idy_cd": "行业代码",  # 通常不展示
    "idx_dt": "数据日期",
    "COCAZ00010013BA1001M": "指标值",
    "RANK": "排名"
}

def map_fields(data: list) -> list:
    """
    将接口返回字段映射为中文显示名
    
    规则：
    1. idx_cd、idy_cd等ID字段不展示
    2. 值字段（如COCAZ00010013BA1001M）映射为"指标值"
    3. 如果指标值为null，则该行不展示
    """
```

#### 3.6.2 单位转换展示

```python
def format_currency_display(value: str, unit: str, original_unit: str) -> str:
    """
    单位转换并添加单位后缀
    
    示例：
    - 1.23（无需转换，原始单位：元） -> "1.23"
    - 1234567.89（万元，原始单位：元） -> "123.46万元"
    
    注意：
    - 如果 unit 与 original_unit 相同，则不进行转换
    - 如果指标为比率类指标（无单位），则直接显示数值
    """
```

#### 3.6.3 表格渲染

```python
def render_table(data: list) -> dict:
    """
    渲染为表格数据结构
    
    返回：
    {
        "headers": ["列名1", "列名2", ...],
        "rows": [
            ["值1", "值2", ...],
            ["值1", "值2", ...],
        ]
    }
    """
```

#### 3.6.4 BI链接生成

```python
def generate_bi_link(data: list, graph_type: str, bi_config: dict, 
                     emp_id: str) -> str:
    """
    生成BI可视化链接
    
    流程：
    1. 构建BI查询参数（包含指标ID、时间、维度等）
    2. 调用BI平台鉴权接口获取token
    3. 拼接BI链接：{host}/view?token={token}&work_id={work_id}&query={query}
    
    参数说明：
    - graph_type: 图表类型（柱状图、折线图等）
    - query: BI查询参数，包含：
      - kpi_ids: 指标ID列表
      - dimensions: 维度（如行业、日期）
      - filters: 过滤条件
      - chart_type: 图表类型
    
    返回：
    BI链接URL
    """
```

**BI查询参数示例**：

```json
{
  "kpi_ids": ["COCAZ00010013BA1001M_001"],
  "dimensions": ["idy_name", "cust_scale_name", "idx_dt"],
  "filters": {
    "idy_cd": ["HY001"],
    "cust_scale_name": ["小型"],
    "idx_dt": ["2023-12-31"]
  },
  "chart_type": "table",
  "title": "2023年通用设备制造业小型企业的流动资产周转率客群均值"
}
```

#### 3.6.5 错误处理

```python
def format_error_message(code: str, msg: str) -> dict:
    """
    格式化错误消息
    
    错误码处理：
    - 100: "输入参数有空值"
    - 201: "数据未引入，请检查指标和日期"
    - 300: "查询异常，请稍后重试"
    - 2: "当前暂无权限"
    
    返回：
    {
        "table_data": {"headers": [], "rows": []},
        "summary": {"error": true, "message": "..."},
        "bi_link": ""
    }
    """
```

---

## 4. 算子编排流程

### 4.1 完整流程示例

```python
async def execute_index_qa_pipeline(user_input: dict):
    """指标问答完整流程"""
    
    # ==================== 阶段1：FAQ召回 ====================
    faq_result = await faq_retriever(user_input)
    if faq_result["hit"]:
        return {"answer": faq_result["faq_answer"], "type": "faq"}
    
    # ==================== 阶段2：问题改写和意图识别 ====================
    rewrite_result = await query_rewriter(user_input)
    intent_result = await intent_classifier(rewrite_result)
    
    if intent_result["intent_label"] == "open_domain":
        return await answer_aggregator({
            "query": user_input["query"],
            "candidate_docs": [],
            "answer_type": "chat"
        })
    
    # ==================== 阶段3：实体抽取和指标映射 ====================
    entity_result = await entity_extractor({
        "query": rewrite_result["rewritten_query"],
        "messages": user_input["messages"],
        "llm_service": config["llm_service"],
        "time_context": get_time_context()
    })
    
    mapping_result = await index_mapper({
        "kpi_names": entity_result["entities"]["kpi_name"],
        "emp_id": user_input["emp_id"],
        "vector_store": config["vector_store"],
        "embedding_service": config["embedding_service"],
        "rerank_service": config["rerank_service"]
    })
    
    # ==================== 阶段4：并行场景查询 ====================
    scenes = ["cwfx", "cwfxkq", "tj_ty", "ncma", "jg"]
    scene_tasks = []
    
    for scene in scenes:
        scene_tasks.append(execute_scene_workflow(
            scene=scene,
            query=rewrite_result["rewritten_query"],
            entities=entity_result["entities"],
            mapped_indices=mapping_result["mapped_indices"],
            emp_id=user_input["emp_id"],
            config=config
        ))
    
    scene_results = await asyncio.gather(*scene_tasks, return_exceptions=True)
    
    # ==================== 阶段5：结果聚合 ====================
    valid_results = [r for r in scene_results if r and not isinstance(r, Exception)]
    
    final_answer = await answer_aggregator({
        "query": user_input["query"],
        "candidate_docs": [r["formatted_result"] for r in valid_results],
        "answer_type": "index_query"
    })
    
    return {
        "answer": final_answer["answer"],
        "table_data": [r["formatted_result"]["table_data"] for r in valid_results],
        "bi_links": [r["formatted_result"]["bi_link"] for r in valid_results if r["formatted_result"]["bi_link"]],
        "scenes": [{"scene": r["scene"], "scene_name": r["scene_name"]} for r in valid_results]
    }


async def execute_scene_workflow(scene: str, query: str, entities: dict, 
                                  mapped_indices: list, emp_id: str, config: dict):
    """执行单个场景的4个算子流程"""
    
    # 筛选该场景的指标
    scene_indices = [idx for idx in mapped_indices if idx["scene"] == f"{scene}_index"]
    if not scene_indices:
        return None
    
    # ① 函数调用算子
    function_call_result = await function_call_operator({
        "query": query,
        "entities": entities,
        "mapped_indices": scene_indices,
        "scene": scene,
        "emp_id": emp_id,
        "llm_service": config["llm_service"],
        "time_context": get_time_context()
    })
    
    if not function_call_result["function_params"]:
        return None
    
    # ② 参数处理算子
    normalized_result = await parameter_normalizer({
        "function_params": function_call_result["function_params"],
        "scene": scene,
        "emp_id": emp_id,
        "vector_store": config["vector_store"],
        "embedding_service": config["embedding_service"],
        "database": config["database"]
    })
    
    # ③ 接口查询算子
    query_result = await api_query_operator({
        "normalized_params": normalized_result["normalized_params"],
        "scene": scene,
        "emp_id": emp_id,
        "esf_config": config["esf_config"]
    })
    
    # ④ 结果格式化算子
    format_result = await result_formatter({
        "raw_data": query_result["raw_data"],
        "scene": scene,
        "query": query,
        "graph_type": "表格",  # 默认使用表格展示
        "bi_config": config.get("bi_config"),
        "emp_id": emp_id
    })
    
    return {
        "scene": scene,
        "scene_name": get_scene_name(scene),
        "formatted_result": format_result["formatted_result"]
    }
```

### 4.2 错误处理与降级策略

| 阶段             | 错误类型            | 降级策略                 |
| ---------------- | ------------------- | ------------------------ |
| 实体抽取         | LLM调用失败         | 返回错误提示             |
| 指标映射         | 向量库连接失败      | 返回"检索服务异常"       |
| 指标映射         | 召回为空            | 返回"未找到相关指标"     |
| 函数调用         | LLM调用失败         | 使用默认参数             |
| 参数处理         | ID映射失败          | 使用原始名称             |
| 接口查询         | ESF接口调用失败     | 返回"接口调用失败"       |
| 接口查询         | 无数据              | 尝试日期降级（最多3次）  |
| 接口查询         | 无权限              | 返回"当前暂无权限"       |
| 结果格式化       | 格式化失败          | 返回原始数据             |
| BI链接生成       | BI接口调用失败      | 不生成BI链接             |
| 场景并行查询     | 部分场景失败        | 返回成功场景的结果       |
| 场景并行查询     | 全部场景失败        | 返回"查询失败"提示       |

---

## 5. 配置管理

### 5.1 全局配置示例

```json
{
  "llm_service": {
    "base_url": "https://api.xxx.com/v1",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-72b",
    "temperature": 0.1,
    "top_p": 0.1
  },
  "vector_store": {
    "TRS_DATABASE_IP": "127.0.0.1",
    "TRS_DATABASE_PORT": 19530,
    "TRS_DATABASE_USER": "root",
    "TRS_DATABASE_PD": "xxxx",
    "TRS_DATABASE_DB": "xxxx",
    "TRS_DATABASE_LICENSE": "xxxx"
  },
  "embedding_service": {
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-m3-fengxian-new"
  },
  "rerank_service": {
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-rerank-fengxian-new"
  },
  "database": {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": "xxxx",
    "database": "index_qa",
    "charset": "utf8mb4"
  },
  "esf_config": {
    "url_esf": "http://esb.spdbbiz.com:7603/services/S120021484",
    "sys_code": "03650004",
    "sys2_code": "05600004",
    "rule_name": "get_mdi_index",
    "token": "xxxx"
  },
  "bi_config": {
    "work_id": "1",
    "host": "https://bi.example.com",
    "auth_url": "https://bi.example.com/api/auth",
    "key": "bi_api_key_xxxx"
  },
  "retrieval": {
    "retrieve_num": 15,
    "rerank_num": 5,
    "retrieval_score": 0.7,
    "confirmation_score": 0.4,
    "rerank_threshold": 0.7,
    "org_score": 0.7,
    "faq_score": 0.1
  }
}
```

---

## 6. 附录

### 6.1 术语表

| 术语             | 说明                                                         |
| ---------------- | ------------------------------------------------------------ |
| 指标             | 金融业务指标，如资产收益率、净利润等                         |
| 场景             | 指标查询场景，包括财务分析、财务客群、同业、管会、监管5个口径 |
| 财务分析（cwfx） | 财务分析场景，查询除银行业之外的各行各业的财务指标           |
| 财务客群（cwfxkq）| 财务客群场景，查询银行内部客群的财务标准值指标               |
| 同业（tj_ty）    | 同业场景，查询银行同业对比指标                               |
| 管会（ncma）     | 管会场景，查询银行内部管理会计指标                           |
| 监管（jg）       | 监管场景，查询银行监管报表指标                               |
| MDI接口          | Multi-Dimensional Index，多维指标查询接口                    |
| ESF接口          | Enterprise Service Framework，企业服务框架接口               |
| Function Call    | LLM的函数调用能力，使模型能够调用外部函数                    |
| Rerank           | 重排序，使用专门的模型对检索结果重新打分排序                 |
| 实体             | 从文本中提取的结构化信息，如指标名称、时间、机构等           |
| 向量召回         | 通过向量相似度检索相关文档                                   |

### 6.2 场景映射表

| 场景英文名 | 场景中文名       | 数据来源  | 主要用途                 |
| ---------- | ---------------- | --------- | ------------------------ |
| cwfx       | 上市公司标准值口径 | MDI接口   | 查询各行业财务指标       |
| cwfxkq     | 行内客户标准值口径 | MDI接口   | 查询客群财务指标         |
| tj_ty      | 同业指标口径     | MDI接口   | 查询同业对比指标         |
| ncma       | 内部经营指标口径 | 安鲸接口  | 查询内部管理会计指标     |
| jg         | 监管指标口径     | MDI接口   | 查询监管报表指标         |

### 6.3 参考资料

- 原始项目路径：`D:\Zpliu\Work\spdb\index_qa`
- 核心文件：
  - `src/index_qa_func.py` - 主流程实现
  - `src/retrieve_func.py` - 检索函数实现
  - `src/cwfx_index/cwfx_index.py` - 财务分析场景实现
  - `utils/function_call.py` - Function Call实现
  - `conf/prompt_template.py` - Prompt模板

---

**文档状态**: ✅ 完成  
**下一步**: 进行算子开发实现


