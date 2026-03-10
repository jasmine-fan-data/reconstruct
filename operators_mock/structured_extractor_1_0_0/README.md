# structured_extractor_1_0_0

## 功能说明

使用 LLM 从非结构化文本中按自定义 schema 提取结构化字段。

- 支持 `strict` / `infer` 两种提取模式
- 输出 `extracted_fields` 和 `extracted_json`
- 可通过 `custom_prompt` 覆盖默认提示词

## 输入参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `content` | string | 是 | 待提取内容，最大 12000 字符 |
| `schema` | array | 是 | 字段定义列表 |
| `extraction_mode` | string | 否 | `strict` 或 `infer`，默认 `strict` |
| `custom_prompt` | string | 否 | 用户自定义提示词，传值后覆盖默认 prompt |
| `llm_service` | object | 是 | LLM 服务配置，包含 `base_url`、`api_key`、`model_name` |

`schema` 每项结构：

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `field_name` | string | 是 | 输出 JSON 的 key |
| `field_type` | string | 是 | `string` / `integer` / `float` / `boolean` / `array` |
| `field_desc` | string | 否 | 字段提取说明 |
| `required` | boolean | 否 | 是否必填 |

## 输入示例

```json
{
  "content": "合同编号：A-2026-001。甲方：上海某某公司；乙方：北京某某公司。签署日期：2026-03-01。金额：123456.78元。",
  "schema": [
    {"field_name": "contract_no", "field_type": "string", "field_desc": "合同编号", "required": true},
    {"field_name": "party_a", "field_type": "string", "field_desc": "甲方名称", "required": true},
    {"field_name": "party_b", "field_type": "string", "field_desc": "乙方名称", "required": true},
    {"field_name": "sign_date", "field_type": "string", "field_desc": "签署日期", "required": false},
    {"field_name": "amount", "field_type": "float", "field_desc": "合同金额", "required": false}
  ],
  "extraction_mode": "strict",
  "custom_prompt": "",
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-REPLACE_ME",
    "model_name": "Qwen/Qwen3-14B"
  }
}
```

## 输出示例

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "extracted_fields": [
      {"field_name": "contract_no", "value": "A-2026-001", "found": "true"},
      {"field_name": "party_a", "value": "上海某某公司", "found": "true"}
    ],
    "extracted_json": "{\"contract_no\":\"A-2026-001\",\"party_a\":\"上海某某公司\"}"
  }
}
```

## 本地运行

```bash
uv run python operators_mock/structured_extractor_1_0_0/main.py
```
