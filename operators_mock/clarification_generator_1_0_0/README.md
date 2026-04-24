## 1. 基本信息

算子名称：查询澄清算子

算子编号：clarification_generator

## 2. 功能概述

当用户问题模糊或缺少关键参数时，生成澄清追问问题，引导用户补充必要信息。

采用"LLM 结构化识别 + 代码模板匹配 + LLM 首次输出兜底"的混合架构，结合对话上下文自主判断是否需要澄清，避免重复追问和用户不耐烦场景。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 |
|--------|------|----------|--------|------|
| `question` | string | 是 | 无 | 用户当前问题 |
| `messages` | array | 否 | `[]` | 对话历史 `[{"role":"user","content":"..."}]` |
| `llm_service` | object | 是 | 无 | LLM 配置（base_url/api_key/model_name） |
| `clarification_rules` | array | 否 | `[]` | 自定义澄清规则，覆盖/扩展默认规则 |
| `enable_fallback_generation` | boolean | 否 | `true` | 未匹配模板时是否使用LLM输出兜底 |

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `need_clarify` | boolean | 是否需要澄清 |
| `question` | string | 合并后的单条追问问题 |
| `missing_types` | array | 缺失类型列表，每项含 `type` 字段 |

## 4. 使用示例

```python
import json
import znwd_operators

demo_input = {
    "question": "那个指标是多少？",
    "messages": [],
    "llm_service": {
        "base_url": "https://api.xxx.com/v1/chat/completions",
        "api_key": "sk-xxx",
        "model_name": "qwen2.5-7b",
    },
}

out = znwd_operators.run("clarification_generator_1_0_0", demo_input)
print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

- 内置 11 种常见缺失类型规则（含开户/转账业务场景）
- 支持通过 `clarification_rules` 自定义规则覆盖或扩展
- 防重复追问通过 LLM 分析对话上下文自主判断
- 单条追问输出，多个缺失项合并为一个问题
