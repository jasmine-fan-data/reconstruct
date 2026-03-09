# structured_extractor_1_0_0 — 结构化数据提取算子

## 功能说明

使用 LLM 从非结构化内容中提取结构化信息。调用方通过 `schema` 自定义要提取的字段集合与类型，本算子按字段定义输出结构化结果。

- 支持输入：文本/文档内容（以文本形式传入）
- 支持模式：
  - `strict`：严格提取，未找到返回 `null`，不猜测
  - `infer`：允许合理推断，但仍需尽量依据内容证据
- 输出同时提供：
  - `extracted_fields`：面向展示的字段列表（含 found 标记）
  - `extracted_json`：面向下游算子的 JSON 字符串（key 为 `field_name`）

## 目录结构

```
structured_extractor_1_0_0/
├── main.py        # 算子入口，提供 run() 函数（参数校验 + 错误封装）
├── core.py        # Prompt 构建、LLM 调用、结果解析与类型转换
├── operator.yml   # 算子描述文件（输入输出参数定义）
├── response.py    # 响应结构与错误码定义
├── log.py         # 日志配置
└── README.md
```

## 快速开始

### 运行测试

```bash
uv run python operators_mock/structured_extractor_1_0_0/main.py
```

> 注意：`__main__` 中的 `api_key` 为占位符，需要替换为真实值。

## 算子输入输出

### 输入参数

```python
inputs = {
    "content": "合同编号：A-2026-001。甲方：上海某某公司；乙方：北京某某公司。签署日期：2026-03-01。金额：123456.78 元。",
    "schema": [
        {"field_name": "contract_no", "field_type": "string", "field_desc": "合同编号", "required": True},
        {"field_name": "party_a", "field_type": "string", "field_desc": "甲方名称", "required": True},
        {"field_name": "party_b", "field_type": "string", "field_desc": "乙方名称", "required": True},
        {"field_name": "sign_date", "field_type": "string", "field_desc": "签署日期（YYYY-MM-DD）", "required": False},
        {"field_name": "amount", "field_type": "float", "field_desc": "合同金额（数字）", "required": False},
        {"field_name": "tags", "field_type": "array", "field_desc": "合同相关标签列表", "required": False},
    ],
    "extraction_mode": "strict",  # strict / infer
    "system_prompt": "",          # 可选：覆盖默认 system prompt
    "llm_service": {
        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
        "api_key": "sk-REPLACE_ME",
        "model_name": "Qwen/Qwen3-14B",
    },
}
```

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `content` | string | 是 | 待提取内容（最大 12000 字符，超限返回参数错误） |
| `schema` | array | 是 | 字段定义列表（见下方说明） |
| `extraction_mode` | string | 否 | `strict` 或 `infer`，默认 `strict` |
| `system_prompt` | string | 否 | 默认 `""`（使用自动生成的 system prompt）；传值后覆盖自动生成 prompt |
| `llm_service` | object | 是 | LLM 服务配置（base_url/api_key/model_name） |

`schema` 字段说明：

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `field_name` | string | 是 | 返回 JSON 的 key（必须唯一） |
| `field_type` | string | 是 | `string` / `integer` / `float` / `boolean` / `array` |
| `field_desc` | string | 否 | 提取说明（可写格式要求与示例） |
| `required` | boolean/string | 否 | 是否必填（true/false） |

### 输出结果

```python
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "extracted_fields": [
      {"field_name": "contract_no", "value": "A-2026-001", "found": "true"},
      {"field_name": "party_a", "value": "上海某某公司", "found": "true"},
      {"field_name": "party_b", "value": "北京某某公司", "found": "true"},
      {"field_name": "sign_date", "value": "2026-03-01", "found": "true"},
      {"field_name": "amount", "value": "123456.78", "found": "true"},
      {"field_name": "tags", "value": "[]", "found": "false"}
    ],
    "extracted_json": "{\"contract_no\":\"A-2026-001\",\"party_a\":\"上海某某公司\",\"party_b\":\"北京某某公司\",\"sign_date\":\"2026-03-01\",\"amount\":123456.78,\"tags\":[]}"
  }
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `code` | int | 状态码（200 成功，400 参数错误，500/501/502 业务失败） |
| `msg` | string | 响应消息 |
| `data.extracted_fields` | array | 字段结果列表（value 为字符串化展示值，found 为 true/false） |
| `data.extracted_json` | string | JSON 字符串（key 为 field_name，value 为类型化后的值） |

## 注意事项

- 本算子要求模型输出 **仅 JSON 对象**；若模型输出夹杂文本，会尝试从 ```json 代码块``` 或首尾花括号中提取，但仍可能失败并返回 502。
- `schema` 在业务语义上没有可执行默认值：未传或传空数组都会校验失败。
