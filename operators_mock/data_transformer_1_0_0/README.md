## 1. 基本信息

算子名称：数据转换算子

算子编号：data_transformer

## 2. 功能概述

通用数据转换算子，支持格式转换、编码转换与 LLM 兜底转换。用于编排流程中对传入数据进行格式互转与编码转换；当 `transform_type` 为空或非法时自动走 LLM 兜底。输出始终为字符串，便于下游节点使用。

支持的转换类别与 `transform_type` 枚举：

| 类别 | transform_type | 说明 |
| --- | --- | --- |
| 格式互转 | `str_to_json` | 解析 JSON 字符串并重新序列化（校验与规范化） |
| 格式互转 | `json_to_str` | 将 JSON 字符串格式化为带缩进/排序的字符串 |
| 格式互转 | `json_to_xml` | JSON 转 XML 字符串 |
| 格式互转 | `xml_to_json` | XML 字符串转 JSON 字符串 |
| 格式互转 | `json_to_csv` | JSON 数组（元素为对象）转 CSV |
| 格式互转 | `csv_to_json` | CSV 转 JSON 数组 |
| 编码转换 | `base64_encode` | 字符串 Base64 编码 |
| 编码转换 | `base64_decode` | Base64 解码为字符串 |
| 编码转换 | `url_encode` | URL 编码 |
| 编码转换 | `url_decode` | URL 解码 |
| LLM 转换 | `llm_transform` | 显式调用 LLM 做自由格式转换；空或非法类型时兜底 |

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `input_data` | string | 是 | 无 | 待转换的输入字符串 |
| `transform_type` | string | 是 | 无 | 转换类型，见上方支持列表；为空或非法时走 LLM 兜底 |
| `transform_config` | string | 否 | `{}` | 转换配置项，JSON 字符串格式，见下方说明 |
| `custom_prompt` | string | 否 | 无 | 仅 LLM 路径使用，用户自定义转换提示词 |
| `llm_service` | object | 否 | 无 | LLM 路径必填，包含 `base_url`、`api_key`、`model_name` |

**`transform_config` 配置项说明（不传或传 `{}` 时使用默认值）：**

| 转换类型 | 配置项说明 | 示例 |
| --- | --- | --- |
| `str_to_json` | `indent` 输出缩进（`null` 紧凑）、`ensure_ascii` 是否转义非 ASCII、`sort_keys` 是否按 key 排序 | `{"indent": 2, "ensure_ascii": false, "sort_keys": true}` |
| `json_to_str` | `indent` 缩进空格数（默认 2）、`ensure_ascii`、`sort_keys` | `{"indent": 4, "ensure_ascii": false}` |
| `json_to_xml` | `root_element` 根节点标签（默认 `"root"`）、`item_element` 数组项标签（默认 `"item"`） | `{"root_element": "data", "item_element": "row"}` |
| `xml_to_json` | `indent` 输出缩进（默认 2）、`ensure_ascii` | `{"indent": 2, "ensure_ascii": false}` |
| `json_to_csv` | `delimiter` 列分隔符（默认 `","`）、`include_header` 是否输出表头（默认 true）、`fields` 指定列顺序 | `{"delimiter": "\t", "include_header": true, "fields": ["id", "name"]}` |
| `csv_to_json` | `delimiter` 列分隔符、`has_header` 首行是否为表头（默认 true）、`indent` 输出缩进（默认 2） | `{"delimiter": ",", "has_header": true, "indent": 2}` |
| `base64_encode`| `encoding` 原文编码（默认 `"utf-8"`） | `{"encoding": "utf-8"}` |
| `base64_decode`| `encoding` 解码后字符串编码（默认 `"utf-8"`） | `{"encoding": "utf-8"}` |
| `url_encode` | `encoding` 编码（默认 `"utf-8"`）、`safe` 不编码的字符集合（默认 `""`） | `{"encoding": "utf-8", "safe": "/:"}` |
| `url_decode` | `encoding` 解码后字符串编码（默认 `"utf-8"`） | `{"encoding": "utf-8"}` |
| `llm_transform`| `llm_timeout_seconds` 请求超时秒数（默认 30） | `{"llm_timeout_seconds": 60}` |

**输入示例（内置转换）：**

```json
{
  "input_data": "{\"name\":\"张三\",\"age\":20}",
  "transform_type": "json_to_str",
  "transform_config": "{\"indent\": 2, \"ensure_ascii\": false}"
}
```

**输入示例（非法类型触发 LLM 兜底）：**

```json
{
  "input_data": "用户反馈：页面偶现白屏，刷新后恢复",
  "transform_type": "unknown_xxx",
  "custom_prompt": "转成一段简洁的问题摘要。一次输出一段，不要加标题。",
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "Qwen/Qwen2.5-7B-Instruct"
  }
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `output_data` | string | 转换后的字符串结果 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "output_data": "{\n  \"name\": \"张三\",\n  \"age\": 20\n}"
  }
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。此处以显式调用 LLM 转换为例：

```python
# -*- coding: utf-8 -*-

import znwd_operators
import json

if __name__ == "__main__":
    demo_input = {
        "input_data": "今天开会讨论了三项行动：优化告警、补齐监控、压测回归",
        "transform_type": "llm_transform",
        "custom_prompt": "整理成编号列表，每条 15-25 字，语气正式。",
        "transform_config": "{\"llm_timeout_seconds\": 30}",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen2.5-7B-Instruct"
        }
    }

    out = znwd_operators.run("data_transformer", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```text
data_transformer
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

处理逻辑与异常说明：
1. **兜底路由机制**：当 `transform_type` 为空、或不在内置支持枚举列表内时，算子将自动将其路由至 `llm_transform` 逻辑进行兜底处理。此时必须保证传入了有效的 `llm_service`，否则将导致转换失败。
2. **统一异常捕获**：所有异常均在算子内部捕获，不向外抛出；如果数据解析失败（如格式不规范无法转 JSON）或外部 LLM 服务调用超时/报错，将统一返回 `code=500` 并在 `msg` 中抛出详细报错栈。
3. **参数强校验**：显式执行 `llm_transform` 或触发 LLM 兜底时，若缺少 `llm_service` 参数或其内部字段缺失，算子将返回 `code=400`（参数校验失败）。