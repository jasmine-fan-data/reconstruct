## 1. 基本信息

算子名称：大模型服务调用算子

算子编号：base_llm_caller

## 2. 功能概述

调用外部大模型服务，支持自定义系统提示词和推理参数，返回模型生成的文本内容。适用于多轮对话、文本生成、问答补全等场景，可作为下游算子的 LLM 调用基础。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `messages` | array | 是 | 无 | 用户输入消息历史，含上下文对话，格式为 `[{role, content}]` |
| `llm_service` | object | 是 | 无 | 大模型服务连接信息 |
| `system_prompt` | string | 否 | 空 | 系统提示词，用于设定模型行为、角色或上下文 |
| `params` | object | 否 | 见下表 | 推理参数 |

`llm_service` 结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `base_url` | string | 是 | 模型服务接口地址 |
| `api_key` | string | 是 | 模型调用密钥 |
| `model_name` | string | 是 | 模型名称，如 `Qwen/Qwen3-14B` |

`params` 结构如下：

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `temperature` | float | 否 | `0.7` | 0～2 | 温度系数，控制生成随机性 |
| `top_p` | float | 否 | `0.9` | 0～1 | 核采样阈值 |
| `top_k` | int | 否 | `50` | 1～100 | 采样候选词数 |
| `max_tokens` | int | 否 | `2048` | 1～32768 | 最大生成果数 |
| `frequency_penalty` | float | 否 | `0` | -2～2 | 频率惩罚系数 |
| `presence_penalty` | float | 否 | `0` | -2～2 | 存在惩罚系数 |

输入参数示例：

```json
{
  "messages": [
    {"role": "user", "content": "什么是机器学习？"},
    {"role": "assistant", "content": "机器学习是人工智能的一个分支，它使计算机能够从数据中学习并做出决策或预测，而无需明确编程。"},
    {"role": "user", "content": "它有哪些主要类型？"}
  ],
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
    "model_name": "Qwen/Qwen3-14B"
  },
  "system_prompt": "你是一位耐心且专业的AI导师，用通俗易懂的语言解释复杂概念。",
  "params": {
    "temperature": 0.7,
    "top_p": 0.9,
    "top_k": 80,
    "max_tokens": 1024,
    "frequency_penalty": 0,
    "presence_penalty": 0
  }
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `response` | string | 模型生成的文本内容 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "response": "机器学习主要有三种类型...\n\n1. **监督学习（Supervised Learning）**：...\n2. **无监督学习（Unsupervised Learning）**：...\n3. **强化学习（Reinforcement Learning）**：..."
  }
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import json
from base_llm_caller_1_0_0.main import run


if __name__ == "__main__":
    demo_input = {
        "messages": [
            {"role": "user", "content": "什么是机器学习？"},
            {"role": "assistant", "content": "机器学习是人工智能的一个分支，它使计算机能够从数据中学习并做出决策或预测。"},
            {"role": "user", "content": "它有哪些主要类型？"}
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen3-14B"
        },
        "system_prompt": "你是一位耐心且专业的AI导师。",
        "params": {
            "temperature": 0.7,
            "top_p": 0.9,
            "top_k": 80,
            "max_tokens": 1024,
            "frequency_penalty": 0,
            "presence_penalty": 0
        },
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

本算子使用 `llm_service` 公共服务字段，遵循平台统一规范：

```json
{
  "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
  "api_key": "sk-xxxx",
  "model_name": "qwen2.5-7b"
}
```

**异常处理说明**：

| 异常类型 | 状态码 | 说明 |
| --- | --- | --- |
| `ParamValidationError` | 400 | 参数校验失败，如缺少必填项、参数类型错误、参数值越界 |
| `LLMServiceError` | 500 | LLM 服务调用失败，如请求超时、响应解析失败、服务不可用 |
| 其他 `Exception` | 500 | 业务处理失败，记录异常堆栈 |

**处理逻辑说明**：

1. 校验输入参数，`messages` 和 `llm_service` 为必填项
2. 解析 `llm_service` 配置，提取 `base_url`、`api_key`、`model_name`
3. 使用 `_validate_llm_params()` 校验推理参数合法性
4. 构建 `messages` 列表，若 `system_prompt` 非空则插入 system 消息
5. 调用外部 LLM 服务接口，传递 api_key 进行鉴权
6. 解析响应结果，提取 `choices[0].message.content` 返回
7. 若调用失败，根据异常类型返回对应的错误码和错误信息

**状态码说明**：

| 状态码 | 说明 | 使用场景 |
| --- | --- | --- |
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | LLM 服务调用失败或执行过程中发生异常 |

**依赖说明**：

| 库名 | 说明 |
| --- | --- |
| `requests` | HTTP 请求库，用于调用外部 LLM 服务接口 |
