## 1. 基本信息

算子名称：参数标准化算子

算子编号：parameter_normalizer

## 2. 功能概述

对上游函数调用算子传入的函数参数进行标准化处理，包括日期格式修正、行业/机构/客群/指标等实体名称到 ID 的映射、单位转换，并构建下游 API 所需的请求参数（支持 MDI 与安鲸两种接口）。同时收集实体 ID 与名称的映射关系，供结果反查使用，例如：

- 输入：`{"function_params": [{"function": "get_index_cwfxkq", "arguments": "{\"kpi_name\": [\"流动资产周转率客群均值\"], \"hy_name\": [\"通用设备制造业\"], \"cust_scale_name\": [\"中型\", \"小型\"], \"statis_dt\": \"20231231\"}", "scene": "cwfxkq_index"}]}`
- 输出：`{"api_requests": [{"function": "get_index_cwfxkq", "request_type": "mdi", "api_params": "{...}", "scene": "cwfxkq"}], "entities_mapping": "{\"kpi\": {\"gd3c1762d0\": \"流动资产周转率客群均值\"}, \"industry\": {\"HY001\": \"通用设备制造业\"}, \"customer_group\": {\"KQ001\": \"中型\"}}"}`

- 输入：`{"function_params": [{"function": "get_index_jg", "arguments": "{\"kpi_name\": [\"单位存款\"], \"branch_name\": [\"北京分行\"], \"statis_dt\": \"20240831\"}", "scene": "jg_index"}]}`
- 输出：`{"api_requests": [{"function": "get_index_jg", "request_type": "mdi", "api_params": "{...}", "scene": "jg"}], "entities_mapping": "{\"kpi\": {...}, \"organization\": {...}}"}` 

## 3. 参数说明

### 3.1 输入参数

| 参数名              | 类型   | 是否必填 | 默认值   | 取值范围  |       说明                                                                                 |
| ------------------- | ------ | -------- | ------ | -------- | ----------------------------------------------------------------------------------------- |
| `function_params`   | array  | 是       | `[]`   | -        | 上游函数调用算子传入的函数参数列表，每项含 `function`、`arguments`、`scene` 字段。`arguments` 为 JSON 字符串，结构依场景动态变化 |
| `mapped_indices`    | array  | 是       | `[]`   | -        | 上游指标映射算子输出的指标列表，每项含 `kpi_name`、`kpi_id`、`scene`、`metadata` 等字段，用于指标 ID 映射及实体收集                     |
| `emp_id`            | string | 是       | `""`   | -        | 员工ID，用于权限控制与日志追踪                                                              |
| `vector_store`      | object | 否       | `{}`   | -        | 向量检索库连接信息，当前 Mock 实现未直接使用                                                 |
| `index_config`      | array  | 是       | `[]`   | -        | 向量库索引配置列表，每项含 `index_name` 和 `top_k`，用于实体映射检索                          |
| `embedding_service` | object | 否       | `{}`   | -        | Embedding 服务配置，当前 Mock 实现未直接使用                                                |

输入参数示例：

```json
{
  "function_params": [
    {
      "function": "get_index_cwfxkq",
      "arguments": "{\"kpi_name\": [\"流动资产周转率客群均值\"], \"hy_name\": [\"通用设备制造业\"], \"cust_scale_name\": [\"中型\", \"小型\"], \"statis_dt\": \"20231231\", \"index_value_n\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"无\"}",
      "scene": "cwfxkq_index"
    }
  ],
  "mapped_indices": [
    {
      "kpi_name": "流动资产周转率客群均值",
      "kpi_id": "gd3c1762d0",
      "scene": "cwfxkq_index",
      "scene_name": "行内客户标准值口径",
      "score": 0.98,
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
        "knowledge_id": "gd3c1762d0",
        "knowledge_content": "流动资产周转率客群均值",
        "knowledge_sup": "流动资产周转率客群均值",
        "search_method": "MDI",
        "data_source": "财报分析",
        "dep_name": "总行数管",
        "backup_field1": "元",
        "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围"
      }
    }
  ],
  "emp_id": "12056243",
  "vector_store": {
    "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
    "TRS_DATABASE_DB": "index_qa_db",
    "TRS_DATABASE_LICENSE": "xxxx"
  },
  "index_config": [
    { "index_name": "entity_mapping", "top_k": 5 }
  ],
  "embedding_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-m3-fengxian-new"
  }
}
```

### 3.2 输出参数

