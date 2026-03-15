# text_style_transfer_1_0_0 — 文本风格转换算子

## 功能说明

将上游模型生成的原始回答文本转换为指定的目标风格（如正式商务、休闲亲切、学术严谨、通俗易懂或自定义风格），以满足不同业务场景下对用户回复的语气和表达要求。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `messages` | array | 是 | 无 | - | 待补全的对话消息列表（支持多轮对话上下文） | 上游传入 |
| `input_text` | string | 是 | 无 | - | 待风格转换的文本（通常为上游模型生成的原始回答） | 上游传入 |
| `llm_service` | json | 是 | 无 | - | 大模型配置信息 | 本轮配置 |
| `style_config` | string | 是 | `formal` | `formal`, `casual`, `academic`, `simple`, `other` | 目标风格选项（正式、休闲、学术、通俗、其他，选一） | 本轮配置 |
| `extra_prompt` | string | 否 | 无 | - | 其他提示词（选填，但当 `style_config` 选为 `other` 时，则必需填该参数作为自定义提示词） | 本轮配置 |

## 输入示例

```json
{
  "messages":[
    {
      "role": "user",
      "content": "帮我把这段话转换成温柔、亲切的客服语气。"
    },
    {
      "role": "assistant",
      "content": "没问题，请发送您需要转换风格的文本。"
    },
    {
      "role": "user",
      "content": "您的信用卡已逾期90天，已被系统冻结。请立即结清欠款，否则将影响个人征信记录。"
    }
  ],
  "input_text": "您的信用卡已逾期90天，已被系统冻结。请立即结清欠款，否则将影响个人征信记录。",
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "style_config": "other",
  "extra_prompt": "温柔、亲切、带有安抚情绪的客服语气，多用敬语和语气词"
}
```
## 输出格式

返回包含 transfered_text（风格转换后的文本）字段的 JSON 结果：

```json
{
  "transfered_text": "实在抱歉给您带来困扰了，尊敬的客户。这边查看到您的信用卡目前逾期了90天，所以暂时被系统冻结了哦。为了避免对您宝贵的个人征信产生不良影响，建议您尽快结清一下欠款呢，非常感谢您的理解与配合~"
}
```
