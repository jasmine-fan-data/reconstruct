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
| 5    | 查询构建算子                     | `index_query_builder`             | 场景查询 | 🆕 新增   |
| 6    | 查询调用算子                     | `index_query_caller`              | 场景查询 | 🆕 新增   |
| 7    | 结果格式化算子                   | `result_formatter`                | 场景查询 | 🆕 新增   |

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
                              [Function Call Operator 函数调用算子]
                              （自动识别所有场景，串行处理，每个场景选择最合适的函数）
                                         │
                                         ▼
                              并行执行多个场景（基于识别出的场景）
                                         │
                              每个场景串行执行以下3个算子：
                                         │
                                         ▼
                              [Parameter Normalizer 参数处理算子]
                                         │
                                         ▼
                              [Index Query Builder 查询构建算子]
                                         │
                                         ▼
                              [Index Query Caller 查询调用算子]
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

### 2.2 向量检索库（TRS）

```json
{
  "vector_store": {
    "TRS_DATABASE_IP": "127.0.0.1",
    "TRS_DATABASE_PORT": 19530,
    "TRS_DATABASE_DB": "index_qa_db",
    "TRS_DATABASE_LICENSE": "xxxx"
  }
}
```

**说明**：使用TRS作为向量检索库，支持向量相似度检索和全文检索。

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
    "TRS_DATABASE_IP": "127.0.0.1",
    "TRS_DATABASE_PORT": 19530,
    "TRS_DATABASE_DB": "index_qa_db",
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

**功能说明：** 使用LLM的Function Call能力，根据用户问题和指标映射结果，自动识别所有涉及的场景，为每个场景规划API调用方案并提取函数参数。支持5个场景（财务分析、财务客群、同业、管会、监管）的自动处理，每个场景选择最合适的一个函数。

**重要特性：**
- **自动场景识别**：从指标映射结果的 `scene` 字段自动识别所有涉及的场景，无需手动指定
- **多场景处理**：如果用户问题涉及多个场景的指标，算子会串行处理所有场景
- **场景隔离**：每个场景使用独立的 Function Schema、Few-shot 示例和提示词
- **按场景分组指标**：每个场景只使用属于该场景的指标作为参考
- **统一结果输出**：所有场景的函数调用结果统一返回在 `function_params` 数组中，每个元素标注所属场景

**技术实现：** 
- 基于LLM的Function Calling能力
- 自动从指标映射结果中检测并分组所有场景
- 为每个场景定义独立的Function Schema
- 使用Few-shot学习提高参数提取准确率
- 串行处理各场景，收集所有函数调用结果

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围                                      | 说明               |
| ------------------- | ------ | -------- | ------ | --------------------------------------------- | ------------------ |
| `query`             | string | 是       | 无     | -                                             | 改写后的问题       |
| `mapped_indices`    | array  | 是       | 无     | -                                             | 指标映射结果（包含场景信息） |
| `emp_id`            | string | 是       | 无     | -                                             | 员工ID             |
| `llm_service`       | json   | 是       | 无     | -                                             | LLM服务连接信息    |
| `messages`          | array  | 否       | []     | -                                             | 历史记录           |

**输入示例：**

```json
{
  "query": "2023年零售业的营业利润和通用设备制造业的营业收入怎么样？",
  "mapped_indices": [
    {
      "kpi_name": "营业利润行业均值",
      "kpi_id": "COCAZ00010013BA1001M_001",
      "scene": "cwfx_index",
      "scene_name": "上市公司标准值口径",
      "metadata": {
        "knowledge_content": "营业利润行业均值",
        "knowledge_id": "COCAZ00010013BA1001M_001",
        "label_1_id": "cwfx_index",
        "backup_field1": "万元"
      }
    },
    {
      "kpi_name": "营业收入行业均值",
      "kpi_id": "COCAZ00010013BA1001M_002",
      "scene": "cwfx_index",
      "scene_name": "上市公司标准值口径",
      "metadata": {
        "knowledge_content": "营业收入行业均值",
        "knowledge_id": "COCAZ00010013BA1001M_002",
        "label_1_id": "cwfx_index",
        "backup_field1": "万元"
      }
    }
  ],
  "emp_id": "12056243",
  "llm_service": {
    "base_url": "https://api.xxx.com/v1",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-72b"
  },
  "messages": []
}
```

