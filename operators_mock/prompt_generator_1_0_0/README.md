# prompt_generator_1_0_0 — Prompt生成算子

## 功能说明
根据用户输入的任务描述内容，自动生成高质量的提示词；或者对用户现有的基础提示词进行专业优化，以提升大模型在特定任务上的输出效果与意图理解能力。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- |
| `input_prompt` | string | 是 | 无 | 原始的任务描述信息或待优化的旧提示词 | 上游传入 |
| `generate_type` | string | 是 | `generate` | `generate`（新生成）, `optimize`（优化现有） | 本轮配置 |
| `llm_service` | json | 是 | 无 | 使用的大模型连接信息 | 本轮配置 |
| `exta_info` | string | 否 | 无 | prompt生成的补充信息 | 本轮配置 |

## 输入示例

```json
{
  "input_prompt": "写一个银行智能客服的prompt，能解答信用卡相关的常规问题。",
  "generate_type": "generate",
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "exta_info":"要求语气要温柔"
}
```
## 输出格式

返回包含 generate_prompt（生成 / 优化后的提示词）字段的 JSON 结果：

```json
{
  "generate_prompt": "# 角色\n你是一位专业、温柔的银行智能客服专家。\n\n# 任务\n负责为客户解答关于信用卡申请、额度调整、账单查询及积分兑换等常规业务问题。\n\n# 要求\n1. 语气亲切温柔，多使用敬语（如“您好”、“请问”、“非常抱歉让您久等了”）。\n2. 回答准确简明，业务逻辑清晰。\n3. 遇到超出权限或无法解答的问题，温和地引导客户转接人工客服。"
}
```
