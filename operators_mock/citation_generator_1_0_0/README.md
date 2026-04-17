## 1. 基本信息

算子名称：引用溯源算子

算子编号：citation_generator

## 2. 功能概述

基于检索文档和生成答案，为每句话/段落标注来源文档并生成引用标记。

算子接收上游生成的答案文本和候选文档列表，通过文本相似度（SequenceMatcher）将答案中的每一句话与候选文档进行匹配，为匹配到的句子插入引用标记（如 `[1]`、`[doc_001]` 或上标数字），最终输出带引用标注的答案、引用明细和去重后的参考文献列表。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| ------ | ---- | -------- | ------ | -------- | ---- |
| `answer` | string | 是 | 无 | - | 上游算子生成的答案文本 |
| `candidate_docs` | json array | 是 | 无 | - | 候选文档列表，结构与 answer_aggregator 保持一致 |
| `citation_format` | string | 否 | `bracket_number` | `bracket_number` / `bracket_id` / `superscript` | 引用标记的显示格式，见下方说明 |
| `similarity_threshold` | float | 否 | 0.55 | [0.0, 1.0] | 句子与文档内容的最低相似度，低于该值不生成引用 |
| `max_citations_per_sentence` | integer | 否 | 2 | [1, 5] | 每句话最多匹配几篇来源文档 |

`citation_format` 取值说明：

- `bracket_number`：方括号数字格式，如 `[1]`、`[2]`，按参考文献出现的先后顺序编号
- `bracket_id`：方括号文档ID格式，如 `[doc_001]`，直接使用文档的 `doc_id` 作为标记
- `superscript`：上标数字格式，如 ¹、²，仅支持 1-9，超过 9 时回退为方括号数字格式

`candidate_docs` 结构如下：

```json
{
  "retriever_from": "index_name",
  "content_no": "cn-3-1",
  "content": "文档片段内容",
  "score": 0.95,
  "metadata": {
    "doc_id": "doc_001",
    "name": "文档名称.pdf",
    "corpus": "文档片段带上下文的内容"
  }
}
```

输入参数示例：

```json
{
  "answer": "员工每年享有5天带薪年假。年假不可跨年度累计。",
  "candidate_docs": [
    {
      "content_no": "cn-3-1",
      "content": "员工每年享有5天带薪年假，用于休息和调养。",
      "score": 0.95,
      "metadata": {
        "doc_id": "doc_001",
        "name": "员工手册2024.pdf"
      }
    },
    {
      "content_no": "cn-5-2",
      "content": "年假不可跨年度累计，需在当年内休完。",
      "score": 0.88,
      "metadata": {
        "doc_id": "doc_002",
        "name": "考勤管理制度.pdf"
      }
    }
  ],
  "citation_format": "bracket_number",
  "similarity_threshold": 0.55,
  "max_citations_per_sentence": 2
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `annotated_answer` | string | 插入了引用标记后的最终答案文本 |
| `citations` | array | 细粒度引用明细（含位置信息） |
| `references` | array | 去重后的参考文献列表 |

输出参数示例：

```json
{
  "annotated_answer": "员工每年享有5天带薪年假[1]。年假不可跨年度累计[2]。",
  "citations": [
    {
      "citation_index": 1,
      "doc_id": "doc_001",
      "content_no": "cn-3-1",
      "source_name": "员工手册2024.pdf",
      "matched_snippet": "员工每年享有5天带薪年假，用于休息和调养。",
      "score": 0.92,
      "matched_positions": {
        "answer_start": 0,
        "answer_end": 12
      }
    },
    {
      "citation_index": 2,
      "doc_id": "doc_002",
      "content_no": "cn-5-2",
      "source_name": "考勤管理制度.pdf",
      "matched_snippet": "年假不可跨年度累计，需在当年内休完。",
      "score": 0.89,
      "matched_positions": {
        "answer_start": 14,
        "answer_end": 24
      }
    }
  ],
  "references": [
    {
      "index": 1,
      "doc_id": "doc_001",
      "name": "员工手册2024.pdf",
      "content_no": "cn-3-1",
      "score": 0.95
    },
    {
      "index": 2,
      "doc_id": "doc_002",
      "name": "考勤管理制度.pdf",
      "content_no": "cn-5-2",
      "score": 0.88
    }
  ]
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
        "answer": "员工每年享有5天带薪年假。年假不可跨年度累计。",
        "candidate_docs": [
            {
                "content_no": "cn-3-1",
                "content": "员工每年享有5天带薪年假，用于休息和调养。",
                "score": 0.95,
                "metadata": {
                    "doc_id": "doc_001",
                    "name": "员工手册2024.pdf",
                },
            },
            {
                "content_no": "cn-5-2",
                "content": "年假不可跨年度累计，需在当年内休完。",
                "score": 0.88,
                "metadata": {
                    "doc_id": "doc_002",
                    "name": "考勤管理制度.pdf",
                },
            },
        ],
        "citation_format": "bracket_number",
    }

    out = znwd_operators.run("citation_generator_1_0_0", demo_input)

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

1. 对 `answer` 按句号、感叹号、问号、换行符切分为句子列表
2. 对每个句子，使用 SequenceMatcher 计算与所有候选文档的文本相似度
3. 若相似度 >= `similarity_threshold`，视为有效匹配，按相似度降序取前 `max_citations_per_sentence` 篇
4. 为每个匹配文档分配引用序号（首次出现时创建参考文献条目）
5. 根据 `citation_format` 在句子末尾插入引用标记：
   - `bracket_number`：`[1]` 格式
   - `bracket_id`：`[doc_001]` 格式
   - `superscript`：上标数字格式（1-9 支持，超过 9 fallback 为方括号数字）
6. 回填每个引用在答案文本中的字符位置信息
