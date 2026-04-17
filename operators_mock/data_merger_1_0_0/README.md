# data_merger_1_0_0 -- 数据合并算子

## 功能说明

对多路检索结果执行字段提取、合并、去重、排序和截断。输入直接接收上游 `generic_knowledge_retriever` 的 `retrieval_results`，输出为可直接传给下游 `doc_reranker` 的 `candidate_docs`。

**核心能力：**

1. 直接接收 `retrieval_results`，不需要额外格式转换
2. `field_mappings` 按 `index_name` 分组声明，配置更接近实际使用方式
3. 支持点号路径，例如 `meta.content`
4. 映射缺省时自动回退同名字段
5. 同名字段也不存在时，输出固定字段补空字符串
6. 支持 `concat`、`union`、`intersect` 三种合并策略
7. 支持按顶层字段或 `metadata` 子字段去重、排序
8. 返回结构只保留 `200`、`400`、`500`

## 设计背景

典型链路是：

```text
generic_knowledge_retriever -> data_merger -> doc_reranker
```

不同索引的 `raw` 字段结构可能不同。`data_merger` 通过 `field_mappings` 把这些异构字段整理成统一输出：

- `candidate_docs[].content_no`
- `candidate_docs[].content`
- `candidate_docs[].metadata.doc_id`
- `candidate_docs[].metadata.name`
- `candidate_docs[].metadata.corpus`

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `retrieval_results` | array[object] | 是 | 无 | 上游 `generic_knowledge_retriever` 的检索结果 |
| `field_mappings` | array[object] | 否 | `[]` | 按索引声明的字段映射覆盖配置 |
| `merge_strategy` | string | 否 | `concat` | `concat` / `union` / `intersect` |
| `dedup_enabled` | boolean | 否 | `false` | `concat` 模式下是否额外去重 |
| `dedup_rules` | array[object] | 否 | `[]` | 去重依据字段 |
| `dedup_keep` | string | 否 | `first` | `first` / `last` / `highest_score` |
| `score_field` | string | 否 | `score` | `highest_score` 使用的分数字段 |
| `sort_by` | string | 否 | 空 | 排序字段 |
| `sort_order` | string | 否 | `desc` | `asc` / `desc` |
| `max_results` | integer | 否 | `0` | 最大返回数，0 表示不限制 |

### `retrieval_results` 中每项的结构

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `index_name` | string | 索引名称 |
| `retrieval_mode` | string | 检索模式 |
| `count` | integer | 结果数量 |
| `raw_results` | array[object] | 检索结果列表，每项包含 `id`、`relevance`、`raw` |
| `error` | object | 上游索引错误信息，非空则当前算子直接返回 500 |

### `field_mappings` 的结构

`field_mappings` 是可选覆盖配置。每一项对应一个索引，未声明的字段会回退读取同名字段；仍取不到时，输出空字符串。

| 字段名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `index_name` | string | 是 | 对应 `retrieval_results` 中的索引名，不能重复 |
| `content_no` | string | 否 | `candidate_docs.content_no` 的来源字段，可用点号路径 |
| `content` | string | 否 | `candidate_docs.content` 的来源字段，可用点号路径 |
| `doc_id` | string | 否 | `candidate_docs.metadata.doc_id` 的来源字段，可用点号路径 |
| `name` | string | 否 | `candidate_docs.metadata.name` 的来源字段，可用点号路径 |
| `corpus` | string | 否 | `candidate_docs.metadata.corpus` 的来源字段，可用点号路径 |

```json
{
  "field_mappings": [
    {
      "index_name": "knowledge_base_qa",
      "name": "doc_name"
    },
    {
      "index_name": "faq_index",
      "content_no": "faq_id",
      "content": "answer",
      "doc_id": "meta.doc_id",
      "name": "faq_name",
      "corpus": "meta.corpus"
    }
  ]
}
```

### 字段提取规则

对 `content_no`、`content`、`doc_id`、`name`、`corpus` 统一按以下顺序取值：

1. 当前索引存在显式映射时，按映射路径读取
2. 映射未配置或映射路径取不到时，回退读取同名字段
3. 同名字段也不存在时，输出空字符串

说明：

- 支持对象层级路径，例如 `meta.content`、`extra.doc.id`
- 不支持数组表达式，例如 `items[0].content`

### `dedup_rules` 中每项的结构

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `field_name` | string | 支持 `retriever_from`、`content_no`、`content`、`score`、`metadata.doc_id`、`metadata.name`、`metadata.corpus` |

### 合并策略说明

| 策略 | 说明 |
| --- | --- |
| `concat` | 直接拼接，只有在 `dedup_enabled=true` 时才额外去重 |
| `union` | 拼接后按 `dedup_rules` 去重 |
| `intersect` | 仅保留所有索引共同命中的记录 |

