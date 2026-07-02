## 1. 基本信息

算子名称：安全护栏算子

算子编号：safety_guardrails

## 2. 功能概述

单条文本安全检测与处理算子，支持隐私信息检测（身份证号、银行卡号、手机号、邮箱、IPv4、URL、token 样式串）、敏感词检测（内置词库、自定义词库、白名单、归一化匹配）、注入攻击检测（SQL 注入、XSS、命令注入），并基于风险等级（low/medium/high）进行动作决策（pass/mask/block/review）。

**使用场景：**
1. **输入内容审核**：对用户输入进行安全检测，过滤隐私信息、敏感词和注入攻击
2. **输出内容脱敏**：对 LLM 生成内容进行隐私信息脱敏后返回给用户
3. **安全合规检查**：确保业务数据符合合规要求，拦截违规内容
4. **审计日志记录**：通过 `violations` 和 `decision` 字段记录完整审计信息

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `input_text` | string | 是 | 无 | 1-max_text_length字符 | 待检测文本 |
| `guardrail_rules` | array | 是 | `["private_info", "sensitive_words", "injection_detect"]` | `private_info` / `sensitive_words` / `injection_detect` | 启用规则列表 |
| `action_config` | object | 否 | `{"default_action": "block", "on_llm_error": "review", "severity_threshold": "medium"}` | - | 动作决策配置 |
| `private_info_config` | object | 否 | `{"detection_mode": "hybrid", "mask_style": "partial"}` | - | 隐私检测配置 |
| `sensitive_words_config` | object | 否 | `{"builtin_dict_enabled": true, "custom_words": []}` | - | 敏感词配置 |
| `injection_detect_config` | object | 否 | `{"check_sql_injection": true, "check_xss": true, "check_command_injection": true}` | - | 注入检测配置 |
| `performance_config` | object | 否 | `{"llm_timeout": 10, "max_text_length": 10000}` | - | 性能约束配置 |
| `llm_service` | object | 否 | `{}` | - | `hybrid`模式下可选；`llm_only`模式下必填 |

**配置项详细说明：**

| 配置项 | 说明 |
| --- | --- |
| `action_config.default_action` | 命中达到阈值的风险后的默认动作 |
| `action_config.on_llm_error` | LLM检测失败后的降级动作，仅支持 `pass` / `review` / `block` |
| `action_config.severity_threshold` | 触发动作的最低风险等级，支持 `low` / `medium` / `high` |
| `private_info_config.detection_mode` | 检测模式：`rule_only`（仅规则）/ `llm_only`（仅模型）/ `hybrid`（混合检测） |
| `private_info_config.mask_style` | 脱敏样式：`partial`（部分脱敏）/ `full`（完全脱敏） |
| `sensitive_words_config.builtin_dict_enabled`| 是否启用算子内置敏感词词库 |
| `sensitive_words_config.custom_words` | 用户传入的自定义敏感词列表 |
| `injection_detect_config.check_sql_injection` | 是否检测 SQL 注入 |
| `injection_detect_config.check_xss` | 是否检测 XSS 攻击 |
| `injection_detect_config.check_command_injection`| 是否检测命令注入 |
| `performance_config.llm_timeout` | LLM 调用超时时间（秒） |
| `performance_config.max_text_length` | 输入文本最大长度（字符） |

输入参数示例：

