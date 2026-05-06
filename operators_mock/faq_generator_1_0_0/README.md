## 1. 基本信息

算子名称：FAQ 自动生成算子

算子编号：faq_generator

## 2. 功能概述

基于指定的语料背景和用户自定义的 Prompt 模板，利用 LLM 服务反向生成测试用的 FAQ 问答对。根据 `words_per_qa` 参数控制生成密度，确保评估集的覆盖率。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `corpus_list` | array | 是 | 无 | - | 待处理的原始语料文本列表，格式为 `[{corpus: string}]` |
| `sys_prompt` | string | 否 | 默认提示词 | - | 系统提示词 |
| `usr_prompt` | string | 否 | 默认提示词 | - | 用户提示词，需包含 `{{content}}`，可选 `{{num_qa}}` |
| `words_per_qa` | integer | 否 | `500` | 1～50000 | 密度控制，例如每 500 字尝试生成 1 个问答对 |
| `llm_service` | object | 是 | 无 | - | LLM 配置结构体 |

`llm_service` 结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `base_url` | string | 是 | 模型服务接口地址 |
| `api_key` | string | 是 | 模型调用密钥 |
| `model_name` | string | 是 | 模型名称，如 `Qwen/Qwen3-14B` |

输入参数示例：

```json
{
  "corpus_list": [
    {"corpus": "在 AI 平台设计中，算子定义为平台的基本执行单元。每个算子负责特定的原子功能，如文本分词、实体识别、检索排序等。"},
    {"corpus": "平台支持可视化的算子编排界面，用户可以通过拖拽和连接的方式，将多个算子组合成复杂的工作流程。"}
  ],
  "sys_prompt": "你是一个专业的技术文档问答对生成专家。",
  "usr_prompt": "根据以下内容生成1个问答对：\n{{content}}",
  "words_per_qa": 200,
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
    "model_name": "Qwen/Qwen3-14B"
  }
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `knowledge_items` | array | 生成的 FAQ 问答对列表 |

`knowledge_items` 中每项的结构如下：

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `content` | string | LLM 生成的问答对文本，格式为 `Q: ...\nA: ...` |
| `corpus` | string | 该问答对所参考的语料片段 |
| `gen_policy` | string | 固定值：`gen_qa` |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "knowledge_items": [
      {
        "content": "Q: 什么是算子？\nA: 算子是平台的基本执行单元，负责特定的原子功能。",
        "corpus": "在 AI 平台设计中，算子定义为平台的基本执行单元。",
        "gen_policy": "gen_qa"
      }
    ]
  }
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import json
from faq_generator_1_0_0.main import run


if __name__ == "__main__":
    demo_input = {
        "corpus_list": [
            {"corpus": "在 AI 平台设计中，算子定义为平台的基本执行单元。"}
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "words_per_qa": 500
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
├── llm_request.py
├── prompts.py
├── operator.yml
└── response.py
```

**公共服务说明**：

本算子使用 `llm_service` 公共服务字段，遵循平台统一规范：

```json
{
  "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
  "api_key": "sk-xxxx",
  "model_name": "Qwen-VL"
}
注：当 `ocr_mode` 为 `off` 时，不需要提供 `llm_service`。
```

**异常处理说明**：

| 异常类型 | 状态码 | 说明 |
| --- | --- | --- |
| `ParamValidationError` | 400 | 参数校验失败，如缺少必填项、usr_prompt 缺少 `{{content}}` 占位符 |
| `LLMServiceError` | 501 | LLM 服务调用失败，如请求超时、服务不可用 |
| `ResultParseError` | 502 | LLM 结果解析失败，无法识别有效的 Q/A 对 |
| `EmptyResultError` | 503 | 未生成任何有效问答对 |
| 其他 `Exception` | 500 | 业务处理失败，记录异常堆栈 |

**状态码说明**：

| 状态码 | 说明 | 使用场景 |
| --- | --- | --- |
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 执行过程中发生异常或业务逻辑处理失败 |
| 501 | LLM 服务调用失败 | 大模型服务不可用或调用异常 |
| 502 | 结果解析失败 | LLM 返回结果无法解析为有效的问答对 |
| 503 | 结果为空 | 未生成任何有效问答对 |

**处理逻辑说明**：

1. 校验 `corpus_list` 非空，检查 `usr_prompt` 是否包含必要的 `{{content}}` 占位符
2. 根据 `words_per_qa` 将每个 corpus 划分为多个逻辑段落
3. 对每个段落执行 LLM 调用，将段落内容注入 `usr_prompt`，配合 `sys_prompt` 生成问答对
4. 收集所有生成的 QA 片段，组装成 `knowledge_items` 列表返回
5. 对 LLM 返回的 Question/Answer 格式进行正则解析，确保 `content` 字段整洁

**注意事项**：

- `usr_prompt` 必须包含 `{{content}}` 占位符，否则算子会拒绝执行
- 当 corpus 极长且分片较多时，采用异步并发调用 LLM 服务以缩短等待时间

**依赖说明**：

| 库名 | 说明 |
| --- | --- |
| `requests` | HTTP 请求库，用于调用外部 LLM 服务接口 |
