## 1. 基本信息

算子名称：检索质量评估算子

算子编号：retrieval_evaluator

## 2. 功能概述

评估检索结果是否充分足以回答用户问题。在答案生成之前，拦截明显失败的检索场景（无召回、分数极低、无质量分层），避免浪费下游 LLM 调用和答案质量评估的 tokens。

该算子为纯评估算子，不触发任何重试或重新检索动作。下游编排模板的条件路由节点根据 `action` 字段值（`proceed`/`retry`/`fallback`）决定流程走向。

与 `answer_evaluator` 的职责分层：

| 层级 | 算子 | 职责 | 评估方式 |
|------|------|------|----------|
| 检索后 | `retrieval_evaluator` | 拦截硬失败：无召回、分数极低、无质量分层 | 纯规则/统计，无 LLM 依赖 |
| 生成后 | `answer_evaluator` | 深度评估答案质量：语义相关、事实一致、完整 | LLM 驱动 |

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
|--------|------|----------|--------|----------|------|
| `question` | string | 是 | 无 | - | 用户原始问题。无 score 字段时用于估算文本相似度 |
| `candidate_docs` | array | 是 | 无 | - | 候选文档列表，结构与上游检索、合并、重排算子保持一致 |
| `min_docs` | int | 否 | 1 | >= 0 | 最少召回文档数阈值。低于此值判定为 `retry` |
| `min_top_score` | float | 否 | 0.3 | 0.0 ~ 1.0 | 候选文档最高分最低阈值。低于此值判定为 `retry` |
| `doc_score_field` | string | 否 | `"score"` | - | 候选文档中分数字段名，不存在时退化为文本相似度估算 |
| `doc_chunk_field` | string | 否 | `"content"` | - | 候选文档中文本字段名，无 score 时用于 SequenceMatcher 相似度估算 |

`candidate_docs` 标准格式：

```json
[
  {
    "content": "信用卡提额需要良好的用卡记录和按时还款记录，可通过手机银行或客服热线申请。",
    "score": 0.92,
    "metadata": {"doc_id": "d001", "name": "信用卡使用指南.pdf"}
  }
]
```

输入参数示例：

```json
{
  "question": "信用卡怎么提升额度？",
  "candidate_docs": [
    {
      "content": "信用卡提额需要良好的用卡记录和按时还款记录，可通过手机银行或客服热线申请。",
      "score": 0.92,
      "metadata": {"doc_id": "d001"}
    },
    {
      "content": "信用卡被冻结通常是由于风险监控触发，可致电客服解冻。",
      "score": 0.45,
      "metadata": {"doc_id": "d002"}
    }
  ],
  "min_docs": 1,
  "min_top_score": 0.3,
  "doc_score_field": "score",
  "doc_chunk_field": "content"
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `is_sufficient` | boolean | 检索结果是否充分 |
| `action` | string | 建议动作：`proceed`（继续）/`retry`（换策略重试）/`fallback`（走兜底） |
| `reason` | string | 判定理由，人类可读 |
| `doc_count` | int | 召回文档总数 |
| `quality_doc_count` | int | 判定为高质量（头部）的文档数 |
| `max_score` | float | 最高分数 |
| `avg_score` | float | 平均分数 |
| `score_gap_ratio` | float | 最大断崖 / 分布范围（0-1，调试参考） |

输出参数示例：

```json
{
  "is_sufficient": true,
  "action": "proceed",
  "reason": "检测到 1 篇头部高质量文档",
  "doc_count": 2,
  "quality_doc_count": 1,
  "max_score": 0.92,
  "avg_score": 0.69,
  "score_gap_ratio": 0.47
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
        "question": "信用卡怎么提升额度？",
        "candidate_docs": [
            {
                "content": "信用卡提额需要良好的用卡记录和按时还款记录，可通过手机银行或客服热线申请。",
                "score": 0.92,
                "metadata": {"doc_id": "d001", "name": "信用卡使用指南.pdf"},
            },
            {
                "content": "信用卡被冻结通常是由于风险监控触发，可致电客服解冻。",
                "score": 0.45,
                "metadata": {"doc_id": "d002"},
            },
        ],
        "min_docs": 1,
        "min_top_score": 0.3,
        "doc_score_field": "score",
        "doc_chunk_field": "content",
    }

    out = znwd_operators.run("retrieval_evaluator_1_0_0", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```
.
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

处理逻辑说明：

1. 接收用户问题和候选文档列表
2. 提取或估算每篇文档的相关度分数（优先使用文档自带 score 字段，否则用 SequenceMatcher 估算）
3. 应用自适应质量分层判定：
   - 硬失败（无召回）-> `fallback`
   - 召回数量不足 -> `retry`
   - 最高分低于阈值 -> `retry`
   - 单篇高分文档 -> `proceed`（跳过分层分析）
   - 分数无差异或分布平滑 -> `retry`
   - 高质量头部占比过低 -> `retry`
   - 检测到明确高质量头部 -> `proceed`
4. 返回标准响应格式的评估结果

判定规则说明：

- **自适应分层**：基于分数分布的断崖分析，找出"高质量头部"与"低质量尾部"的分界点
- **最低最高分阈值（默认 0.3）**：候选文档最高分低于该值时视为整体质量不足
- **断崖深度阈值（0.25）**：max_gap / score_range 低于此值视为无明显分层
- **头部占比阈值（0.3）**：头部高质量文档占比不低于 30%

注意事项：

- 该算子无 LLM 依赖，纯规则/统计驱动，执行速度快
- 单文档场景默认通过，深度质量评估由下游 `answer_evaluator` 兜底
- 无 score 字段时自动退化为 SequenceMatcher 文本相似度估算
- 该算子不触发任何重试或重新检索动作，仅提供质量信号