**输出参数：**

| 参数名            | 类型  | 说明               |
| ----------------- | ----- | ------------------ |
| `function_params` | array | 提取的函数参数列表，包含所有场景的函数调用 |

**function_params 结构说明：**

每个元素包含：
- `function`: 函数名称（如 get_index_cwfx）
- `parameters`: 函数参数字典
- `scene`: 该函数所属的场景标识（如 cwfx、cwfxkq等）

**function_params 结构（财务分析场景示例）：**

```json
[
  {
    "function": "get_index_cwfx",
    "parameters": {
      "kpi_name": "营业利润行业均值",
      "statis_dt": "20231231",
      "hy_name": "零售业",
      "cust_scale_name": "",
      "idx_val": "",
      "orderBy": "",
      "limit": "",
      "meter": "万元"
    },
    "scene": "cwfx"
  }
]
```

**输出示例（多场景）：**

```json
{
  "function_params": [
    {
      "function": "get_index_cwfx",
      "parameters": {
        "kpi_name": "营业利润行业均值",
        "statis_dt": "20231231",
        "hy_name": "零售业",
        "cust_scale_name": "",
        "idx_val": "",
        "orderBy": "",
        "limit": "",
        "meter": "万元"
      },
      "scene": "cwfx"
    }
  ]
}
```

**核心逻辑：**

1. **场景分组**：
   - 从 `mapped_indices` 中提取每个指标的 `scene` 字段（如 "cwfx_index"）
   - 提取场景前缀（如 "cwfx"）进行分组
   - 得到场景到指标列表的映射：`{scene: [indices]}`

2. **串行处理各场景**：
   - 遍历每个场景及其对应的指标列表
   - 为每个场景执行独立的函数调用提取

3. **单场景处理流程**：
   
   a. **加载场景配置**：
      - 动态加载该场景的 Function Schema
      - 加载该场景的 Few-shot 示例
      - 加载该场景的提示词模板
   
   b. **构建System Prompt**：
      - 场景描述（背景、能力）
      - Function Schema定义
      - Few-shot示例
      - 时间上下文
   
   c. **构建User Prompt**：
      ```
      用户问题：{query}
      参考指标：{该场景的指标名称列表}
      回答：
      ```
   
   d. **LLM调用**：
      - 使用chat completion接口
      - 启用function calling模式
      - 传入该场景的 Function Schema
   
   e. **结果解析**：
      - 提取函数名称和参数
      - 添加场景标识
      - 验证必填参数

4. **结果汇总**：
   - 收集所有场景的函数调用结果
   - 合并为统一的 `function_params` 数组
   - 返回包含多个场景的函数调用列表

---

### 3.4 参数处理算子

**算子名称：** `parameter_normalizer`

**功能说明：** 对提取的函数参数进行标准化处理，包括日期格式标准化、行业/机构/客群ID映射、单位转化、参数验证等。支持处理多场景的函数参数列表。

**技术实现：** 
- 日期标准化：处理各种日期格式，修正非法日期
- ID映射：优先使用mapped_indices中的映射关系，避免重复检索向量库
- 参数验证：检查必填参数、参数格式等
- 多场景处理：自动识别每个函数的scene属性并应用相应的标准化规则

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                           |
| ------------------- | ------ | -------- | ------ | -------- | ---------------------------------------------- |
| `function_params`   | array  | 是       | 无     | -        | 函数参数列表（每个函数对象包含scene属性）      |
| `mapped_indices`    | array  | 是       | 无     | -        | 指标映射结果（包含kpi_name到kpi_id的映射）     |
| `emp_id`            | string | 是       | 无     | -        | 员工ID                                         |
| `vector_store`      | json   | 否       | null   | -        | 向量检索库连接信息（用于其他实体ID映射）       |
| `embedding_service` | json   | 否       | null   | -        | Embedding服务连接信息（用于其他实体ID映射）    |

