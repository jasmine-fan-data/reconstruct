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
| 4    | 参数标准化算子                   | `parameter_normalizer`            | 场景查询 | 🆕 新增   |
| 5    | 查询调用算子                     | `index_query_caller`              | 场景查询 | 🆕 新增   |
| 6    | 结果格式化算子                   | `result_formatter`                | 数据转换 | 🆕 新增   |

**说明**：`parameter_normalizer` 算子已合并 `index_query_builder` 的功能，实现参数标准化、实体映射收集和API请求构建一体化处理。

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
                              [Parameter Normalizer 参数标准化算子]
                              （标准化参数、收集实体映射、构建API请求 - 一体化处理）
                                         │
                                         ▼
                              [Index Query Caller 查询调用算子]
                                         │
                                         ▼
                              [Result Formatter 结果格式化算子]
                              （将查询结果转换为Markdown表格）
                                        │
                                        ▼
                              合并多场景结果
                                        │
                                        ▼
                              [Answer Aggregator 答案聚合算子]
                              （基于Markdown格式的结构化数据生成答案）
                                        │
                                        ▼
                              输出最终结果（自然语言答案）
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

---

### 3.2 指标映射算子

**算子名称：** `index_mapper`

**功能说明：** 将用户提到的指标名称映射到标准指标ID，支持向量召回+Rerank精排，判断所属场景。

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

---

### 3.3 函数调用算子

**算子名称：** `function_call_operator`

