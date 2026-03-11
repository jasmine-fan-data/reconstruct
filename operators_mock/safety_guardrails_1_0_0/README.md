# safety_guardrails_1_0_0 — 安全护栏算子

## 功能说明

对输入或输出的文本进行全面的安全校验，包括隐私信息脱敏、敏感词检验与过滤，确保业务数据合规及系统交互的安全可控。

## 输入参数

| 参数名                   | 类型   | 是否必填 | 默认值 | 说明                                             | 来源     |
|-------------------------| ------ | -------- | ------ | ------------------------------------------------ | -------- |
| `input_text`            | string | 是       | 无     | 需要进行安全校验、敏感词检测或过滤的目标文本集合 | 上游传入 |
| `llm_service`           | json   | 是       | 无     | 大模型配置信息（用于复杂语义的安全判定）         | 本轮配置 |
| `safety_config`         | array  | 是       | `[]`   | 启用的安全校验规则（支持多选：`private_info`（隐私信息）、`sensitive_words`（敏感词）） | 本轮配置 |
| `sensitive_word_list`   | string | 否       | 无     | 用户自定义的敏感词拦截列表，以逗号分隔           | 本轮配置 |

## 输入示例

```json
{
  "input_text":"李雷的身份证号是110105199001011234，请帮我查一下他的档案。",
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "safety_config": [
    {"safetyconfig":"private_info"},
    {"safetyconfig":"sensitive_words"}
  ],
  "sensitive_word_list":"包赚,违规操作,内幕交易"
}
```
## 输出格式

返回包含 unsafe_text（不安全文本列表）和 safe_text（安全文本列表）字段的 JSON 结果：

```json
{
    "unsafe_text": [
      {
        "text": "李雷的身份证号是110105199001011234，请帮我查一下他的档案。",
        "reason": "触发隐私信息（private_info）规则：包含身份证号码"
      }
    ],
    "safe_text": null
}
```
or
```json
{
    "unsafe_text": null,
    "safe_text": "机器学习是一种人工智能的分支，通过算法从数据中学习规律，并利用这些规律对新数据进行预测或决策。"
}
```