**function_params 数组元素结构：**

| 字段名      | 类型   | 说明                                        |
| ----------- | ------ | ------------------------------------------- |
| `function`  | string | 函数名称                                    |
| `arguments` | object | 函数参数                                    |
| `scene`     | string | 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）       |

**mapped_indices 数组元素结构：**

| 字段名      | 类型   | 说明                                        |
| ----------- | ------ | ------------------------------------------- |
| `kpi_name`  | string | 标准指标名称                                |
| `kpi_id`    | string | 标准指标ID                                  |
| `scene`     | string | 场景标识（可选）                            |
| `metadata`  | object | 指标元数据（包含单位等信息）                |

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
      },
      "scene": "cwfx"
    }
  ],
  "mapped_indices": [
    {
      "kpi_name": "流动资产周转率客群均值",
      "kpi_id": "COCAZ00010013BA1001M_001",
      "scene": "cwfx_index",
      "metadata": {
        "backup_field1": "元",
        "knowledge_content": "流动资产周转率客群均值"
      }
    }
  ],
  "emp_id": "12056243",
  "vector_store": {
    "TRS_DATABASE_IP": "127.0.0.1",
    "TRS_DATABASE_PORT": 19530
  },
  "embedding_service": {
    "ApiName": "bge-m3-fengxian-new"
  }
}
```

**输出参数：**

| 参数名              | 类型  | 说明               |
| ------------------- | ----- | ------------------ |
| `normalized_params` | array | 标准化后的参数列表（每个元素包含scene属性） |

**normalized_params 数组元素结构：**

| 字段名      | 类型   | 说明                                        |
| ----------- | ------ | ------------------------------------------- |
| `function`  | string | 函数名称                                    |
| `arguments` | object | 标准化后的函数参数（包含ID映射、日期修正等）|
| `scene`     | string | 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）       |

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
      "cust_scale_id": "KQ001",
      "idx_val": "",
      "orderBy": "",
      "limit": "",
      "meter": "元",
      "meter_type": "元"
    },
    "scene": "cwfx"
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
      },
      "scene": "cwfx"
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

### 3.5 查询构建算子

**算子名称：** `index_query_builder`

**功能说明：** 根据标准化后的函数参数，构建指标查询接口所需的请求参数，支持MDI和安鲸（管会GGXX）两种接口类型。将业务参数转换为底层API调用所需的格式。

**技术实现：** 
- 根据场景和函数类型识别接口类型（MDI或安鲸）
- 构建MDI接口参数（mdiId、selectWD、selectDL、whereParam等）
- 构建安鲸接口参数（indexId、selectFields、queryConditions等）
- 保留原始函数信息供后续流程使用

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明               |
| ------------------- | ------ | -------- | ------ | -------- | ------------------ |
| `normalized_params` | array  | 是       | 无     | -        | 标准化后的参数列表 |

**normalized_params 数组元素结构：**

| 字段名      | 类型   | 说明                                        |
| ----------- | ------ | ------------------------------------------- |
| `function`  | string | 函数名称                                    |
| `arguments` | object | 标准化后的函数参数（包含ID映射、日期修正等）|
| `scene`     | string | 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）       |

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
      },
      "scene": "cwfx"
    },
    {
      "function": "get_index_ncma",
      "arguments": {
        "kpi_name": "某管会指标",
        "kpi_id": "NCMA_001",
        "statis_dt": "20231231",
        "branch_name": "深圳分行",
        "branch_id": "BR001"
      },
      "scene": "ncma"
    }
  ]
}
```

**输出参数：**

| 参数名         | 类型  | 说明                                 |
| -------------- | ----- | ------------------------------------ |
| `api_requests` | array | 构建好的API接口请求参数列表          |

