## 1. 基本信息

算子名称：知识加工算子

算子编号：knowledge_generator

## 2. 功能概述

通过"生产环境切分逻辑 + LLM 处理"的方式，将原始文本加工为包含知识片段与上下文背景的结构化结果。支持简单切分、摘要总结、事实提取三种策略，可控制切分粒度并自动去重。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `raw_text` | string | 是 | 无 | - | 原始输入文本，不能为空，最大长度 50000 字符 |
| `file_name` | string | 否 | `未命名文件` | - | 文件名，用于生成切分前缀与 content_no |
| `extract_strategy` | string | 是 | 无 | 简单切分 / 摘要总结 / 事实提取 | 生成策略 |
| `max_corpus_size` | integer | 是 | 无 | 1～10000 | 一级切分大小上限 |
| `max_content_size` | integer | 是 | 无 | 1～10000 | 二级切分大小上限，且不能大于 `max_corpus_size` |
| `llm_service` | object | 条件 | 无 | - | `摘要总结` / `事实提取` 时必填；`简单切分` 时可省略 |
| `custom_prompt` | string | 否 | 空 | - | 自定义中文 system prompt，传入后覆盖默认提示词 |
| `deduplicate` | boolean | 否 | `true` | - | 是否按 content 去重 |

`llm_service` 结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `base_url` | string | 是 | 模型服务接口地址 |
| `api_key` | string | 是 | 模型调用密钥 |
| `model_name` | string | 是 | 模型名称，如 `Qwen/Qwen3-14B` |

输入参数示例：

```json
{
  "raw_text": "第一章 总则\n本制度用于规范知识点加工流程。\n\n第一条 适用范围\n本制度适用于制度检索与政策解读场景。",
  "file_name": "知识加工制度.docx",
  "extract_strategy": "事实提取",
  "max_corpus_size": 500,
  "max_content_size": 120,
  "custom_prompt": "",
  "deduplicate": true,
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
| `knowledge_items` | array | 生成的知识片段列表 |

`knowledge_items` 中每项的结构如下：

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `content` | string | 知识片段内容 |
| `corpus` | string | 对应的一级背景文本 |
| `gen_policy` | string | 生成策略，值为 `简单切分` / `摘要总结` / `事实提取` |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "knowledge_items": [
      {
        "content": "知识加工制度.docx|第一章总则|本制度用于规范知识点加工流程。",
        "corpus": "知识加工制度.docx|第一章总则|本制度用于规范知识点加工流程。",
        "gen_policy": "简单切分"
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
from knowledge_generator_1_0_0.main import run


if __name__ == "__main__":
    demo_input = {
        "raw_text": "第一章 总则\n本制度用于规范知识点加工流程。\n\n第一条 适用范围\n本制度适用于制度检索与政策解读场景。",
        "file_name": "知识加工制度.docx",
        "extract_strategy": "简单切分",
        "max_corpus_size": 500,
        "max_content_size": 120,
        "deduplicate": True,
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
├── text_cutter.py
├── llm_request.py
├── prompts.py
├── response.py
├── log.py
└── operator.yml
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
| `LLMServiceError` | 501 | LLM 服务调用失败，如请求超时、响应解析失败、服务不可用 |
| `ResultParseError` | 502 | 大模型结果解析失败 |
| `TextSplitError` | 503 | 文本切分失败 |
| `EmptyResultError` | 504 | 未生成有效知识点 |
| 其他 `Exception` | 500 | 业务处理失败，记录异常堆栈 |

**处理逻辑说明**：

切分过程分两层：

1. corpus 层切分：优先按附件、章、节、条、中文编号、数字编号等结构化标题切分。当文本已小于 `max_corpus_size` 且当前分隔符不再是主层级标题时，允许提前停止。当规则分隔符耗尽后仍然超长，会继续尝试更细分隔符；还不够时退化为均等切分。

2. content 层切分：在 corpus 基础上继续按更细的编号、换行、句号切分，同样保留文件名和标题前缀，便于后续知识点溯源。

**状态码说明**：

| 状态码 | 说明 | 使用场景 |
| --- | --- | --- |
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 执行过程中发生异常或业务逻辑处理失败 |
| 501 | LLM 服务调用失败 | 大模型服务不可用或调用异常 |
| 502 | 结果解析失败 | LLM 返回结果无法解析 |
| 503 | 文本切分失败 | 切分策略无法正常执行 |
| 504 | 结果为空 | 未生成任何有效知识点 |

**依赖说明**：

| 库名 | 说明 |
| --- | --- |
| `requests` | HTTP 请求库，用于调用外部 LLM 服务接口 |
