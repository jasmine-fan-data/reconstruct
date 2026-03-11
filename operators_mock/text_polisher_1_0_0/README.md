# text_polisher_1_0_0 — 文本润色算子

## 功能说明

对输入的文本进行润色加工，提升语言表达的流畅度、专业性或将其转换为特定的文风格式，改善文本的整体可读性和表达效果。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- |
| `messages` | array | 否 | 无 | 原始输入（支持多轮会话） | 上游传入 |
| `input_text` | string | 是 | 无 | 待润色的文本 | 上游传入 |
| `llm_service` | json | 是 | 无 | 使用的大模型连接信息 | 本轮配置 |
| `polish_prompt` | string | 否 | 预设润色提示词 | 提示词，有默认设置，用户可修改 | 本轮配置 |

## 输入示例

```json
{
  "messages": [
    { "role": "user", "content": "帮我把这段工作反馈写得更正式、商务一点。" },
    { "role": "assistant", "content": "没问题，请发送您需要润色的文本内容。" },
    { "role": "user", "content": "这个方案还行，就是有些细节没讲清楚，还需要再改改。" }
  ],
  "input_text": "这个方案还行，就是有些细节没讲清楚，还需要再改改。",
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "polish_prompt": "你是一个专业的文本润色助手。请将输入的文本润色得更加正式、商务，适合用于公司内部的工作汇报，不改变原意直接输出结果。"
}
```

## 输出格式

返回包含 `polished_text`（润色后的文本）字段的 JSON 结果：

```json
{
  "polished_text": "该方案总体具备可行性，但部分细节仍有待进一步明确与完善。"
}
```