| 参数名             | 类型   | 说明                                                                                     |
| ------------------ | ------ | ---------------------------------------------------------------------------------------- |
| `api_requests`     | array  | 构建好的 API 请求参数列表，每项含 `function`、`request_type`、`api_params`、`scene` 字段。`api_params` 为 JSON 字符串 |
| `entities_mapping` | string | 按实体类型分类的 ID 到名称的映射关系，JSON 字符串格式，包含 `kpi`、`industry`、`organization`、`customer_group`、`bank`、`department` 等类别 |

`api_requests` 数组元素字段说明：

| 字段名         | 类型   | 说明                                                                 |
| -------------- | ------ | -------------------------------------------------------------------- |
| `function`     | string | 函数名称，如 `get_index_cwfxkq`                                        |
| `request_type` | string | 接口类型，`mdi` 或 `ggxx`                                             |
| `api_params`   | string | 具体接口请求参数的 JSON 字符串                                         |
| `scene`        | string | 该请求所属的场景标识，如 `cwfxkq`、`jg` 等                             |

输出参数示例：

```json
{
  "api_requests": [
    {
      "function": "get_index_cwfxkq",
      "request_type": "mdi",
      "api_params": "{\"mdiId\":\"COCAZ00010013BA1001M\",\"selectWD\":\"idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt\",\"selectDL\":\"000\",\"whereParam\":\"{\\\"idx_cd\\\":[\\\"gd3c1762d0\\\"],\\\"idx_dt\\\":[\\\"2023-12-31\\\"],\\\"idy_cd\\\":[\\\"HY001\\\"],\\\"cust_scale_name\\\":[\\\"中型\\\"]}\",\"orderBy\":\"\",\"limit\":\"\"}",
      "scene": "cwfxkq"
    }
  ],
  "entities_mapping": "{\"kpi\": {\"gd3c1762d0\": \"流动资产周转率客群均值\"}, \"industry\": {\"HY001\": \"通用设备制造业\"}, \"organization\": {}, \"customer_group\": {\"KQ001\": \"中型\"}, \"bank\": {}, \"department\": {}}"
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
        "function_params": [
            {
                "function": "get_index_cwfxkq",
                "arguments": "{\"kpi_name\": [\"流动资产周转率客群均值\"], \"hy_name\": [\"通用设备制造业\"], \"cust_scale_name\": [\"中型\", \"小型\"], \"statis_dt\": \"20231231\", \"index_value_n\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"无\"}",
                "scene": "cwfxkq_index"
            }
        ],
        "mapped_indices": [
            {
                "kpi_name": "流动资产周转率客群均值",
                "kpi_id": "gd3c1762d0",
                "scene": "cwfxkq_index",
                "scene_name": "行内客户标准值口径",
                "score": 0.98,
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
                    "knowledge_id": "gd3c1762d0",
                    "knowledge_content": "流动资产周转率客群均值",
                    "knowledge_sup": "流动资产周转率客群均值",
                    "search_method": "MDI",
                    "data_source": "财报分析",
                    "dep_name": "总行数管",
                    "backup_field1": "元",
                    "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围"
                }
            }
        ],
        "emp_id": "12056243",
        "vector_store": {
            "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
            "TRS_DATABASE_DB": "index_qa_db",
            "TRS_DATABASE_LICENSE": "xxxx"
        },
        "index_config": [
            {"index_name": "entity_mapping", "top_k": 5}
        ],
        "embedding_service": {
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "AIIfcCptyGtwStmSvc",
            "ApiName": "bge-m3-fengxian-new"
        }
    }

    out = znwd_operators.run("parameter_normalizer_1_0_0", demo_input)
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
├── normalizers.py
├── operator.yml
└── response.py
```

处理逻辑说明：

1. 参数校验：检查 `function_params`、`mapped_indices`、`emp_id`、`index_config` 是否均已提供且有效。
2. 构建指标映射字典：从 `mapped_indices` 中提取 `kpi_name` 与 `kpi_id`、`metadata` 的对应关系，供后续映射使用，避免重复检索。
3. 遍历函数参数：对 `function_params` 中的每个函数调用，根据其 `scene` 字段识别所属场景，并解析 `arguments` 中的各实体名称。
4. 实体标准化与 ID 映射：
   - 日期：调用 `normalize_date` 进行格式校验与修正，剔除非法日期。
   - 指标：从步骤2的映射字典中查找对应的 `kpi_id` 及单位，若未找到则生成 Mock ID。
   - 行业/机构/客群/银行：调用对应映射函数（Mock 实现生成固定前缀 ID），同时收集 ID 与名称的映射关系。
5. 构建 API 请求：根据场景选择接口类型（MDI 或安鲸），将标准化后的参数组装为下游接口所需的请求体，并以 JSON 字符串形式放入 `api_params` 字段。
6. 输出结果：返回 `api_requests` 列表和分类的实体映射关系 `entities_mapping`。
