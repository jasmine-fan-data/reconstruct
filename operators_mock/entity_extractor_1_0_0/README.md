## 1. 基本信息

算子名称：实体抽取算子

算子编号：entity_extractor

## 2. 功能概述

从用户问题中提取指标名称、时间、机构、行业、客群等实体信息，支持多轮对话的指代消解。算子内部自动计算时间上下文（今天、昨天、上月末、上季末、去年末等相对日期），并输出结构化的实体列表供下游数据查询使用，例如：

- 输入：`2023年通用设备制造业小型企业在长三角地区的流动资产周转率客群均值怎么样？单位为万元`
- 输出：`{"kpi_name": [{"item": "流动资产周转率客群均值"}], "statis_dt": [{"item": "20231231"}], "hy_name": [{"item": "通用设备制造业"}], "cust_scale_name": [{"item": "小型"}], "org_name": [], "meter": [{"item": "万元"}], "province_name": [], "area_name": [{"item": "长三角地区"}], "branch_name": []}`

- 输入：`去年浦发银行个人金融资产规模（AUM）是多少？`
- 输出：`{"kpi_name": [{"item": "个人金融资产规模"}, {"item": "AUM"}], "statis_dt": [{"item": "20251231"}], "hy_name": [], "cust_scale_name": [], "org_name": [{"item": "浦发银行"}], "meter": [{"item": "元"}], "province_name": [], "area_name": [], "branch_name": []}`

## 3. 参数说明

### 3.1 输入参数

| 参数名            | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                                         |
| ----------------- | ------ | -------- | ------ | -------- | ------------------------------------------------------------ |
| `messages`        | array  | 是       | `[]`   | -        | 用户消息历史，包含多轮对话上下文，每项含 `role` 和 `content` 字段 |
| `rewritten_query` | string | 否       | `""`   | -        | 经上游算子重写后的用户问题，优先级最高                       |
| `expanded_queries`| array  | 否       | `[]`   | -        | 扩展问题列表，结构为 `[{"query": "..."}]` 或 `["..."]`，当无 `rewritten_query` 时取第一项作为输入 |
| `llm_service`     | object | 是       | `{}`   | -        | LLM 服务配置，含 `base_url`、`api_key`、`model_name`         |

输入参数示例：

```json
{
  "messages": [
    { "role": "user", "content": "2023年通用设备制造业小型企业在长三角地区的流动资产周转率客群均值怎么样？单位为万元" }
  ],
  "rewritten_query": "2023年通用设备制造业小型企业在长三角地区的流动资产周转率客群均值怎么样？单位为万元",
  "expanded_queries": [],
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-xxx",
    "model_name": "Qwen/Qwen3-14B"
  }
}
```

### 3.2 输出参数

| 参数名            | 类型  | 说明                                                                                     |
| ----------------- | ----- | ---------------------------------------------------------------------------------------- |
| `kpi_name`        | array | 指标名称列表，每项为 `{"item": "指标名"}`，如 `{"item": "流动资产周转率客群均值"}`         |
| `statis_dt`       | array | 统计日期列表，每项为 `{"item": "yyyyMMdd"}` 格式的日期字符串                               |
| `hy_name`         | array | 行业名称列表，每项为 `{"item": "行业名"}`，如 `{"item": "通用设备制造业"}`                 |
| `cust_scale_name` | array | 客群规模名称列表，每项为 `{"item": "规模"}`，可选值：小型、中型、大型，无则为空            |
| `org_name`        | array | 机构名称列表，每项为 `{"item": "机构名"}`，如 `{"item": "浦发银行"}`，无则为空             |
| `meter`           | array | 单位列表，每项为 `{"item": "单位"}`，默认 `{"item": "元"}`                                 |
| `province_name`   | array | 省份或直辖市名称列表，每项为 `{"item": "省份名"}`，如 `{"item": "上海市"}`，无则为空       |
| `area_name`       | array | 区域名称列表，每项为 `{"item": "区域名"}`，可选区域：长三角地区、东北地区、环渤海地区、西部地区、中部地区、珠三角及海西地区、非沪长三角地区 |
| `branch_name`     | array | 分行名称列表，每项为 `{"item": "分行名"}`，如 `{"item": "苏州分行"}`，无则为空             |

输出参数示例：

```json
{
  "kpi_name": [{"item": "流动资产周转率客群均值"}],
  "statis_dt": [{"item": "20231231"}],
  "hy_name": [{"item": "通用设备制造业"}],
  "cust_scale_name": [{"item": "小型"}, {"item": "中型"}],
  "org_name": [],
  "meter": [{"item": "万元"}],
  "province_name": [],
  "area_name": [{"item": "长三角地区"}],
  "branch_name": []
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
        "messages": [
            {"role": "user", "content": "2023年通用设备制造业小型企业在长三角地区的流动资产周转率客群均值怎么样？单位为万元"}
        ],
        "rewritten_query": "2023年通用设备制造业小型企业在长三角地区的流动资产周转率客群均值怎么样？单位为万元",
        "expanded_queries": [],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen3-14B"
        }
    }

    out = znwd_operators.run("entity_extractor_1_0_0", demo_input)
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

1. 构造有效查询：优先使用 `rewritten_query`，其次为 `expanded_queries` 第一项，最后从 `messages` 中提取最后一条用户消息。
2. 计算时间上下文：根据当前日期自动生成今天、昨天、上月末、上季末、去年末等相对日期，用于解析用户问题中的时间表述。
3. 构建实体抽取提示词：结合时间上下文与历史对话，生成包含实体类型说明、提取规则、Few-shot 示例的系统提示词。
4. 调用大模型抽取：将用户问题发送给 `llm_service` 指定的模型，获取 JSON 格式的实体抽取结果。
5. 解析与校验：解析模型返回的 JSON，确保包含所有必需字段（`kpi_name`、`statis_dt`、`hy_name`、`cust_scale_name`、`org_name`、`meter`、`province_name`、`area_name`、`branch_name`），缺失字段按规则补全默认值。