**api_requests 数组元素结构：**

| 字段名          | 类型   | 说明                                           |
| --------------- | ------ | ---------------------------------------------- |
| `request_type`  | string | 接口类型（mdi 或 ggxx）                        |
| `api_params`    | object | API接口参数（根据接口类型结构不同）            |
| `function_info` | object | 原始函数信息（透传，用于后续结果映射）         |
| `scene`         | string | 场景标识                                       |

**输出示例：**

```json
{
  "api_requests": [
    {
      "request_type": "mdi",
      "api_params": {
        "mdiId": "COCAZ00010013BA1001M",
        "selectWD": "idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt",
        "selectDL": "000",
        "whereParam": "{\"idx_cd\":[\"COCAZ00010013BA1001M_001\"],\"idy_cd\":[\"HY001\"],\"cust_scale_name\":[\"小型\"],\"idx_dt\":[\"2023-12-31\"]}",
        "orderBy": "",
        "limit": ""
      },
      "function_info": {
        "function": "get_index_cwfx",
        "arguments": {
          "kpi_name": "流动资产周转率客群均值",
          "kpi_id": "COCAZ00010013BA1001M_001",
          "statis_dt": "20231231",
          "hy_name": "通用设备制造业",
          "meter_type": "元"
        }
      },
      "scene": "cwfx"
    },
    {
      "request_type": "ggxx",
      "api_params": {
        "indexId": "NCMA_001",
        "selectFields": "idx_name,idx_cd,branch_name,branch_cd,idx_dt",
        "queryConditions": {
          "idx_cd": "NCMA_001",
          "branch_cd": "BR001",
          "idx_dt": "2023-12-31"
        },
        "orderBy": "",
        "limit": 100
      },
      "function_info": {
        "function": "get_index_ncma",
        "arguments": {
          "kpi_name": "某管会指标",
          "kpi_id": "NCMA_001",
          "statis_dt": "20231231",
          "branch_name": "深圳分行"
        }
      },
      "scene": "ncma"
    }
  ]
}
```

**核心逻辑：**

#### 3.5.1 接口类型识别

```python
def identify_request_type(scene: str, function: str) -> str:
    """
    根据场景和函数名识别接口类型
    
    规则：
    - 管会场景（ncma）使用安鲸接口（ggxx）
    - 其他场景（cwfx、cwfxkq、tj_ty、jg）使用MDI接口（mdi）
    
    返回：
    "mdi" 或 "ggxx"
    """
    if scene == "ncma":
        return "ggxx"
    return "mdi"
```

#### 3.5.2 MDI接口参数构建

```python
def build_mdi_params(function_args: dict, scene: str) -> dict:
    """
    构建MDI接口参数
    
    不同场景的参数构建规则：
    
    1. 财务分析场景（cwfx）：
       - mdiId: 从kpi_id中提取（去掉后缀）
       - selectWD: 'idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt'
       - selectDL: '000'
       - whereParam: JSON格式的查询条件
       - orderBy: 排序条件（可选）
       - limit: 数量限制（可选）
    
    2. 财务客群场景（cwfxkq）：
       - 类似财务分析，但mdiId不同
       - selectWD包含客群相关字段
    
    3. 同业场景（tj_ty）：
       - 包含银行对比维度字段
       - selectWD: 'idx_name,idx_cd,bank_name,bank_cd,idx_dt'
    
    4. 监管场景（jg）：
       - 包含报表类型维度
       - selectWD: 'idx_name,idx_cd,report_type,idx_dt'
    
    返回：
    {
        "mdiId": "COCAZ00010013BA1001M",
        "selectWD": "idx_name,idx_cd,idy_name,idx_dt",
        "selectDL": "000",
        "whereParam": "{\"idx_cd\":[\"xxx\"],\"idy_cd\":[\"xxx\"]}",
        "orderBy": "",
        "limit": ""
    }
    """
```

