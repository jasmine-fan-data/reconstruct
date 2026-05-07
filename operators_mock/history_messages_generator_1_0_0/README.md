## 1. 基本信息

算子名称：历史对话生成算子

算子编号：history_messages_generator

## 2. 功能概述

将平台原始会话记录转换为 OpenAI 标准 messages 格式，支持多种来源格式的识别与转换，并提供上下文窗口控制能力（轮次截断），为下游 LLM 调用算子提供标准化的多轮对话输入。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `raw_messages` | string | 是 | 无 | - | 原始历史对话记录的 JSON 字符串 |
| `source_format` | string | 是 | 无 | openai / platform / custom | 输入记录的格式类型 |
| `query` | string | 否 | `""` | - | 当前用户问题，追加到 messages 末尾 |
| `rewritten_query` | string | 否 | `""` | - | 改写后的用户问题，若提供则优先使用 |
| `system_prompt` | string | 否 | `""` | - | 系统提示词，插入到 messages 开头 |
| `max_turns` | integer | 否 | `10` | 1～100 | 最大保留的对话轮次数 |
| `field_mapping` | object | 否 | `{}` | - | 自定义格式的字段映射规则，仅 `source_format=custom` 时使用 |

`field_mapping` 结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `role_field` | string | 是 | 原始记录中表示角色的字段名 |
| `content_field` | string | 是 | 原始记录中表示消息内容的字段名 |
| `role_values` | array | 是 | 角色值映射列表，格式为 `[{before, after}]` |

输入参数示例：

```json
{
  "raw_messages": "[{\"query\": \"你好\", \"answer\": \"你好，有什么可以帮您？\"}, {\"query\": \"信用卡被冻结了\", \"answer\": \"信用卡被冻结通常是由于风险监控触发...\"}]",
  "source_format": "platform",
  "query": "那怎么解除冻结呢？",
  "rewritten_query": "信用卡被冻结后如何解除？",
  "system_prompt": "你是一个专业的银行客服助手，请用简洁专业的语言回答用户问题。",
  "max_turns": 5
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `messages` | array | 标准 OpenAI messages 格式的对话列表 |
| `total_turns` | integer | 输出中实际保留的对话轮次数（不含 system 和当前 query） |
| `original_turns` | integer | 输入记录中的原始轮次数（截断前） |

`messages` 中每项的结构如下：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `role` | string | 消息角色：`user` / `assistant` / `system` |
| `content` | string | 消息内容 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "messages": [
      {"role": "system", "content": "你是一个专业的银行客服助手，请用简洁专业的语言回答用户问题。"},
      {"role": "user", "content": "你好"},
      {"role": "assistant", "content": "你好，有什么可以帮您？"},
      {"role": "user", "content": "信用卡被冻结了"},
      {"role": "assistant", "content": "信用卡被冻结通常是由于风险监控触发..."},
      {"role": "user", "content": "信用卡被冻结后如何解除？"}
    ],
    "total_turns": 2,
    "original_turns": 2
  }
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import json
from history_messages_generator_1_0_0.main import run


if __name__ == "__main__":
    demo_input = {
        "raw_messages": "[{\"query\": \"你好\", \"answer\": \"你好，有什么可以帮您？\"}]",
        "source_format": "platform",
        "query": "我的信用卡被冻结了",
        "max_turns": 5
    }

    out = run(demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```
.
├── README.md
├── core.py
├── main.py
├── operator.yml
└── response.py
```
**公共服务说明**：

本算子不适用 `llm_service` 等公共服务字段。
本算子仅负责消息格式转换和上下文管理，不涉及大模型调用。

**异常处理说明**：

| 异常类型 | 状态码 | 说明 |
| --- | --- | --- |
| `ParamValidationError` | 400 | 参数校验失败，如 `inputs` 非对象、`max_turns` 非整数或超出范围 |
| `HistoryMessagesError` | 500 | 业务处理失败，消息格式转换异常 |
| 其他 `Exception` | 500 | 业务处理失败，记录异常堆栈 |

**状态码说明**：

| 状态码 | 说明 | 使用场景 |
| --- | --- | --- |
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 执行过程中发生异常或业务逻辑处理失败 |

**处理逻辑说明**：

1. **格式识别**：根据 `source_format` 判断输入格式，支持 `openai`、`platform`、`custom` 三种
2. **格式转换**：将各格式统一转换为 `[{ "role": "...", "content": "..." }]` 结构
3. **空值过滤**：移除 `content` 为空或 None 的消息。若过滤后为空列表，视为合法空输出
4. **轮次截断**：按 `max_turns` 从最近的对话向前保留历史对话。system 消息不参与轮次计算；当前问题在截断之后追加，不占用 `max_turns` 配额
5. **System Prompt 注入**：若 `system_prompt` 非空，在 messages 开头插入 `{"role": "system", "content": "..."}`
6. **当前问题追加**：若 `rewritten_query` 非空则追加；否则若 `query` 非空则追加

**使用场景**：

1. **知识问答多轮对话**：在 query_rewriter 之前，将平台历史记录转为标准 messages，传入重写算子做上下文感知的查询改写
2. **流程测试**：快速构造标准 messages 格式用于各算子的独立测试
3. **跨平台对接**：不同平台的会话格式统一转换后传入问答流程
