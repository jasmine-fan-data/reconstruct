## 1. 基本信息

算子名称：查询调用算子

算子编号：index_query_caller

## 2. 功能概述

接收上游构建的 API 请求参数列表，通过 MDI 或安鲸（GGXX）接口查询指标数据。算子支持日期降级重试机制（查询无数据时自动回退年份重试），并对返回结果进行指标反查、字段映射和标准化处理，最终输出按场景分组的查询结果，例如：

- 输入：`api_requests` 包含财务分析场景的 MDI 请求参数
- 输出：`{"query_result": [{"request_type": "mdi", "scene": "cwfx", "data": "[{\"kpi_name\":\"流动资产周转率客群均值\",\"kpi_value\":\"2.35%\",\"industry_name\":\"通用设备制造业\",\"statis_dt\":\"2024-12-31\"}]"}]}`

- 输入：`api_requests` 包含管会场景的安鲸请求参数
- 输出：`{"query_result": [{"request_type": "ggxx", "scene": "ncma", "data": "[{\"kpi_name\":\"某管会指标\",\"kpi_value\":\"12500000\",\"org_name\":\"深圳分行\",\"statis_dt\":\"2023-12-31\"}]"}]}`

## 3. 参数说明

### 3.1 输入参数

| 参数名             | 类型    | 是否必填 | 默认值              | 取值范围 | 说明                                                                               |
| ------------------ | ------- | -------- | ------------------- | -------- | ------------------------------------------------------------------------------- |
| `api_requests`     | array   | 是       | `[]`                | -        | 上游参数标准化算子传入的 API 请求参数列表，每项含 `function`、`request_type`、`api_params`、`scene` 字段。`api_params` 为 JSON 字符串 |
| `entities_mapping` | string  | 否       | `""`                | -        | 实体参数字典的 JSON 字符串，包含指标 ID 到名称的映射关系，用于结果反查与名称标准化     |
| `emp_id`           | string  | 是       | `""`                | -        | 员工ID，用于权限控制与日志追踪                                                     |
| `mdi_service`      | object  | 是       | `{}`                | -        | MDI 接口的 ESF 服务配置，含 `api_url`、`source_sys_id`、`consumer_id`、`rule_name`、`token`                         |
| `ggxx_service`     | object  | 是       | `{}`                | -        | 安鲸接口的 ESF 服务配置，含 `api_url`、`source_sys_id`、`consumer_id`、`rule_name`、`token`                         |
| `call_esf_url`     | string  | 是       | `""`                | -        | ESF 边车服务地址，用于统一接口调用                                                 |
| `max_retry`        | int     | 否       | `3`                 | `1～5`   | 最大重试次数，用于日期降级查询时控制回退年份的步数                                   |
| `enable_fallback`  | boolean | 否       | `true`              | -        | 是否启用降级策略，若查询无数据则自动将日期回退一年重试，最多重试 `max_retry` 次        |

输入参数示例：

```json
{
  "api_requests": [
    {
      "function": "get_index_cwfxkq",
      "request_type": "mdi",
      "api_params": "{\"mdiId\": \"COCAZ00010013BA1001M\", \"selectWD\": \"idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt\", \"selectDL\": \"000\", \"whereParam\": {\"idx_cd\":[\"COCAZ00010013BA1001M_001\"],\"idy_cd\":[\"HY001\"],\"cust_scale_name\":[\"小型\"],\"idx_dt\":[\"2023-12-31\"]}, \"orderBy\": \"\", \"limit\": \"\"}",
      "scene": "cwfx_index"
    }
  ],
  "entities_mapping": "{\"kpi\": {\"COCAZ00010013BA1001M_001\": \"流动资产周转率客群均值\"}}",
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

### 3.2 输出参数

| 参数名         | 类型  | 说明                                                                                     |
| -------------- | ----- | ---------------------------------------------------------------------------------------- |
| `query_result` | array | 按场景分组的查询结果列表，每项含 `request_type`、`scene`、`data` 字段。`data` 为 JSON 字符串，包含标准化后的数据 |

`query_result` 数组元素字段说明：

| 字段名         | 类型   | 说明                                                                 |
| -------------- | ------ | -------------------------------------------------------------------- |
| `request_type` | string | 接口类型，`mdi` 或 `ggxx`                                             |
| `scene`        | string | 场景标识，如 `cwfx`、`cwfxkq`、`tj_ty`、`ncma`、`jg`                   |
| `data`         | string | 标准化后的数据列表的 JSON 字符串，字段名已映射为中文（如 `指标名`、`指标值`、`行业`、`统计日期`等） |

输出参数示例：

```json
{
  "query_result": [
    {
      "request_type": "mdi",
      "scene": "cwfx",
      "data": "[{\"kpi_name\":\"流动资产周转率客群均值\",\"kpi_value\":\"2.35%\",\"industry_name\":\"通用设备制造业\",\"statis_dt\":\"2024-12-31\"},{\"kpi_name\":\"流动资产周转率客群均值\",\"kpi_value\":\"2.78%\",\"industry_name\":\"通用设备制造业\",\"statis_dt\":\"2023-12-31\"}]"
    },
    {
      "request_type": "ggxx",
      "scene": "ncma",
      "data": "[{\"kpi_name\":\"某管会指标\",\"kpi_value\":\"12500000\",\"org_name\":\"深圳分行\",\"statis_dt\":\"2023-12-31\"}]"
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
        "api_requests": [
            {
                "function": "get_index_cwfxkq",
                "request_type": "mdi",
                "api_params": "{\"mdiId\": \"COCAZ00010013BA1001M\", \"selectWD\": \"idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt\", \"selectDL\": \"000\", \"whereParam\": {\"idx_cd\":[\"COCAZ00010013BA1001M_001\"],\"idy_cd\":[\"HY001\"],\"cust_scale_name\":[\"小型\"],\"idx_dt\":[\"2023-12-31\"]}, \"orderBy\": \"\", \"limit\": \"\"}",
                "scene": "cwfx_index"
            }
        ],
        "entities_mapping": "{\"kpi\": {\"COCAZ00010013BA1001M_001\": \"流动资产周转率客群均值\"}}",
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
        "enable_fallback": True
    }

    out = znwd_operators.run("index_query_caller_1_0_0", demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```
.
├── README.md
├── core.py
├── esf_client.py
├── log.py
├── main.py
├── mock_data.py
├── operator.yml
├── param_template.py
├── response.py
└── scene_processor.py
```

处理逻辑说明：

1. 参数解析与校验：检查 `api_requests`、`emp_id`、服务配置及 ESF 地址是否齐全，解析 `entities_mapping` 为实体映射字典。
2. 初始化 ESF 客户端：根据 `call_esf_url` 创建 ESF 客户端，用于后续 MDI 或安鲸接口调用。
3. 遍历 API 请求：对 `api_requests` 中的每个请求，识别其 `request_type`（MDI 或 GGXX）和 `scene`。
4. 接口调用与降级重试：
   - MDI 接口：提取 `whereParam` 中的日期，若查询无数据且启用降级，则按年份回退日期重试，最多 `max_retry` 次。
   - 安鲸接口：根据 `function` 名称选择对应的 `token` 和 `rule_name` 进行调用（当前无降级）。
5. 结果标准化处理：调用 `scene_processor` 模块，根据场景类型对返回数据进行指标反查（ID 转名称）、字段映射（如 `idx_name` → `kpi_name`）和无效值过滤。
6. 分组输出：将处理后的数据按场景分组，序列化为 JSON 字符串，返回 `query_result` 列表。