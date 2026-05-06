## 1. 基本信息

算子名称：指标映射算子

算子编号：index_mapper

## 2. 功能概述

将上游实体抽取算子识别出的指标名称通过向量检索与 Rerank 精排映射到标准指标 ID，同时输出所属场景分类及完整元数据。算子支持多索引库并发召回与可配置的相似度阈值，确保映射结果的准确性与多样性，例如：

- 输入：`["营业利润行业均值"]`
- 输出：`{"mapped_indices": [{"kpi_name": "营业利润行业均值", "kpi_id": "gd0200101", "scene": "cwfx_index", "scene_name": "上市公司标准值口径", "score": 0.98, "metadata": {...}}]}`

- 输入：`["流动资产周转率客群均值"]`
- 输出：`{"mapped_indices": [{"kpi_name": "流动资产周转率客群均值", "kpi_id": "gd0200105", "scene": "cwfxkq_index", "scene_name": "行内客户标准值口径", "score": 0.95, "metadata": {...}}]}`

## 3. 参数说明

### 3.1 输入参数

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                                                                                     |
| ------------------- | ------ | -------- | ------ | -------- | -------------------------------------------------------------------------------------------------------- |
| `kpi_name`          | array  | 是       | `[]`   | -        | 上游实体抽取算子输出的指标名称列表，每项为 `{"item": "指标名"}` 格式                                        |
| `emp_id`            | string | 是       | `""`   | -        | 员工ID，用于权限控制与数据范围限定                                                                        |
| `vector_store`      | object | 是       | `{}`   | -        | 向量检索库连接配置，含 `TRS_DATABASE_HOSTS`、`TRS_DATABASE_DB`、`TRS_DATABASE_LICENSE`                      |
| `embedding_service` | object | 是       | `{}`   | -        | Embedding 服务配置，含 `ModelSDKUrl`、`SourceSysId`、`ConsumerId`、`ServiceAdr`、`ServiceAction`、`ApiName` |
| `rerank_service`    | object | 是       | `{}`   | -        | Rerank 服务配置，含 `ModelSDKUrl`、`SourceSysId`、`ConsumerId`、`ServiceAdr`、`ServiceAction`、`ApiName`    |
| `index_config`      | array  | 是       | `[]`   | -        | 向量库索引配置列表，每项含 `index_name` 和 `top_k`，支持多索引并发召回                                     |
| `rerank_num`        | int    | 否       | `5`    | `1～50`  | Rerank 精排后保留的候选结果数量                                                                           |
| `retrieval_score`   | float  | 否       | `0.7`  | `0.0～1.0` | 向量检索召回阶段的相似度阈值，低于此值的候选结果将被过滤                                                   |

输入参数示例：

```json
{
  "kpi_name": [{"item": "营业利润行业均值"}, {"item": "流动资产周转率客群均值"}],
  "emp_id": "12056243",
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
    {"index_name": "cwfx_index", "top_k": 5},
    {"index_name": "cwfxkq_index", "top_k": 5}
  ],
  "rerank_num": 3,
  "retrieval_score": 0.7
}
```

### 3.2 输出参数

| 参数名          | 类型  | 说明                                                                                     |
| --------------- | ----- | ---------------------------------------------------------------------------------------- |
| `mapped_indices`| array | 成功映射的指标列表，每项含 `kpi_name`、`kpi_id`、`scene`、`scene_name`、`score`、`metadata` |

`mapped_indices` 数组元素字段说明：

| 字段名       | 类型   | 说明                                                     |
| ------------ | ------ | -------------------------------------------------------- |
| `kpi_name`   | string | 标准指标名称                                             |
| `kpi_id`     | string | 标准指标唯一标识符                                       |
| `scene`      | string | 指标所属场景标识                                         |
| `scene_name` | string | 指标所属场景名称                                         |
| `score`      | float  | 映射匹配相似度分数（Rerank 后得分，范围 0.0～1.0）        |
| `metadata`   | object | 完整的指标元数据信息，包含统计日期、数据来源、主管部门等 |

输出参数示例：

```json
{
  "mapped_indices": [
    {
      "kpi_name": "营业利润行业均值",
      "kpi_id": "gd0200101",
      "scene": "cwfx_index",
      "scene_name": "上市公司标准值口径",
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
      "kpi_name": "流动资产周转率客群均值",
      "kpi_id": "gd0200105",
      "scene": "cwfxkq_index",
      "scene_name": "行内客户标准值口径",
      "score": 0.95,
      "metadata": {
        "statis_dt": "20250711",
        "knowledge_type": "INDEX",
        "doc_id": "CWFXKQ_INDEX_METADATA",
        "doc_name": "财务分析客群指标元数据",
        "is_valid": "1",
        "label_1_name": "财务分析客群指标查询",
        "label_1_id": "cwfxkq_index",
        "label_2_name": "客群指标",
        "label_2_id": "KQZB",
        "knowledge_id": "gd0200105",
        "knowledge_content": "流动资产周转率客群均值",
        "knowledge_sup": "流动资产周转率客群均值",
        "search_method": "MDI",
        "data_source": "财报分析",
        "dep_name": "总行数管",
        "backup_field1": "元",
        "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围"
      }
    }
  ]
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import znwd_operators
import json

if __name__ == "__main__":
    demo_input = {
        "kpi_name": [{"item": "营业利润行业均值"}, {"item": "流动资产周转率客群均值"}],
        "emp_id": "12056243",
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
            {"index_name": "cwfx_index", "top_k": 5},
            {"index_name": "cwfxkq_index", "top_k": 5}
        ],
        "rerank_num": 3,
        "retrieval_score": 0.7
    }

    out = znwd_operators.run("index_mapper_1_0_0", demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```
.
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

处理逻辑说明：

1. 参数校验：检查 `kpi_name`、`emp_id`、`vector_store`、`embedding_service`、`rerank_service`、`index_config` 是否均已提供且有效。
2. 多索引向量召回：遍历 `index_config` 中的每个索引，对每个指标名称调用向量检索接口（本算子内为模拟实现），获取各索引的候选指标列表。
3. 归一化与过滤：将各索引召回结果归一化到 0～1 分数区间，根据 `retrieval_score` 阈值过滤低相似度候选。
4. Rerank 精排：将所有候选文档与原始指标名称进行 Rerank 重打分，按重排得分降序排序，保留前 `rerank_num` 条结果。
5. 构建映射结果：从精排结果的元数据中提取 `knowledge_id` 作为 `kpi_id`、`label_1_id` 作为 `scene`、`label_1_name` 作为 `scene_name`，连同得分和完整元数据一并输出。
