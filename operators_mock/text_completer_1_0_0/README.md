# text_completer — 内容补全算子

## 功能说明

根据对话上下文语境，对用户输入的简短、片段化或未说完的 Query 进行自动补全与扩写，将其转化为意图清晰、结构完整的句子，以便下游更好地理解和检索。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- |
| `messages` | array | 是 | 无 | 待补全的对话消息列表（支持多轮对话上下文） | 上游传入 |
| `input_text` | string | 是 | 无 | 待补全的文本 | 本轮配置/上游传入 |
| `llm_service` | json | 是 | 无 | 大模型配置信息 | 本轮配置 |
| `complete_prompt` | string | 否 | 预设补全提示词 | 提示词，有默认设置，用户可修改 | 本轮配置 |

## 输入示例

```json
{
  "messages": [
    { "role": "assistant", "content": "您好，这里是智能客服。请问有什么可以帮您？" },
    { "role": "user", "content": "我卡丢了，想补" }
  ],
  "input_text": "我卡丢了，想补",
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "complete_prompt": "你是一个用户意图理解与补全助手。请结合对话上下文，将用户最新输入的简短、口语化或未说完的句子，补全为一个逻辑连贯、意图清晰的完整问题或诉求，直接输出补全后的文本即可。"
}
```

## 输出格式

返回包含 `completed_text`（补全后的文本）字段的 JSON 结果：

```json
{
  "completed_text": "我的银行卡丢失了，想要申请补办一张新卡，请问需要如何操作？"
}
```