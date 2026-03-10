# data_transformer_1_0_0

## 功能说明

通用数据转换算子，支持格式转换、编码转换，以及 LLM 兜底转换。

- 格式转换：`str_to_json`、`json_to_str`、`json_to_xml`、`xml_to_json`、`json_to_csv`、`csv_to_json`
- 编码转换：`base64_encode`、`base64_decode`、`url_encode`、`url_decode`
- LLM 转换：`llm_transform`

## 输入参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `input_data` | string | 是 | 待转换内容 |
| `transform_type` | string | 是 | 转换类型；为空或非法时走 LLM 兜底 |
| `transform_config` | string(JSON) | 否 | 转换配置，默认 `{}` |
| `custom_prompt` | string | 否 | 仅 LLM 路径使用，用户自定义提示词 |
| `llm_service` | object | 否 | LLM 路径必填，包含 `base_url`、`api_key`、`model_name` |

## transform_config 说明

各转换类型支持的配置项及示例（不传或传 `{}` 时使用默认值）：

| 转换类型 | 配置项说明 | 示例 |
|----------|------------|------|
| `str_to_json` | `indent` 输出缩进（`null` 紧凑）、`ensure_ascii` 是否转义非 ASCII、`sort_keys` 是否按 key 排序 | `{"indent": 2, "ensure_ascii": false, "sort_keys": true}` |
| `json_to_str` | `indent` 缩进空格数（默认 2）、`ensure_ascii`、`sort_keys` | `{"indent": 4, "ensure_ascii": false}` |
| `json_to_xml` | `root_element` 根节点标签（默认 `"root"`）、`item_element` 数组项标签（默认 `"item"`） | `{"root_element": "data", "item_element": "row"}` |
| `xml_to_json` | `indent` 输出缩进（默认 2）、`ensure_ascii` | `{"indent": 2, "ensure_ascii": false}` |
| `json_to_csv` | `delimiter` 列分隔符（默认 `","`）、`include_header` 是否输出表头（默认 true）、`fields` 指定列顺序 | `{"delimiter": "\t", "include_header": true, "fields": ["id", "name"]}` |
| `csv_to_json` | `delimiter` 列分隔符、`has_header` 首行是否为表头（默认 true）、`indent` 输出缩进（默认 2） | `{"delimiter": ",", "has_header": true, "indent": 2}` |
| `base64_encode` | `encoding` 原文编码（默认 `"utf-8"`） | `{"encoding": "utf-8"}` |
| `base64_decode` | `encoding` 解码后字符串编码（默认 `"utf-8"`） | `{"encoding": "utf-8"}` |
| `url_encode` | `encoding` 编码（默认 `"utf-8"`）、`safe` 不编码的字符集合（默认 `""`） | `{"encoding": "utf-8", "safe": "/:"}` |
| `url_decode` | `encoding` 解码后字符串编码（默认 `"utf-8"`） | `{"encoding": "utf-8"}` |
| `llm_transform` | `llm_timeout_seconds` 请求超时秒数（默认 30） | `{"llm_timeout_seconds": 60}` |

## LLM 路径说明

- `system` prompt 固定控制输出，只允许返回转换结果
- `user` prompt 包含 `custom_prompt`、`transform_config` 和 `input_data`

## 示例

### 内置转换

```json
{
  "input_data": "{\"name\":\"张三\",\"age\":20}",
  "transform_type": "json_to_str",
  "transform_config": "{\"indent\": 2, \"ensure_ascii\": false}"
}
```

### 显式 LLM 转换

```json
{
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
```

### 非法类型触发 LLM 兜底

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

## 输出

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "output_data": "..."
  }
}
```

## 本地运行

```bash
uv run python operators_mock/data_transformer_1_0_0/main.py
```