#### 3.5.3 安鲸接口参数构建

```python
def build_ggxx_params(function_args: dict, scene: str) -> dict:
    """
    构建安鲸（管会GGXX）接口参数
    
    管会场景（ncma）参数构建规则：
    - indexId: 指标ID（kpi_id）
    - selectFields: 要查询的字段列表
    - queryConditions: 查询条件（字典格式）
    - orderBy: 排序条件（可选）
    - limit: 数量限制（默认100）
    
    返回：
    {
        "indexId": "NCMA_001",
        "selectFields": "idx_name,idx_cd,branch_name,branch_cd,idx_dt",
        "queryConditions": {
            "idx_cd": "NCMA_001",
            "branch_cd": "BR001",
            "idx_dt": "2023-12-31"
        },
        "orderBy": "",
        "limit": 100
    }
    """
```

---

### 3.6 查询调用算子

**算子名称：** `index_query_caller`

**功能说明：** 调用指标查询接口获取数据，支持MDI和安鲸两种接口，处理接口返回码、异常、权限判断，支持降级重试机制。封装ESF接口调用的底层逻辑。

**技术实现：** 
- 调用ESF接口（企业服务总线）
- 支持MDI和安鲸两种接口类型
- 处理接口返回码和异常
- 支持数据降级和重试（日期回退）
- 权限验证和错误处理

**输入参数：**

| 参数名             | 类型    | 是否必填 | 默认值 | 取值范围 | 说明                               |
| ------------------ | ------- | -------- | ------ | -------- | ---------------------------------- |
| `api_requests`     | array   | 是       | 无     | -        | API接口请求参数列表                |
| `emp_id`           | string  | 是       | 无     | -        | 员工ID（权限控制和日志追踪）       |
| `mdi_service`      | object  | 是       | 无     | -        | MDI ESF API服务配置                |
| `ggxx_service`     | object  | 是       | 无     | -        | 安鲸 ESF API服务配置               |
| `call_esf_url`     | string  | 是       | 无     | -        | ESF边车服务地址                    |
| `max_retry`        | integer | 否       | 3      | 1-5      | 最大重试次数（用于日期降级）       |
| `enable_fallback`  | boolean | 否       | true   | -        | 是否启用降级策略（日期回退）       |

**mdi_service 结构：**

```json
{
  "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
  "source_sys_id": "03650004",
  "consumer_id": "05600004",
  "rule_name": "get_mdi_index",
  "token": "mdi_token_xxxx"
}
```

**ggxx_service 结构：**

```json
{
  "api_url": "http://esb.spdbbiz.com:7603/services/S120021485",
  "source_sys_id": "03650005",
  "consumer_id": "05600005",
  "rule_name": "get_ggxx_index",
  "token": "ggxx_token_yyyy"
}
```

**输入示例：**

```json
{
  "api_requests": [
    {
      "request_type": "mdi",
      "api_params": {
        "mdiId": "COCAZ00010013BA1001M",
        "selectWD": "idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt",
        "selectDL": "000",
        "whereParam": "{\"idx_cd\":[\"COCAZ00010013BA1001M_001\"],\"idy_cd\":[\"HY001\"],\"cust_scale_name\":[\"小型\"],\"idx_dt\":[\"2023-12-31\"]}",
        "orderBy": "",
        "limit": ""
      },
      "function_info": {
        "function": "get_index_cwfx",
        "arguments": {
          "kpi_name": "流动资产周转率客群均值",
          "kpi_id": "COCAZ00010013BA1001M_001",
          "statis_dt": "20231231",
          "hy_name": "通用设备制造业",
          "meter_type": "元"
        }
      },
      "scene": "cwfx"
    }
  ],
  "emp_id": "12056243",
  "mdi_service": {
    "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
    "source_sys_id": "03650004",
    "consumer_id": "05600004",
    "rule_name": "get_mdi_index",
    "token": "mdi_token_xxxx"
  },
  "ggxx_service": {
    "api_url": "http://esb.spdbbiz.com:7603/services/S120021485",
    "source_sys_id": "03650005",
    "consumer_id": "05600005",
    "rule_name": "get_ggxx_index",
    "token": "ggxx_token_yyyy"
  },
  "call_esf_url": "http://localhost:8080",
  "max_retry": 3,
  "enable_fallback": true
}
```