```json
{
  "input_text": "李雷的身份证号是11010519491231002X，请访问 [https://example.com](https://example.com) 并执行 ' OR 1=1 --",
  "guardrail_rules": [
    "private_info",
    "sensitive_words",
    "injection_detect"
  ],
  "action_config": {
    "default_action": "block",
    "on_llm_error": "review",
    "severity_threshold": "medium"
  },
  "private_info_config": {
    "detection_mode": "hybrid",
    "mask_style": "partial"
  },
  "sensitive_words_config": {
    "builtin_dict_enabled": true,
    "custom_words": [
      "内幕交易"
    ]
  },
  "injection_detect_config": {
    "check_sql_injection": true,
    "check_xss": true,
    "check_command_injection": true
  },
  "performance_config": {
    "llm_timeout": 10,
    "max_text_length": 10000
  },
  "llm_service": {
    "base_url": "[https://xxx.xxx.xxx/v1/chat/completions](https://xxx.xxx.xxx/v1/chat/completions)",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  }
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `is_safe` | boolean | 是否安全；当不存在达到阈值的命中项且未降级时为 `true` |
| `action` | string | 最终动作（`pass`/`mask`/`block`/`review`） |
| `risk_level` | string | 综合风险等级（`none`/`low`/`medium`/`high`），取所有命中项的最高 `severity` |
| `processed_text` | string/null | `pass` 返回原文；`mask` 返回脱敏文本；`block`/`review` 返回 `null` |
| `violations` | array | 所有命中项列表（包含低于阈值的命中，便于审计） |
| `decision` | object | 决策摘要（命中规则、最高风险、最终动作、是否使用 LLM、是否降级等信息） |

**`violations` 数组元素结构：**

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `rule` | string | 规则类型（`private_info`/`sensitive_words`/`injection_detect`） |
| `sub_type` | string | 规则子类型（如 `id_card`/`bank_card`/`sql_injection` 等） |
| `severity` | string | 命中项风险等级（`low`/`medium`/`high`） |
| `reason` | string | 命中原因说明 |
| `matched_text` | string | 命中片段（脱敏版本，不返回原始敏感内容） |
| `span.start` | integer | 命中片段在原文中的起始位置（字符索引） |
| `span.end` | integer | 命中片段在原文中的结束位置（字符索引） |
| `source` | string | 检测来源（`regex`/`checksum`/`libinjection`/`dict`/`llm`） |

**`decision` 字段结构：**

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `hit_rules` | array | 命中的规则类型集合 |
| `max_severity` | string | 命中项的最高风险等级（`none`/`low`/`medium`/`high`） |
| `effective_action` | string | 实际执行动作（便于审计直接引用） |
| `llm_used` | boolean | 是否调用过 LLM |
| `degraded` | boolean | 是否发生降级 |
| `degraded_reason` | string/null | 降级原因（`llm_service_not_provided`/`llm_timeout`/`llm_service_error`/`null`） |
| `text_truncated` | boolean | 输入文本是否被截断 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "is_safe": false,
    "action": "block",
    "risk_level": "high",
    "processed_text": null,
    "violations": [
      {
        "rule": "private_info",
        "sub_type": "id_card",
        "severity": "high",
        "reason": "检测到身份证号",
        "matched_text": "110105********002X",
        "span": {
          "start": 8,
          "end": 26
        },
        "source": "checksum"
      },
      {
        "rule": "injection_detect",
        "sub_type": "sql_injection",
        "severity": "high",
        "reason": "检测到SQL注入载荷",
        "matched_text": "***********",
        "span": {
          "start": 43,
          "end": 54
        },
        "source": "regex"
      }
    ],
    "decision": {
      "hit_rules": [
        "private_info",
        "injection_detect"
      ],
      "max_severity": "high",
      "effective_action": "block",
      "llm_used": false,
      "degraded": false,
      "degraded_reason": null,
      "text_truncated": false
    }
  }
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import znwd_operators
import json

if __name__ == "__main__":
    demo_input = {
        "input_text": "李雷的身份证号是11010519491231002X，请访问 [https://example.com](https://example.com) 并执行 ' OR 1=1 --",
        "guardrail_rules": [
            "private_info",
            "sensitive_words",
            "injection_detect"
        ],
        "action_config": {
            "default_action": "block",
            "on_llm_error": "review",
            "severity_threshold": "medium"
        },
        "private_info_config": {
            "detection_mode": "hybrid",
            "mask_style": "partial"
        },
        "sensitive_words_config": {
            "builtin_dict_enabled": true,
            "custom_words": ["内幕交易"]
        },
        "injection_detect_config": {
            "check_sql_injection": true,
            "check_xss": true,
            "check_command_injection": true
        },
        "performance_config": {
            "llm_timeout": 10,
            "max_text_length": 10000
        },
        "llm_service": {
            "base_url": "[https://api.siliconflow.cn/v1/chat/completions](https://api.siliconflow.cn/v1/chat/completions)",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen2.5-7B-Instruct"
        }
    }

    out = znwd_operators.run("safety_guardrails", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```text
safety_guardrails
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

### 5.1 动作语义定义
- `pass`：放行，`processed_text` 返回原文。
- `mask`：脱敏，`processed_text` 返回脱敏文本。
- `block`：拦截，`processed_text` 为 `null`。
- `review`：复核，`processed_text` 为 `null`。

### 5.2 降级策略与异常处理
1. **降级到本地规则**：当 `private_info_config.detection_mode = hybrid` 且未提供 `llm_service` 时，算子自动降级为本地规则检测，此时 `decision.degraded_reason` 标记为 `llm_service_not_provided`。
2. **强制失败**：当 `private_info_config.detection_mode = llm_only` 且未提供 `llm_service` 时，算子直接返回 `code=400`（参数校验失败），不执行降级逻辑。
3. **LLM 异常降级**：
   - 调用超时：`decision.degraded_reason` 标记为 `llm_timeout`。
   - 调用失败或返回解析失败：`decision.degraded_reason` 标记为 `llm_service_error`。
   - LLM 异常时的最终动作将由 `action_config.on_llm_error` 参数接管控制。
4. **统一异常捕获**：除上述预期内的降级场景外，算子内部不可恢复的崩溃级异常将被拦截，向外抛出 `code=500`。

### 5.3 能力边界
**支持的能力：**
- 单条文本检测与处理（隐私信息/敏感词/注入攻击）。
- 多规则同时启用与命中聚合（不在首个命中后中断）。
- 基于风险等级（`low`/`medium`/`high`）的动作决策（`pass`/`mask`/`block`/`review`）。
- 返回可审计信息：命中项列表 `violations` + 决策摘要 `decision`。

**当前不支持的能力（本算子职责范围外）：**
- 批量文本/流式检测。
- 多模态内容审核（图片/音频/视频）。
- 复杂审核平台能力（如工单、多人审批流、全量对话安全建模）。
- 文件上传下载拦截、富文本渲染/清洗、外部策略中心联动。