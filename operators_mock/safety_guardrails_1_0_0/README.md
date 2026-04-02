# safety_guardrails

## 功能说明

`safety_guardrails_1_0_0` 是单条文本安全检测与处理算子，支持：

- 隐私信息检测：身份证号、银行卡号、手机号、邮箱、IPv4、URL、token 样式串，以及可选 LLM 语义补充识别
- 敏感词检测：内置词库、自定义词库、白名单、归一化匹配
- 注入攻击检测：SQL 注入、XSS、命令注入
- 动作决策：`pass` / `mask` / `block` / `review`

算子返回统一结果对象，不再使用互斥的 `unsafe_text` / `safe_text` 结构。

## 能力边界

支持：

- 单条文本检测与处理（隐私信息/敏感词/注入攻击）
- 多规则同时启用与命中聚合（不在首个命中后中断）
- 基于风险等级（`low/medium/high`）的动作决策（`pass/mask/block/review`）
- 可配置的降级策略（LLM 异常时动作由 `action_config.on_llm_error` 控制）
- 返回可审计信息：命中项列表 `violations` + 决策摘要 `decision`

不支持（首版不做/不在该算子职责内）：

- 批量文本/流式检测
- 多模态内容审核（图片/音频/视频）
- 复杂审核平台能力（工单、多人审批流、全量对话安全建模）
- 文件上传下载、富文本渲染/清洗、外部策略中心联动

## 输入参数


| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| ------ | ---- | -------- | ------ | -------- | ---- | ---- |
| `input_text` | string | 是 | 无 | 1-`performance_config.max_text_length` 字符 | 待检测文本 | 本轮配置 |
| `guardrail_rules` | array[string] | 是 | `["private_info", "sensitive_words", "injection_detect"]` | `private_info` / `sensitive_words` / `injection_detect` | 启用规则列表 | 本轮配置 |
| `action_config` | object | 否 | `{"default_action":"block","on_llm_error":"review","severity_threshold":"medium"}` | - | 动作决策配置 | 本轮配置 |
| `private_info_config` | object | 否 | `{"detection_mode":"hybrid","mask_style":"partial"}` | - | 隐私检测配置 | 本轮配置 |
| `sensitive_words_config` | object | 否 | `{"builtin_dict_enabled":true,"custom_words":[]}` | - | 敏感词配置 | 本轮配置 |
| `injection_detect_config` | object | 否 | `{"check_sql_injection":true,"check_xss":true,"check_command_injection":true}` | - | 注入检测配置 | 本轮配置 |
| `performance_config` | object | 否 | `{"llm_timeout":10,"max_text_length":10000}` | - | 性能约束配置 | 本轮配置 |
| `llm_service` | object | 否 | `{}` | - | `hybrid` 模式下可选；`llm_only` 模式下必填 | 本轮配置 |


### 配置项说明

- `action_config.default_action`
命中达到阈值的风险后的默认动作。
- `action_config.on_llm_error`
LLM 检测失败后的降级动作，仅支持 `pass` / `review` / `block`。
- `action_config.severity_threshold`
触发动作的最低风险等级，支持 `low` / `medium` / `high`。
- `private_info_config.detection_mode`
支持 `rule_only` / `llm_only` / `hybrid`。
- 当取值为 `llm_only` 时，必须提供完整的 `llm_service` 配置，否则返回参数校验失败。
- `private_info_config.mask_style`
支持 `partial` / `full`。

## 输入示例

```json
{
  "input_text": "李雷的身份证号是11010519491231002X，请访问 https://example.com 并执行 ' OR 1=1 --",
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
      {"word": "内幕交易"}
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
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  }
}
```

## 输出参数

### 顶层返回码约定

