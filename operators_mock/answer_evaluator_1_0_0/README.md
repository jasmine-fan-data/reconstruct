## 1. 基本信息

算子名称：答案质量评估算子

算子编号：answer_evaluator

## 2. 功能概述

对生成的答案进行多维度质量评估。通过一次 LLM 调用，从相关性、事实一致性、完整性三个维度对答案打分（1-5 分），并计算综合总分。低于阈值的答案会被标记为未通过，为编排流程提供质量信号。

该算子为纯评估算子，不触发任何重试或重新生成动作。下游流程由编排模板的条件路由节点根据 `is_passed` 结果控制。

## 3. 参数说明

### 3.1 输入参数

| 参数名            | 类型       | 是否必填 | 默认值 | 取值范围     | 说明                                                         |
| ----------------- | ---------- | -------- | ------ | ------------ | ------------------------------------------------------------ |
| `question`        | string     | 是       | 无     | -            | 用户原始问题                                                 |
| `answer`          | string     | 是       | 无     | -            | 待评估的答案文本                                             |
| `candidate_docs`  | string     | 否       | 无     | -            | 参考文档列表（JSON字符串），用于事实一致性评估。为空时跳过事实一致性评估 |
| `llm_service`     | json       | 是       | 无     | -            | LLM 调用配置                                                 |
| `score_threshold`     | float      | 否       | 3.0    | 1.0 ~ 5.0   | 总分阈值，低于此值判定为未通过                              |
| `doc_chunk_field`   | string     | 否       | content | -           | 候选文档中切片文本的字段名，如 content、chunk、text |

`llm_service` 结构如下：

```json
{
  "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
  "api_key": "sk-xxxx",
  "model_name": "qwen2.5-7b"
}
```

`candidate_docs` 标准传入格式为 JSON 字符串：`'[{"content": "文档内容", ...}]'`。

文档元素的字段不固定，根据查询的表 schema 不同而变化。通过 `doc_chunk_field` 参数指定实际字段名，算子从该字段提取参考文本。

输入参数示例：

```json
{
  "question": "信用卡怎么提升额度？",
  "answer": "提升信用卡额度需要保持良好的用卡记录、按时还款，并可通过手机银行或拨打客服热线申请提额。",
  "candidate_docs": "[{\"retriever_from\":\"emb_res\",\"content_no\":\"doc_001\",\"content\":\"信用卡提额需要良好的用卡记录和按时还款记录，可通过手机银行或客服热线申请。\",\"score\":0.92,\"metadata\":{\"doc_id\":\"d001\",\"name\":\"信用卡使用指南.pdf\"}}]",
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-xxx",
    "model_name": "Qwen/Qwen3-14B"
  },
  "score_threshold": 3.0,
  "doc_chunk_field": "content"
}
```

### 3.2 输出参数

| 参数名                      | 类型    | 说明                                                    |
| --------------------------- | ------- | ------------------------------------------------------- |
| `relevance_score`           | integer | 相关性评分（1-5 分）                                     |
| `relevance_reason`          | string  | 相关性评分理由                                           |
| `factual_consistency_score` | integer | 事实一致性评分（0-5 分，0 表示无参考文档无法评估）         |
| `factual_consistency_reason`| string  | 事实一致性评分理由                                       |
| `completeness_score`        | integer | 完整性评分（1-5 分）                                     |
| `completeness_reason`       | string  | 完整性评分理由                                           |
| `overall_score`             | float   | 总分（三维度等权平均，保留一位小数）                       |
| `is_passed`                 | boolean | 总分是否达到阈值                                         |

输出参数示例：

```json
{
  "relevance_score": 4,
  "relevance_reason": "答案直接回应了用户关于信用卡提额的问题",
  "factual_consistency_score": 5,
  "factual_consistency_reason": "答案中的所有事实均可在参考文档中找到依据",
  "completeness_score": 4,
  "completeness_reason": "答案较为完整地回答了提额方式和条件",
  "overall_score": 4.3,
  "is_passed": true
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
        "answer": "提升信用卡额度需要保持良好的用卡记录、按时还款，并可通过手机银行或拨打客服热线申请提额。",
        "candidate_docs": json.dumps([
            {
                "retriever_from": "emb_res",
                "content_no": "doc_001",
                "content": "信用卡提额需要良好的用卡记录和按时还款记录，可通过手机银行或客服热线申请。",
                "score": 0.92,
                "metadata": {"doc_id": "d001", "name": "信用卡使用指南.pdf"},
            }
        ], ensure_ascii=False),
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen3-14B",
        },
        "score_threshold": 3.0,
        "doc_chunk_field": "content",
    }

    out = znwd_operators.run("answer_evaluator_1_0_0", demo_input)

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

1. 接收用户问题、待评估答案、候选文档列表和 LLM 配置
2. 构建包含评分标准的结构化 Prompt（三个维度各 1-5 分）
3. 调用 LLM 服务，要求以 JSON 格式输出评分结果
4. 解析 LLM 返回的 JSON，钳制分数到有效范围 [1, 5]
5. 计算总分（三维度等权平均）并与阈值比较
6. 返回标准响应格式的评分结果

评分维度说明：

- **相关性**：评估答案是否切题，是否直接回应了用户的问题
- **事实一致性**：评估答案中的事实陈述是否与参考文档一致，是否存在幻觉
- **完整性**：评估答案是否充分回答了问题，是否遗漏了参考文档中的关键信息

注意事项：

- 候选文档为空时，事实一致性维度评分标记为 0，msg 中会提示"无参考文档，事实一致性评估已跳过"
- LLM 调用失败或响应解析失败时，返回 `code: 500` 和默认零分结果
- 该算子仅返回 200（成功）、400（参数失败）、500（业务失败）三种状态码
- 该算子不触发任何重试或重新生成动作，仅提供质量信号
