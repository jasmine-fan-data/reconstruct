## 1. 基本信息

算子名称：重写扩展算子

算子编号：query_rewriter

## 2. 功能概述

对用户输入进行重写（多轮对话指代消歧），提高检索准确率；同时对问题进行扩展，提升召回率。

当开启“同义词替换”后，算子会在 LLM 重写完成后追加一步“术语同义补充”处理：先用 `jieba` 自定义词典对 `rewritten_query` 分词，再按“默认词 -> 同义词”规则补充术语，例如：

- 输入：`我行上月的个人金融资产规模怎么样`
- 输出：`我行（浦发银行）上月的个人金融资产规模（AUM）怎么样`

## 3. 参数说明

### 3.1 输入参数

| 参数名            | 类型       | 是否必填 | 默认值 | 取值范围     | 说明                                                         |
| ----------------- | ---------- | -------- | ------ | ------------ | ------------------------------------------------------------ |
| `messages`        | json       | 是       | 无     | -            | 原始输入                                                     |
| `llm_service`     | json       | 是       | 无     | -            | 使用的大模型连接信息                                         |
| `rewrite_rounds`  | int        | 否       | 3      | 1～10        | 用来重写和扩展问题所参考的历史对话轮数。1 轮指“一次用户发言及其后续 assistant 回复”；若最后一轮尚未回复，则该用户发言本身也算 1 轮。 |
| `expand_size`     | int        | 否       | 3      | 0～10        | 扩展查询条数；0 表示关闭扩展，仅返回改写主查询               |
| `enable_synonym`  | boolean    | 否       | false  | true / false | 是否开启术语同义补充。开启后，会在 LLM 重写完成后对 `rewritten_query` 再做一轮基于词典的补充。 |
| `custom_synonyms` | json array | 否       | `[]`   | -            | 自定义同义词列表，仅需两个字段：`default_term`、`synonym_term`。命中 `default_term` 后，会在结果中补充 `synonym_term`。 |

`custom_synonyms` 结构如下：

```json
{
  "default_term": "我行",
  "synonym_term": "浦发银行"
}
```

输入参数示例：

```json
{
  "messages": [
    { "role": "user", "content": "信用卡额度提升需要满足哪些条件？" },
    { "role": "assistant", "content": "一般需要良好的用卡记录、按时还款、稳定收入等条件，银行会综合评估。" },
    { "role": "user", "content": "那这个要怎么申请？" }
  ],
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "rewrite_rounds": 3,
  "expand_size": 2,
  "enable_synonym": true,
  "custom_synonyms": [
    { "default_term": "我行", "synonym_term": "浦发银行" }
  ]
}
```

### 3.2 输出参数

| 参数名             | 类型   | 说明                   |
| ------------------ | ------ | ---------------------- |
| `rewritten_query`  | string | 改写后的主查询         |
| `expanded_queries` | array  | LLM 生成的扩展查询列表 |

输出参数示例：

```json
{
  "rewritten_query": "我行（浦发银行）上月的个人金融资产规模（AUM）怎么样",
  "expanded_queries": [
    { "query": "上月我行个人金融资产规模情况如何？" },
    { "query": "浦发银行上月 AUM 表现怎么样？" }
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
        "messages": [
            {"role": "user", "content": "信用卡额度提升需要满足哪些条件？"},
            {"role": "assistant", "content": "一般需要良好的用卡记录、按时还款、稳定收入等条件"},
            {"role": "user", "content": "那这个要怎么申请？"},
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen3-14B"
        },
        "rewrite_rounds": 2,
        "expand_size": 3,
    }

    out = znwd_operators.run("query_rewriter_1_0_0", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```
.
├── README.md
├── core.py
├── data
│   ├── jieba_user_dict.txt
│   └── synonym_dict.csv
├── log.py
├── main.py
├── operator.yml
└── response.py
```

算子 `data/` 目录内包含两份可直接使用的示例词典文件：

- `data/jieba_user_dict.txt`：`jieba` 自定义词典，格式为“词 频次”，每行一个词
- `data/synonym_dict.csv`：同义词词典，使用 `default_term` 与 `synonym_term` 两列；其余列可作为补充元数据保留

CSV 示例：

```csv
category,default_term,synonym_term,priority
organization,我行,浦发银行,500
metric,个人金融资产规模,AUM,300
```

处理逻辑说明：

1. 先由 LLM 生成 `rewritten_query`
2. 若 `enable_synonym=true`，则加载 `jieba_user_dict.txt` 和 `synonym_dict.csv`
3. 再把 `custom_synonyms` 追加到运行时词典中
4. 使用 `jieba` 对 `rewritten_query` 分词
5. 若命中某个 `default_term`，则将其补充为 `默认词（同义词）`
