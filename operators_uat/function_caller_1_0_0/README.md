## 1. 基本信息

算子名称：函数调用算子

算子编号：function_caller

## 2. 功能概述

基于上游传入的指标映射结果，按场景自动分组，并结合各场景预定义的函数列表、Few-shot 示例与提示词模板，调用大语言模型的 Function Call 能力，为每个场景提取最合适的函数名称及参数，供下游 API 调用执行。算子支持五个内置业务场景（财务分析、财务客群、同业、管会、监管）以及自定义场景扩展，例如：

- 输入：`2023年零售业的营业利润和营业收入怎么样？`（映射得到 cwfx 场景指标）
- 输出：`{"function_params": [{"function": "get_index_cwfx", "arguments": "{\"kpi_name\": [\"营业利润行业均值\"], \"hy_name\": [\"零售业\"], \"statis_dt\": \"20231231\", ...}", "scene": "cwfx_index"}]}`

- 输入：`2024年8月，北京分行的单位存款是多少？`（映射得到 jg 场景指标）
- 输出：`{"function_params": [{"function": "get_index_jg", "arguments": "{\"kpi_name\": [\"单位存款\"], \"branch_name\": [\"北京分行\"], \"statis_dt\": \"20240831\"}", "scene": "jg_index"}]}`

## 3. 参数说明

### 3.1 输入参数

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                                                              |
| ------------------- | ------ | -------- | ------ | -------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `messages`          | array  | 是       | `[]`   | -        | 用户消息历史，包含多轮对话上下文，每项含 `role` 和 `content` 字段。当 `rewritten_query` 为空时，从中提取最后一条用户消息作为查询文本                                                                                    |
| `rewritten_query`   | string | 否       | `""`   | -        | 经上游算子重写后的用户问题，优先级最高                                             |
| `expanded_queries`  | array  | 否       | `[]`   | -        | 扩展问题列表，结构为 `[{"query": "..."}]` 或 `["..."]`，当前版本未直接使用         |
| `mapped_indices`    | array  | 是       | `[]`   | -        | 上游指标映射算子输出的指标列表，每项含 `kpi_name`、`kpi_id`、`scene`、`metadata` 等字段，用于按场景分组并作为参考指标输入                                                                                                  |
| `emp_id`            | string | 是       | `""`   | -        | 员工ID，用于权限控制与日志追                                                      |
| `sense_list`        | array  | 否       | `[]`   | -        | 允许查询的口径列表，每项为 `{"sense": "场景标识"}`。为空时表示允许所有口径。支持前缀匹配（如 `cwfx` 可匹配 `cwfx_index`）。可选值：`cwfx_index`（上市公司标准值）、`cwfxkq_index`（行内客户标准值）、`tj_ty_index`（同业指标）、`ncma_index`（内部经营指标）、`jg_index`（监管指标） |
| `custom_scenes`     | array  | 否       | `[]`   | -        | 自定义场景配置列表，每项含 `scene_id`、`scene_name`、`functions`（JSON字符串）、`few_shots`（JSON字符串）、`system_prompt`、`user_prompt` 字段，用于扩展新业务场景                                                          |
| `llm_service`       | object | 是       | `{}`   | -        | LLM 服务配置，含 `base_url`、`api_key`、`model_name`                               |

输入参数示例：

```json
{
  "messages": [
    { "role": "user", "content": "2023年零售业的营业利润和营业收入怎么样？" }
  ],
  "rewritten_query": "2023年零售业的营业利润和营业收入怎么样？",
  "expanded_queries": [],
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
  "sense_list": [{"sense": "cwfx_index"}, {"sense": "ncma_index"}],
  "custom_scenes": [],
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-xxx",
    "model_name": "Qwen/Qwen2.5-7B-Instruct"
  }
}
```

### 3.2 输出参数

| 参数名           | 类型  | 说明                                                                                     |
| ---------------- | ----- | ---------------------------------------------------------------------------------------- |
| `function_params`| array | 提取的函数调用参数列表，每项含 `function`、`arguments`、`scene` 字段，供下游 API 调用执行 |

`function_params` 数组元素字段说明：

| 字段名      | 类型   | 说明                                                                 |
| ----------- | ------ | -------------------------------------------------------------------- |
| `function`  | string | 函数名称，如 `get_index_cwfx`、`get_index_jg` 等                       |
| `arguments` | string | 函数参数的 JSON 字符串，结构根据各场景函数定义动态变化                  |
| `scene`     | string | 该函数调用所属的场景标识，如 `cwfx_index`、`cwfxkq_index`、`jg_index` 等 |

输出参数示例：

```json
{
  "function_params": [
    {
      "function": "get_index_cwfx",
      "arguments": "{\"kpi_name\": [\"营业利润行业均值\"], \"hy_name\": [\"零售业\"], \"statis_dt\": \"20231231\", \"idx_val\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"万元\"}",
      "scene": "cwfx_index"
    },
    {
      "function": "get_index_jg",
      "arguments": "{\"kpi_name\": [\"单位存款\"], \"branch_name\": [\"北京分行\"], \"statis_dt\": \"20240831\", \"orderBy\": \"\", \"limit\": \"\"}",
      "scene": "jg_index"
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
        "messages": [
            {"role": "user", "content": "2023年零售业的营业利润和营业收入怎么样？"}
        ],
        "rewritten_query": "2023年零售业的营业利润和营业收入怎么样？",
        "expanded_queries": [],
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
        "sense_list": [{"sense": "cwfx_index"}],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen2.5-7B-Instruct"
        }
    }

    out = znwd_operators.run("function_caller_1_0_0", demo_input)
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
├── response.py
├── time_utils.py
├── few_shots
│ ├── __init__.py
│ ├── cwfx_func_shots.py
│ ├── cwfxkq_func_shots.py
│ ├── jg_func_shots.py
│ ├── ncma_func_shots.py
│ └── tj_ty_func_shots.py
└── prompts
│ ├── __init__.py
│ ├── cwfx_prompt.py
│ ├── cwfxkq_prompt.py
│ ├── jg_prompt.py
│ ├── ncma_prompt.py
│ └── tj_ty_prompt.py
```

处理逻辑说明：

1. 查询文本提取：优先使用 `rewritten_query`，若为空则从 `messages` 中提取最后一条用户消息。
2. 时间上下文计算：调用 `time_utils.calculate_time_context` 获取当天、昨天、上月末、上季末、去年末等相对日期，供提示词模板使用。
3. 场景注册与分组：若有 `custom_scenes`，先注册自定义场景；然后根据 `mapped_indices` 中的 `scene` 字段将指标按场景分组，并通过 `sense_list` 过滤不允许的口径。
4. 场景函数调用提取：遍历每个场景，加载对应的函数列表、Few-shot 示例和提示词，构造 LLM 请求并调用 Function Call 接口，解析返回的工具调用，为每个场景提取一个最合适的函数名及参数。
5. 结果汇总输出：将所有场景的函数调用结果合并为 `function_params` 列表，每项包含 `function`、`arguments`、`scene` 字段，返回给下游算子。