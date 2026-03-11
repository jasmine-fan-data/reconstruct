# text_corrector_1_0_0 — 文本纠错算子

## 功能说明

对用户输入的文本进行语法检查与纠正（包含错别字、标点符号、语句不通顺等问题），提高文本的准确性与可读性。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- |
| `messages` | array | 否 | 无 | 原始输入（支持多轮会话） | 上游传入 |
| `input_text` | string | 是 | 无 | 待纠错的文本 | 上游传入 |
| `llm_service` | json | 是 | 无 | 使用的大模型连接信息 | 本轮配置 |
| `correct_prompt` | string | 否 | 预设纠错提示词 | 提示词，有默认设置，用户可修改 | 本轮配置 |

## 输入示例

```json
{
  "messages": [
    { "role": "user", "content": "帮我修改一下这句话里面的错别字。" },
    { "role": "assistant", "content": "好的，请发送您需要纠错的文本。" },
    { "role": "user", "content": "今天的天气真的很不错，我们去打蓝球把。" }
  ],
  "input_text": "今天的天气真的很不错，我们去打蓝球把。",
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "correct_prompt": "你是一个专业的文本润色与纠错助手。请检查输入文本中的错别字、语法错误和标点问题，并直接输出纠错后的文本，不需要任何解释。"
}
```

## 输出格式

返回包含 `corrected_text`（纠错后的文本）字段的 JSON 结果：

```json
{
  "corrected_text": "今天的天气真的很不错，我们去打篮球吧。"
}
```