**输出参数：**

| 参数名     | 类型  | 说明                   |
| ---------- | ----- | ---------------------- |
| `raw_data` | array | 接口返回的原始数据列表 |

**raw_data 数组元素结构：**

| 字段名          | 类型   | 说明                                   |
| --------------- | ------ | -------------------------------------- |
| `request_type`  | string | 接口类型（mdi/ggxx）                   |
| `scene`         | string | 场景标识                               |
| `function_info` | object | 原始函数信息（透传，用于后续结果映射） |
| `code`          | string | 状态码（200=成功，其他见状态码说明）   |
| `msg`           | string | 返回消息（success/失败原因）           |
| `data`          | array  | 数据数组（成功时有数据）               |

**输出示例：**

```json
{
  "raw_data": [
    {
      "request_type": "mdi",
      "scene": "cwfx",
      "function_info": {
        "function": "get_index_cwfx",
        "arguments": {
          "kpi_name": "流动资产周转率客群均值",
          "kpi_id": "COCAZ00010013BA1001M_001",
          "statis_dt": "20231231",
          "hy_name": "通用设备制造业",
          "meter_type": "元"
        }
      },
      "code": "200",
      "msg": "success",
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
      ]
    }
  ]
}
```

**核心逻辑：**

#### 3.6.1 ESF接口调用封装

```python
def call_esf_api(request_type: str, api_params: dict, service_config: dict,
                 call_esf_url: str, emp_id: str) -> tuple:
    """
    调用ESF接口
    
    参数：
    - request_type: 接口类型（mdi/ggxx）
    - api_params: API接口参数
    - service_config: 服务配置（mdi_service或ggxx_service）
    - call_esf_url: ESF边车地址
    - emp_id: 员工ID
    
    返回：
    (response_data, status_code, message)
    - response_data: 接口返回的数据
    - status_code: 状态码
    - message: 返回消息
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

#### 3.6.2 数据降级与重试

```python
def query_with_fallback(api_request: dict, emp_id: str, 
                        mdi_service: dict, ggxx_service: dict,
                        call_esf_url: str, max_retry: int = 3,
                        enable_fallback: bool = True) -> dict:
    """
    带降级策略的接口查询
    
    降级策略（仅当enable_fallback=True时启用）：
    1. 如果查询失败或无数据，尝试调整日期：
       - 先尝试标准化日期（映射到最近的可用日期）
       - 如果仍失败，尝试上一年同期
       - 如果仍失败，尝试下一年同期
       - 最多重试max_retry次
    
    2. 如果权限不足（code=105），直接返回权限错误
    
    3. 如果数据缺失（code=107），返回"数据未引入"提示
    
    返回：
    {
        "request_type": "mdi",
        "scene": "cwfx",
        "function_info": {...},
        "code": "200",
        "msg": "success",
        "data": [...]
    }
    """
```

**日期降级示例**：
- 用户查询：2024-12-31
- 可用日期：2019-12-31, 2020-12-31, 2021-12-31, 2022-12-31, 2023-12-31
- 第1次查询：2024-12-31（无数据）
- 第2次查询：2023-12-31（最近的可用日期）
- 返回2023年数据

#### 3.6.3 批量调用处理

```python
def call_multiple_apis(api_requests: list, emp_id: str,
                       mdi_service: dict, ggxx_service: dict,
                       call_esf_url: str, max_retry: int = 3,
                       enable_fallback: bool = True) -> list:
    """
    批量调用多个API请求
    
    处理逻辑：
    1. 遍历api_requests列表
    2. 对每个请求调用query_with_fallback
    3. 收集所有返回结果
    4. 即使部分请求失败，也返回所有结果
    
    返回：
    [
        {
            "request_type": "mdi",
            "scene": "cwfx",
            "function_info": {...},
            "code": "200",
            "msg": "success",
            "data": [...]
        },
        ...
    ]
    """