## 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `candidate_docs` | array[object] | 合并后的候选文档 |
| `total_count` | integer | 合并后的总记录数 |
| `source_stats` | array[object] | 各索引输入输出统计 |
| `dedup_removed` | integer | 去重移除的记录数 |

### `candidate_docs` 中每项的结构

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `retriever_from` | string | 检索来源 |
| `content_no` | string | 内容编号，取不到时为空字符串 |
| `content` | string | 片段内容，取不到时为空字符串 |
| `score` | float | 原始检索分数 |
| `metadata.doc_id` | string | 文档 ID，取不到时为空字符串 |
| `metadata.name` | string | 文档名称，取不到时为空字符串 |
| `metadata.corpus` | string | 文档上下文，取不到时为空字符串 |

## 处理逻辑

1. 校验 `retrieval_results` 非空且 `index_name` 不重复
2. 校验 `field_mappings` 为对象数组，且 `index_name` 不重复
3. 逐条解析 `raw_results[].raw`
4. 按“映射优先 -> 同名回退 -> 空字符串”提取字段
5. 构造 `candidate_docs`
6. 按 `merge_strategy` 合并
7. 按 `dedup_rules` 去重
8. 按 `sort_by` 排序
9. 按 `max_results` 截断

## 输入示例

```json
{
  "retrieval_results": [
    {
      "index_name": "knowledge_base_qa",
      "raw_results": [
        {
          "id": "chunk_001",
          "relevance": 0.92,
          "raw": "{\"content_no\":\"chunk_001\",\"content\":\"信用卡申请需要提交身份证...\",\"doc_id\":\"doc_001\",\"doc_name\":\"信用卡申请流程.pdf\",\"corpus\":\"信用卡申请需要提交身份证、收入证明等材料，审批通过后方可发卡。\"}"
        }
      ],
      "error": {}
    },
    {
      "index_name": "faq_index",
      "raw_results": [
        {
          "id": "faq_101",
          "relevance": 0.88,
          "raw": "{\"faq_id\":\"faq_101\",\"answer\":\"您可以通过手机银行申请信用卡...\",\"meta\":{\"doc_id\":\"faq_doc_101\",\"corpus\":\"您可以通过手机银行、网银或柜台申请信用卡。\"},\"faq_name\":\"信用卡 FAQ\"}"
        }
      ],
      "error": {}
    }
  ],
  "field_mappings": [
    {
      "index_name": "knowledge_base_qa",
      "name": "doc_name"
    },
    {
      "index_name": "faq_index",
      "content_no": "faq_id",
      "content": "answer",
      "doc_id": "meta.doc_id",
      "name": "faq_name",
      "corpus": "meta.corpus"
    }
  ],
  "merge_strategy": "concat",
  "sort_by": "score",
  "sort_order": "desc",
  "max_results": 10
}
```

## 输出示例

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "candidate_docs": [
      {
        "retriever_from": "knowledge_base_qa",
        "content_no": "chunk_001",
        "content": "信用卡申请需要提交身份证...",
        "score": 0.92,
        "metadata": {
          "doc_id": "doc_001",
          "name": "信用卡申请流程.pdf",
          "corpus": "信用卡申请需要提交身份证、收入证明等材料，审批通过后方可发卡。"
        }
      },
      {
        "retriever_from": "faq_index",
        "content_no": "faq_101",
        "content": "您可以通过手机银行申请信用卡...",
        "score": 0.88,
        "metadata": {
          "doc_id": "faq_doc_101",
          "name": "信用卡 FAQ",
          "corpus": "您可以通过手机银行、网银或柜台申请信用卡。"
        }
      }
    ],
    "total_count": 2,
    "source_stats": [
      {"index_name": "knowledge_base_qa", "input_count": 1, "output_count": 1, "parse_errors": 0},
      {"index_name": "faq_index", "input_count": 1, "output_count": 1, "parse_errors": 0}
    ],
    "dedup_removed": 0
  }
}
```

## 错误处理

| 错误场景 | 返回码 | 说明 |
| --- | --- | --- |
| `retrieval_results` 非法 | 400 | 参数错误 |
| `field_mappings` 不是对象数组、字段类型不对或 `index_name` 重复 | 400 | 参数错误 |
| 去重或排序字段非法 | 400 | 参数错误 |
| 某索引 `error` 非空 | 500 | 直接失败 |
| `raw` 解析失败 | 500 | 直接失败 |

## 目录结构

```text
data_merger_1_0_0/
  main.py
  core.py
  response.py
  log.py
  operator.yml
  README.md
```