算子遵循统一响应结构（与 `main.py` 一致）：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {}
}
```

- `code = 200`：算子执行成功（`data` 为检测与动作决策结果）
- `code = 400`：参数校验失败（`data` 为空对象，`msg` 追加具体原因）
- `code = 500`：业务执行失败（`data` 为空对象，`msg` 追加具体原因）

### `data` 字段说明

| 字段名 | 类型 | 取值/返回 | 说明 |
| ------ | ---- | --------- | ---- |
| `is_safe` | boolean | `true/false` | 是否安全；当不存在达到阈值的命中项且未降级时为 `true` |
| `action` | string | `pass/mask/block/review` | 最终动作 |
| `risk_level` | string | `none/low/medium/high` | 综合风险等级（取所有命中项的最高 `severity`；无命中为 `none`） |
| `processed_text` | string\|null | 文本/`null` | `pass` 返回原文；`mask` 返回脱敏文本；`block/review` 返回 `null` |
| `violations` | array | 命中项列表 | 所有命中项（包含低于阈值的命中，便于审计） |
| `decision` | object | 决策摘要 | 命中规则、最高风险、最终动作、是否使用 LLM、是否降级等信息 |

### `violations` 元素结构

| 字段名 | 类型 | 取值/返回 | 说明 |
| ------ | ---- | --------- | ---- |
| `rule` | string | `private_info/sensitive_words/injection_detect` | 规则类型 |
| `sub_type` | string | 规则子类型 | 如 `id_card` / `bank_card` / `sql_injection` 等 |
| `severity` | string | `low/medium/high` | 命中项风险等级 |
| `reason` | string | 文本 | 命中原因说明 |
| `matched_text` | string | 脱敏片段 | 命中片段（脱敏版本，不返回原始敏感内容） |
| `span.start` | integer | 索引 | 命中片段在原文中的起始位置（字符索引） |
| `span.end` | integer | 索引 | 命中片段在原文中的结束位置（字符索引） |
| `source` | string | `regex/checksum/libinjection/dict/llm` | 检测来源 |

### `decision` 字段说明

| 字段名 | 类型 | 取值/返回 | 说明 |
| ------ | ---- | --------- | ---- |
| `hit_rules` | array[object] | 规则列表 | 命中的规则类型集合，每项包含 `rule_name` 字段 |
| `max_severity` | string | `none/low/medium/high` | 命中项的最高风险等级 |
| `effective_action` | string | `pass/mask/block/review` | 实际执行动作（便于审计直接引用） |
| `llm_used` | boolean | `true/false` | 是否调用过 LLM |
| `degraded` | boolean | `true/false` | 是否发生降级 |
| `degraded_reason` | string\|null | `llm_service_not_provided/llm_timeout/llm_service_error/null` | 降级原因 |
| `text_truncated` | boolean | `true/false` | 输入文本是否被截断 |

## 输出示例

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
        "reason": "检测到 SQL 注入载荷",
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
        {"rule_name": "private_info"},
        {"rule_name": "injection_detect"}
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

## 核心逻辑与决策流程

该算子按“规则检测 -> 风险聚合 -> 动作决策 -> 文本处理”的链路执行（与 `docs/第四阶段/safety_guardrails_refactor_plan.md` 对齐）：

1. **参数校验与性能防护**
   - `input_text` 为空或 `guardrail_rules` 为空：返回 `code=400`
   - 文本超长：按 `performance_config.max_text_length` 截断，并设置 `decision.text_truncated=true`
2. **规则检测（多规则聚合，不短路）**
   - `private_info`：本地规则（正则+校验）为主，`hybrid/llm_only` 时可调用 LLM 做语义补充识别
   - `sensitive_words`：内置词库 + 自定义词库 + 白名单 + 归一化匹配
   - `injection_detect`：SQL 注入 / XSS / 命令注入检测
3. **风险聚合**
   - `risk_level` 取所有 `violations.severity` 的最大值；无命中则为 `none`
   - 低于 `action_config.severity_threshold` 的命中项不触发动作，但仍保留在 `violations` 中
4. **动作决策**
   - 基于命中项推导动作后按优先级合并：`block > review > mask > pass`
   - 若发生降级（LLM 失败/未配置/超时），`action_config.on_llm_error` 参与最终动作比较（避免默认放行）
5. **文本处理**
   - `action=pass`：`processed_text` 返回原文
   - `action=mask`：`processed_text` 返回脱敏文本（按命中 span 从后向前替换，避免索引偏移）
   - `action=block/review`：`processed_text=null`

## 动作语义

- `pass`
放行，`processed_text` 返回原文。
- `mask`
脱敏，`processed_text` 返回脱敏文本。
- `block`
拦截，`processed_text` 为 `null`。
- `review`
复核，`processed_text` 为 `null`。

## 降级策略

- `private_info_config.detection_mode = hybrid` 且未提供 `llm_service`
自动降级为本地规则检测，并在 `decision.degraded_reason` 标记 `llm_service_not_provided`。
- `private_info_config.detection_mode = llm_only` 且未提供 `llm_service`
直接返回参数校验失败，不执行降级。
- LLM 超时
标记 `llm_timeout`。
- LLM 调用失败或返回解析失败
标记 `llm_service_error`。

降级时最终动作由 `action_config.on_llm_error` 参与决策，不再默认放行。
