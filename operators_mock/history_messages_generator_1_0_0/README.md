# history_messages_generator_1_0_0 -- 历史对话生成算子

## 功能说明

将平台原始会话记录转换为 OpenAI 标准 messages 格式，支持多种来源格式的自动识别与转换，并提供上下文窗口控制能力（轮次截断、token 估算截断），为下游 LLM 调用算子提供标准化的多轮对话输入。

**核心能力：**

1. **格式转换**：将创设平台格式、自定义格式的历史对话记录转换为 OpenAI messages 格式 `[{"role": "user/assistant/system", "content": "..."}]`
2. **轮次控制**：支持按最大轮次数截取最近的对话记录，避免过长的历史传入 LLM
3. **System Prompt 注入**：支持在 messages 开头插入 system 消息，便于统一控制 LLM 行为
4. **当前问题追加**：支持将当前用户问题（原始或改写后）追加到 messages 末尾，形成完整的请求上下文
5. **空值安全**：对空消息、空内容自动过滤，保证输出格式合法

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `history_records` | array | 是 | 无 | - | 平台原始历史会话记录列表 | 上游传入 |
| `source_format` | string | 否 | `auto` | `auto` / `openai` / `platform` / `custom` | 输入记录的格式类型，`auto` 时自动识别 | 本轮配置 |
| `current_query` | string | 否 | 无 | - | 当前用户问题，追加到 messages 末尾作为最新一轮 user 消息 | 上游传入 |
| `rewritten_query` | string | 否 | 无 | - | 改写后的用户问题，若提供则优先使用此字段代替 `current_query` | 上游传入 |
| `system_prompt` | string | 否 | 无 | - | 系统提示词，插入到 messages 开头作为 system 消息 | 本轮配置 |
| `max_turns` | integer | 否 | 10 | 1-100 | 最大保留的对话轮次数（一轮 = 一组 user+assistant），从最近的对话向前截取 | 本轮配置 |
| `max_tokens` | integer | 否 | 0 | >=0 | 历史消息的最大 token 估算上限，0 表示不限制。超出时从最早的轮次开始丢弃 | 本轮配置 |
| `field_mapping` | object | 否 | 无 | - | 自定义格式的字段映射规则，仅 `source_format=custom` 时使用 | 本轮配置 |

### 子参数说明

#### `history_records` 支持的格式

**格式 1：OpenAI 标准格式（`source_format=openai`）**

已经是标准 messages 格式，直接透传并应用轮次/token 截断。

```json
[
  {"role": "user", "content": "你好"},
  {"role": "assistant", "content": "你好，有什么可以帮您？"},
  {"role": "user", "content": "信用卡怎么申请？"},
  {"role": "assistant", "content": "您可以通过以下方式申请信用卡..."}
]
```

**格式 2：创设平台格式（`source_format=platform`）**

平台特有的会话记录格式，包含会话 ID、时间戳、发送者类型等字段。

```json
[
  {
    "session_id": "sess_001",
    "sender_type": "user",
    "message": "你好",
    "timestamp": "2025-01-01 10:00:00"
  },
  {
    "session_id": "sess_001",
    "sender_type": "bot",
    "message": "你好，有什么可以帮您？",
    "timestamp": "2025-01-01 10:00:02"
  }
]
```

**格式 3：自定义格式（`source_format=custom`）**

通过 `field_mapping` 指定字段名与角色值的映射关系。

#### `field_mapping` 子结构

| 子参数名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `role_field` | string | 是 | - | 原始记录中表示角色的字段名 |
| `content_field` | string | 是 | - | 原始记录中表示消息内容的字段名 |
| `role_values` | object | 是 | - | 角色值映射，将原始角色值映射为 `user` / `assistant` / `system` |

```json
{
  "role_field": "sender",
  "content_field": "text",
  "role_values": {
    "customer": "user",
    "agent": "assistant",
    "sys": "system"
  }
}
```

## 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `messages` | array | 标准 OpenAI messages 格式的对话列表 |
| `total_turns` | integer | 输出的实际对话轮次数 |
| `original_turns` | integer | 输入记录中的原始轮次数（截断前） |
| `truncated` | boolean | 是否发生了截断（轮次截断或 token 截断） |

## 处理逻辑

1. **格式识别**：根据 `source_format` 判断输入格式。`auto` 模式下，检测首条记录是否包含 `role` 字段（OpenAI 格式）或 `sender_type` 字段（平台格式），否则尝试 `field_mapping`
2. **格式转换**：将各格式统一转换为 `[{"role": "...", "content": "..."}]` 结构
3. **空值过滤**：移除 `content` 为空或 None 的消息
4. **轮次截断**：按 `max_turns` 从最近的对话向前保留，保证 user-assistant 成对
5. **Token 截断**：若 `max_tokens > 0`，从最早的轮次开始丢弃，直到总 token 估算值不超过上限
6. **System Prompt 注入**：若 `system_prompt` 非空，在 messages 开头插入 `{"role": "system", "content": "..."}`
7. **当前问题追加**：若 `rewritten_query` 非空则追加；否则若 `current_query` 非空则追加

## 输入示例

```json
{
  "history_records": [
    {
      "session_id": "sess_001",
      "sender_type": "user",
      "message": "你好",
      "timestamp": "2025-01-01 10:00:00"
    },
    {
      "session_id": "sess_001",
      "sender_type": "bot",
      "message": "你好，有什么可以帮您？",
      "timestamp": "2025-01-01 10:00:02"
    },
    {
      "session_id": "sess_001",
      "sender_type": "user",
      "message": "信用卡被冻结了",
      "timestamp": "2025-01-01 10:01:00"
    },
    {
      "session_id": "sess_001",
      "sender_type": "bot",
      "message": "信用卡被冻结通常是由于风险监控触发...",
      "timestamp": "2025-01-01 10:01:05"
    }
  ],
  "source_format": "platform",
  "current_query": "那怎么解除冻结呢？",
  "rewritten_query": "信用卡被冻结后如何解除？",
  "system_prompt": "你是一个专业的银行客服助手，请用简洁专业的语言回答用户问题。",
  "max_turns": 5,
  "max_tokens": 0
}
```

## 输出示例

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
    "total_turns": 3,
    "original_turns": 2,
    "truncated": false
  }
}
```

## 使用场景

1. **知识问答多轮对话**：在 query_rewriter 之前，将平台历史记录转为标准 messages，传入重写算子做上下文感知的查询改写
2. **流程测试**：快速构造标准 messages 格式用于各算子的独立测试
3. **跨平台对接**：不同平台的会话格式统一转换后传入问答流程

## 目录结构（计划）

```text
history_messages_generator_1_0_0/
├── main.py         # 算子入口，参数校验与异常处理
├── core.py         # 格式转换、轮次截断、token 估算核心逻辑
├── response.py     # 响应结构与错误码
├── log.py          # 日志配置
├── operator.yml    # 算子定义文件
└── README.md
```