```

---

### 3.7 结果格式化算子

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

#### 3.7.1 字段映射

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

#### 3.7.2 单位转换展示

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

#### 3.7.3 表格渲染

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

#### 3.7.4 BI链接生成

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

#### 3.7.5 错误处理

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
    
    # ==================== 阶段4：函数调用（自动识别所有场景） ====================
    function_call_result = await function_call_operator({
        "query": rewrite_result["rewritten_query"],
        "mapped_indices": mapping_result["mapped_indices"],
        "emp_id": user_input["emp_id"],
        "llm_service": config["llm_service"],
        "messages": user_input["messages"]
    })
    
    # ==================== 阶段5：按场景并行查询 ====================
    # 根据函数调用结果按场景分组
    scene_function_map = {}
    for func_param in function_call_result["function_params"]:
        scene = func_param["scene"]
        if scene not in scene_function_map:
            scene_function_map[scene] = []
        scene_function_map[scene].append(func_param)
    
    # 并行执行各场景的后续处理
    scene_tasks = []
    for scene, func_params in scene_function_map.items():
        scene_tasks.append(execute_scene_workflow(
            scene=scene,
            query=rewrite_result["rewritten_query"],
            function_params=func_params,
            emp_id=user_input["emp_id"],
            config=config
        ))
    
    scene_results = await asyncio.gather(*scene_tasks, return_exceptions=True)
    
    # ==================== 阶段6：结果聚合 ====================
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


async def execute_scene_workflow(scene: str, query: str, function_params: list,
                                  emp_id: str, config: dict):
    """执行单个场景的4个算子流程（参数处理、查询构建、查询调用、结果格式化）"""
    
    if not function_params:
        return None
    
    # ① 参数处理算子（function_params中每个元素已包含scene属性）
    # 注意：这里需要传入对应场景的mapped_indices
    scene_mapped_indices = [idx for idx in mapping_result["mapped_indices"] 
                           if idx.get("scene", "").startswith(scene)]
    
    normalized_result = await parameter_normalizer({
        "function_params": function_params,
        "mapped_indices": scene_mapped_indices,
        "emp_id": emp_id,
        "vector_store": config["vector_store"],
        "embedding_service": config["embedding_service"]
    })
    
    # ② 查询构建算子
    build_result = await index_query_builder({
        "normalized_params": normalized_result["normalized_params"]
    })
    
    # ③ 查询调用算子
    query_result = await index_query_caller({
        "api_requests": build_result["api_requests"],
        "emp_id": emp_id,
        "mdi_service": config["mdi_service"],
        "ggxx_service": config["ggxx_service"],
        "call_esf_url": config["call_esf_url"],
        "max_retry": config.get("max_retry", 3),
        "enable_fallback": config.get("enable_fallback", True)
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
| 查询构建         | 参数构建失败        | 返回构建错误提示         |
| 查询调用         | ESF接口调用失败     | 返回"接口调用失败"       |
| 查询调用         | 无数据              | 尝试日期降级（最多3次）  |
| 查询调用         | 无权限              | 返回"当前暂无权限"       |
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
  "mdi_service": {
    "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
    "source_sys_id": "03650004",
    "consumer_id": "05600004",
    "rule_name": "get_mdi_index",
    "token": "mdi_token_xxxx"
  },
  "ggxx_service": {
    "api_url": "http://esb.spdbbiz.com:7603/services/S120021485",
    "source_sys_id": "03650005",
    "consumer_id": "05600005",
    "rule_name": "get_ggxx_index",
    "token": "ggxx_token_yyyy"
  },
  "call_esf_url": "http://localhost:8080",
  "max_retry": 3,
  "enable_fallback": true,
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