**功能说明：** 使用LLM的Function Call能力，根据用户问题和指标映射结果，自动识别所有涉及的场景，为每个场景规划API调用方案并提取函数参数。支持5个场景（财务分析、财务客群、同业、管会、监管）的自动处理，每个场景选择最合适的一个函数。支持通过 `sense_list` 参数进行用户权限控制，过滤不允许查询的口径。

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围                                      | 说明               |
| ------------------- | ------ | -------- | ------ | --------------------------------------------- | ------------------ |
| `query`             | string | 是       | 无     | -                                             | 改写后的问题       |
| `mapped_indices`    | array  | 是       | 无     | -                                             | 指标映射结果（包含场景信息） |
| `emp_id`            | string | 是       | 无     | -                                             | 员工ID             |
| `sense_list`        | array  | 否       | []     | -                                             | 允许查询的口径列表，如 ['cwfx_index', 'ncma_index']。为空或不传参时代表可以查询所有口径 |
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
  "sense_list": ["cwfx_index", "ncma_index"],
  "llm_service": {
    "base_url": "https://api.xxx.com/v1",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-72b"
  },
  "messages": []
}
```

**sense_list 参数说明：**

- **不设置或设置为空列表** `[]`：允许查询所有口径（cwfx、cwfxkq、tj_ty、ncma、jg）
- **设置具体口径**：只允许查询指定口径，其他口径的指标会被过滤
  - 示例：`["cwfx_index", "ncma_index"]` - 只允许查询财务分析和管会口径
  - 示例：`["cwfx_index"]` - 只允许查询财务分析口径
- **口径格式**：支持 `cwfx_index` 或 `cwfx` 两种格式（算子内部会自动标准化）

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

---

### 3.4 参数标准化算子

**算子名称：** `parameter_normalizer`

**功能说明：** 对提取的函数参数进行标准化处理，同时收集实体ID-名称映射关系并构建API请求参数。功能包括：日期格式标准化、行业/机构/客群ID映射、单位转换、实体映射收集、API请求构建（支持MDI和安鲸两种接口）。支持处理多场景的函数参数列表。


**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                           |
| ------------------- | ------ | -------- | ------ | -------- | ---------------------------------------------- |
| `function_params`   | array  | 是       | 无     | -        | 函数参数列表（每个函数对象包含scene属性）      |
| `mapped_indices`    | array  | 是       | 无     | -        | 指标映射结果（包含kpi_name到kpi_id的映射，避免重复检索） |
| `emp_id`            | string | 是       | 无     | -        | 员工ID（用于权限控制）                         |
| `vector_store`      | json   | 否       | null   | -        | 向量检索库连接信息（可选，用于其他实体ID映射） |
| `embedding_service` | json   | 否       | null   | -        | Embedding服务连接信息（可选，用于其他实体ID映射） |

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

| 参数名         | 类型  | 说明                                             |
| -------------- | ----- | ------------------------------------------------ |
| `api_requests` | array | API请求参数列表（每个请求包含函数名称，便于追踪和调试）|
| `entities`     | object| 分类的ID-名称映射关系（按实体类型组织，用于结果反查）|

**api_requests 数组元素结构：**

| 字段名         | 类型   | 说明                                    |
| -------------- | ------ | --------------------------------------- |
| `function`     | string | 函数名称（如 get_index_cwfx）           |
| `request_type` | string | 接口类型（mdi 或 ggxx）                 |
| `api_params`   | object | API接口参数（根据接口类型结构不同）     |
| `scene`        | string | 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）   |

**entities 结构：**

按实体类型分类的ID到名称的映射字典：

**输出示例：**

```json
{
  "api_requests": [
    {
      "function": "get_index_cwfx",
      "request_type": "mdi",
      "api_params": {
        "mdiId": "COCAZ00010013BA1001M",
        "selectWD": "idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt",
        "selectDL": "000",
        "whereParam": "{\"idx_cd\":[\"COCAZ00010013BA1001M_001\"],\"idy_cd\":[\"HY001\"],\"idx_dt\":[\"2023-12-31\"]}",
        "orderBy": "",
        "limit": ""
      },
      "scene": "cwfx"
    }
  ],
  "entities": {
    "kpi": {
      "COCAZ00010013BA1001M_001": "流动资产周转率客群均值"
    },
    "industry": {
      "HY001": "通用设备制造业"
    },
    "organization": {},
    "customer_group": {
      "KQ001": "小型"
    },
    "bank": {},
    "department": {}
  }
}
```

---

### 3.5 查询调用算子

**算子名称：** `index_query_caller`

**功能说明：** 调用指标查询接口获取数据，支持MDI和安鲸两种接口，处理接口返回码、异常、权限判断，支持降级重试机制。对返回结果进行指标反查、筛选过滤、名称标准化处理。

**输入参数：**

| 参数名             | 类型    | 是否必填 | 默认值 | 取值范围 | 说明                               |
| ------------------ | ------- | -------- | ------ | -------- | ---------------------------------- |
| `api_requests`     | array   | 是       | 无     | -        | API接口请求参数列表                |
| `entities`         | object  | 否       | {}     | -        | 实体参数字典（来自parameter_normalizer的标准化实体参数，用于结果反查和名称映射）|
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
      "function": "get_index_cwfx",
      "request_type": "mdi",
      "api_params": {
        "mdiId": "COCAZ00010013BA1001M",
        "selectWD": "idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt",
        "selectDL": "000",
        "whereParam": "{\"idx_cd\":[\"COCAZ00010013BA1001M_001\"],\"idy_cd\":[\"HY001\"],\"cust_scale_name\":[\"小型\"],\"idx_dt\":[\"2023-12-31\"]}",
        "orderBy": "",
        "limit": ""
      },
      "scene": "cwfx"
    }
  ],
  "entities": {
    "index_dict": {
      "流动资产周转率客群均值": "COCAZ00010013BA1001M_001"
    },
    "industry_dict": {
      "通用设备制造业": "HY001"
    },
    "customer_group_dict": {
      "小型": "KQ001"
    }
  },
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

| 参数名         | 类型  | 说明                                                         |
| -------------- | ----- | ------------------------------------------------------------ |
| `query_result` | array | 经过指标反查、筛选过滤、名称标准化后的查询结果列表           |

**query_result 数组元素结构：**

| 字段名          | 类型   | 说明                                                   |
| --------------- | ------ | ------------------------------------------------------ |
| `request_type`  | string | 接口类型（mdi/ggxx）                                   |
| `scene`         | string | 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）                  |
| `data`          | array  | 标准化后的数据列表，字段名已映射为中文（如"指标名"、"指标值"等） |

**说明：**
- 算子内部会根据 `entities` 参数进行指标反查，将指标ID映射回指标名称
- 根据不同场景对字段进行标准化映射（如 `idx_name` → `指标名`，`COCAZ00010013BA1001M` → `指标值`）
- 自动过滤无效数据（如指标值为 null 的记录）
- 支持 Mock 模式，通过环境变量 `USE_MOCK=true` 启用（默认启用，方便测试）

**输出示例：**

```json
{
  "query_result": [
    {
      "request_type": "mdi",
      "scene": "cwfx",
      "data": [
        {
          "指标名": "流动资产周转率客群均值",
          "指标值": "1.23",
          "行业名": "通用设备制造业",
          "客群规模": "小型",
          "数据日期": "2023-12-31"
        }
      ]
    }
  ]
}
```

### 3.6 结果格式化算子

**算子名称：** `result_formatter`

**功能说明：** 将指标查询结果转换为Markdown表格格式，为答案聚合算子提供结构化数据。支持多场景结果处理，自动进行场景名称映射，输出格式直接对齐 `answer_aggregator` 的 `candidate_docs` 输入。

**输入参数：**

| 参数名         | 类型   | 是否必填 | 默认值 | 说明                                 |
| -------------- | ------ | -------- | ------ | ------------------------------------ |
| `query_result` | array  | 是       | 无     | 标准化后的查询结果（来自index_query_caller） |

**query_result 数组元素结构：**

| 字段名          | 类型   | 说明                                                   |
| --------------- | ------ | ------------------------------------------------------ |
| `request_type`  | string | 接口类型（mdi/ggxx）                                   |
| `scene`         | string | 场景标识（ncma_index/cwfx_index/cwfxkq_index/jg_index/tj_ty_index） |
| `data`          | array  | 标准化后的数据列表，字段名已映射为中文                 |

**输入示例：**

```json
{
  "query_result": [
    {
      "request_type": "mdi",
      "scene": "ncma_index",
      "data": [
        {
          "指标名称": "营业收入",
          "指标代码": "NCMA001",
          "分行名称": "上海分行",
          "机构代码": "310001",
          "客群规模": "大型企业",
          "指标值": 1000000.00,
          "单位": "万元",
          "日期": "2023-12-31"
        },
        {
          "指标名称": "营业利润",
          "指标代码": "NCMA002",
          "分行名称": "北京分行",
          "机构代码": "100001",
          "客群规模": "中小企业",
          "指标值": 250000.00,
          "单位": "万元",
          "日期": "2023-12-31"
        }
      ]
    },
    {
      "request_type": "mdi",
      "scene": "jg_index",
      "data": [
        {
          "监管指标": "资本充足率",
          "指标代码": "JG001",
          "机构名称": "浦发银行",
          "机构类型": "股份制银行",
          "指标值": 15.8,
          "监管要求": 10.5,
          "单位": "%",
          "报告期": "2023Q4"
        }
      ]
    }
  ]
}
```

**输出参数：**

| 参数名              | 类型  | 说明                                                         |
| ------------------- | ----- | ------------------------------------------------------------ |
| `formatted_results` | array | 格式化后的结果列表，可直接作为answer_aggregator的candidate_docs输入 |

**formatted_results 数组元素结构：**

| 字段名       | 类型   | 说明                                             |
| ------------ | ------ | ------------------------------------------------ |
| `content_no` | string | 场景标识（scene）                                |
| `content`    | string | 包含场景名称和Markdown表格的完整内容             |
| `score`      | number | 默认为1.0（精确查询结果）                        |

**输出示例：**

```json
{
  "formatted_results": [
    {
      "content_no": "ncma_index",
      "content": "**内部经营指标口径，来源于管理会计系统**\n\n| 指标名称 | 指标代码 | 分行名称 | 机构代码 | 客群规模 | 指标值 | 单位 | 日期 |\n| --- | --- | --- | --- | --- | --- | --- | --- |\n| 营业收入 | NCMA001 | 上海分行 | 310001 | 大型企业 | 1000000.0 | 万元 | 2023-12-31 |\n| 营业利润 | NCMA002 | 北京分行 | 100001 | 中小企业 | 250000.0 | 万元 | 2023-12-31 |",
      "score": 1.0
    },
    {
      "content_no": "jg_index",
      "content": "**监管指标口径，来源于金融监管统计报送系统**\n\n| 监管指标 | 指标代码 | 机构名称 | 机构类型 | 指标值 | 监管要求 | 单位 | 报告期 |\n| --- | --- | --- | --- | --- | --- | --- | --- |\n| 资本充足率 | JG001 | 浦发银行 | 股份制银行 | 15.8 | 10.5 | % | 2023Q4 |",
      "score": 1.0
    }
  ]
}
---

## 4. 附录

### 4.1 术语表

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

### 4.2 场景映射表

| 场景英文名 | 场景中文名       | 数据来源  | 主要用途                 |
| ---------- | ---------------- | --------- | ------------------------ |
| cwfx       | 上市公司标准值口径 | MDI接口   | 查询各行业财务指标       |
| cwfxkq     | 行内客户标准值口径 | MDI接口   | 查询客群财务指标         |
| tj_ty      | 同业指标口径     | MDI接口   | 查询同业对比指标         |
| ncma       | 内部经营指标口径 | 安鲸接口  | 查询内部管理会计指标     |
| jg         | 监管指标口径     | MDI接口   | 查询监管报表指标         |

---

**文档状态**: ✅ 完成  
**下一步**: 进行算子开发实现


