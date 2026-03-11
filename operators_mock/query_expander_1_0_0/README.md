# query_expander_1_0_0 — 扩展问题生成算子

## 功能说明
根据用户输入的初始问题，结合给定的扩展方向（如横向拓宽、深度追问或多角度切入）及上下文背景，自动生成多个相关的扩展问题。可用于引导用户持续提问、丰富对话意图，或提升下游知识库检索的召回率。

## 输入参数

| 参数名          | 类型   | 是否必填 | 默认值    | 取值范围                                                                      | 说明                           | 来源              |
| --------------- | ------ | -------- | --------- | ----------------------------------------------------------------------------- | ------------------------------ | ----------------- |
| `messages`      | array  | 是       | 无        | -                                                                             | 待补全的对话消息列表（支持多轮对话上下文），列表内每个元素为包含`role`和`content`的字典 | 上游传入          |
| `llm_service`   | json   | 是       | 无        | -                                                                             | 大模型连接配置信息，包含`base_url`（服务地址）、`api_key`（密钥）、`model_name`（模型名） | 本轮配置          |
| `expand_type`   | string | 否       | broaden   | broaden（横向拓宽）、deepen（深度追问）、diverse_angles（多角度视角）          | 问题扩展的方向                 | 本轮配置          |
| `expand_size`   | int    | 否       | 3         | ≥1                                                                            | 期望生成的扩展问题数量         | 本轮配置          |
| `extra_context` | string | 否       | 无        | -                                                                             | 问题背景/相关上下文信息（如用户画像、业务场景等）                    | 上游传入/本轮配置 |

### 子参数说明
#### `messages` 子结构
| 子参数名 | 类型   | 是否必填 | 说明                     |
| -------- | ------ | -------- | ------------------------ |
| `role`   | string | 是       | 消息发送者角色（user/assistant/system） |
| `content`| string | 是       | 消息具体内容             |

#### `llm_service` 子结构
| 子参数名   | 类型   | 是否必填 | 说明                     |
| ---------- | ------ | -------- | ------------------------ |
| `base_url` | string | 是       | 大模型服务接口地址       |
| `api_key`  | string | 是       | 大模型调用密钥           |
| `model_name`| string| 是       | 调用的大模型名称         |

## 输入示例
```json
{
  "messages":[
    {
      "role": "user",
      "content": "我想了解一下适合老年人的理财。"
    },
    {
      "role": "assistant",
      "content": "您好！我们有大额存单和R1级别的低风险理财产品，非常适合对安全性要求较高的客户。"
    },
    {
      "role": "user",
      "content": "你们银行的理财产品有风险吗？"
    }
  ],
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "expand_type": "broaden",
  "expand_size": 3,
  "extra_context": "用户为60岁以上的退休老人，风险承受能力较低，正在咨询大额存单和R1级别理财产品。"
}
```
## 输出格式

返回包含 expanded_queries（扩展问题列表）字段的 JSON 结果：
```json
{
  "expanded_queries":[
    {"expanded_query":"哪些理财产品最适合风险承受能力较低的老年人？"},
    {"expanded_query":"R1级别的理财产品和大额存单相比，哪个保本更安全？"},
    {"expanded_query":"如果理财产品发生亏损，本金还能拿回来吗？"}
  ]
}
```
