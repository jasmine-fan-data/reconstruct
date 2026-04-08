# data_merger_1_0_0 -- 数据合并算子

## 功能说明

对多路数据源进行字段映射和合并处理。支持接收来自多个上游算子（如 generic_knowledge_retriever 的多表检索结果）的对象数组数据，对每路数据独立执行字段映射以统一 schema，然后按指定策略合并、去重、排序，输出统一格式的结果。

**核心能力：**

1. **Per-Source 字段映射**：每路数据源可配置独立的字段映射规则，将不同表结构的数据映射为统一的目标字段
2. **对象数组兼容**：输入和输出都使用固定字段的 `Array<Object>`，符合五期算子规范
3. **多种合并策略**：支持 concat（拼接）、union（并集去重）、intersect（交集）三种合并方式
4. **灵活去重**：按指定字段去重，支持保留策略（保留第一个/最后一个/分值最高的）
5. **排序支持**：按指定字段排序（升序/降序），支持数值和字符串排序
6. **数据透传**：保留 `source_id`、`id`、`relevance` 等来源信息，便于下游追溯数据来源
7. **部分失败容错**：某路数据源为空或解析失败时不影响其他数据源的处理

## 设计背景

典型使用场景为 `generic_knowledge_retriever -> data_merger -> doc_reranker` 流水线：

1. 两个 `generic_knowledge_retriever` 算子分别查询不同的向量表，各返回 `raw_results` 对象数组
2. 两张表的字段结构不同（如表 A 有 `doc_title`/`content`/`score`，表 B 有 `name`/`body`/`rank`）
3. `data_merger` 对两路数据分别进行字段映射，统一为相同的目标字段（如 `title`/`text`/`relevance_score`）
4. 合并后输出统一格式的对象数组，供下游继续解析 `raw` 或进入后续处理

将字段映射内置到合并算子中，避免单独的 `data_mapper` 算子，减少编排节点和重复的 JSON 解析/序列化开销。

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `data_sources` | array[object] | 是 | 无 | - | 数据源列表，每项包含一路数据及其映射规则 | 上游传入 + 本轮配置 |
| `merge_strategy` | string | 否 | `concat` | `concat` / `union` / `intersect` | 合并策略 | 本轮配置 |
| `dedup_enabled` | boolean | 否 | `false` | - | 是否启用去重 | 本轮配置 |
| `dedup_rules` | array[object] | 否 | `[]` | - | 去重依据字段列表，多个字段时联合去重 | 本轮配置 |
| `dedup_keep` | string | 否 | `first` | `first` / `last` / `highest_score` | 去重时保留哪条记录 | 本轮配置 |
| `score_field` | string | 否 | 无 | - | 分值字段名，用于 `dedup_keep=highest_score` 和排序 | 本轮配置 |
| `sort_by` | string | 否 | 无 | - | 排序字段名，为空则不排序 | 本轮配置 |
| `sort_order` | string | 否 | `desc` | `asc` / `desc` | 排序方向 | 本轮配置 |
| `max_results` | integer | 否 | 0 | >=0 | 最终输出的最大记录数，0 表示不限制 | 本轮配置 |

### 子参数说明

#### `data_sources` 中每项的结构

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `source_id` | string | 是 | - | 数据源唯一标识，用于溯源和日志记录 |
| `records` | array[object] | 是 | - | 数据内容，每项包含 `id`、`relevance`、`raw` |
| `field_mappings` | array[object] | 否 | `[]` | 字段映射规则列表，每项定义一个源字段到目标字段的映射 |
| `extra_fields` | array[object] | 否 | `[]` | 附加字段列表，合并时为该来源的每条记录添加固定字段 |

#### `records` 中每项的结构

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `id` | string | 否 | 空字符串 | 原始记录唯一标识。来自不同数据源时不要求可比，仅作透传 |
| `relevance` | float | 否 | 0 | 原始记录相关度。来自不同数据源时不要求可比，仅作透传 |
| `raw` | string | 是 | - | 原始记录的 JSON 字符串。算子会先解析该字段，再执行字段映射与补充 |

#### `field_mappings` 中每项的结构

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `source_field` | string | 是 | - | 原始字段名 |
| `target_field` | string | 是 | - | 映射后的目标字段名 |

字段映射支持以下能力：

1. **简单重命名**：将 `doc_title` 重命名为 `title`
2. **多字段映射**：多个源字段可映射到不同的目标字段
3. **未映射字段处理**：未出现在 `field_mappings` 中的字段默认保留原名

```json
{
  "field_mappings": [
    {
      "source_field": "doc_title",
      "target_field": "title"
    },
    {
      "source_field": "content",
      "target_field": "text"
    },
    {
      "source_field": "score",
      "target_field": "relevance_score"
    },
    {
      "source_field": "content_no",
      "target_field": "doc_id"
    }
  ]
}
```

#### `extra_fields` 中每项的结构

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `field_name` | string | 是 | - | 需要补充的字段名 |
| `field_value` | string | 是 | - | 需要补充的字段值 |

#### `dedup_rules` 中每项的结构

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `field_name` | string | 是 | - | 去重依据的字段名。字段名基于映射完成后的结果对象 |

#### 合并策略说明

| 策略 | 说明 |
| --- | --- |
| `concat` | 简单拼接：将所有数据源的记录按顺序合并，不做去重（除非单独启用 `dedup_enabled`） |
| `union` | 并集：合并所有记录，按 `dedup_rules` 自动去重（隐含启用去重） |
| `intersect` | 交集：仅保留在所有数据源中都出现的记录（按 `dedup_rules` 匹配） |

## 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `merged_data` | array[object] | 合并后的数据列表，每项包含 `source_id`、`id`、`relevance`、`raw` |
| `total_count` | integer | 合并后的总记录数 |
| `source_stats` | array[object] | 各数据源的统计信息 |
| `dedup_removed` | integer | 去重移除的记录数 |

### `merged_data` 中每项的结构

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `source_id` | string | 数据来源标识 |
| `id` | string | 原始记录唯一标识，直接透传 |
| `relevance` | float | 原始记录相关度，直接透传 |
| `raw` | string | 映射、补充字段后的 JSON 字符串 |

### `source_stats` 中每项的结构

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `source_id` | string | 数据源标识 |
| `input_count` | integer | 该数据源的原始记录数 |
| `output_count` | integer | 该数据源在最终结果中的记录数 |
| `parse_errors` | integer | `raw` 解析失败的记录数 |

## 处理逻辑

1. **参数校验**：验证 `data_sources` 非空，每项包含 `source_id` 和 `records`
2. **逐源处理**：对每个数据源：
   a. 解析 `records[].raw` 中的 JSON 字符串为对象列表，解析失败的记录跳过并计数
   b. 应用 `field_mappings` 进行字段重命名
   c. 应用 `extra_fields` 添加附加字段
   d. 将处理后的对象重新序列化为 `raw`，并保留原始 `source_id`、`id`、`relevance`
3. **合并**：按 `merge_strategy` 合并所有数据源的记录
   - `concat`：直接拼接
   - `union`：拼接后按 `dedup_rules` 去重
   - `intersect`：取各数据源的交集
4. **去重**（若 `dedup_enabled=true` 或 `merge_strategy=union`）：
   - 按 `dedup_rules` 指定的字段，从解析后的 `raw` 中计算每条记录的去重 key
   - 按 `dedup_keep` 策略保留记录
5. **排序**：若 `sort_by` 非空，按解析后的 `raw` 中指定字段和方向排序
6. **截断**：若 `max_results > 0`，截取前 N 条记录

## 输入示例

```json
{
  "data_sources": [
    {
      "source_id": "knowledge_base_qa",
      "records": [
        {
          "id": "doc_001",
          "relevance": 0.92,
          "raw": "{\"doc_title\": \"信用卡申请流程\", \"content\": \"信用卡申请需要提交身份证、收入证明等材料...\", \"score\": 0.92, \"content_no\": \"doc_001\"}"
        },
        {
          "id": "doc_002",
          "relevance": 0.85,
          "raw": "{\"doc_title\": \"信用卡额度调整\", \"content\": \"信用卡额度可通过手机银行申请调整...\", \"score\": 0.85, \"content_no\": \"doc_002\"}"
        }
      ],
      "field_mappings": [
        {
          "source_field": "doc_title",
          "target_field": "title"
        },
        {
          "source_field": "content",
          "target_field": "text"
        },
        {
          "source_field": "score",
          "target_field": "relevance_score"
        },
        {
          "source_field": "content_no",
          "target_field": "doc_id"
        }
      ],
      "extra_fields": [
        {
          "field_name": "source_table",
          "field_value": "knowledge_base_qa"
        }
      ]
    },
    {
      "source_id": "faq_index",
      "records": [
        {
          "id": "faq_101",
          "relevance": 0.88,
          "raw": "{\"question\": \"如何申请信用卡？\", \"answer\": \"您可以通过手机银行、网银或柜台申请信用卡...\", \"rank\": 0.88, \"faq_id\": \"faq_101\"}"
        },
        {
          "id": "faq_102",
          "relevance": 0.82,
          "raw": "{\"question\": \"信用卡额度怎么提升？\", \"answer\": \"信用卡额度提升可通过以下方式...\", \"rank\": 0.82, \"faq_id\": \"faq_102\"}"
        }
      ],
      "field_mappings": [
        {
          "source_field": "question",
          "target_field": "title"
        },
        {
          "source_field": "answer",
          "target_field": "text"
        },
        {
          "source_field": "rank",
          "target_field": "relevance_score"
        },
        {
          "source_field": "faq_id",
          "target_field": "doc_id"
        }
      ],
      "extra_fields": [
        {
          "field_name": "source_table",
          "field_value": "faq_index"
        }
      ]
    }
  ],
  "merge_strategy": "concat",
  "dedup_enabled": true,
  "dedup_rules": [
    {
      "field_name": "title"
    }
  ],
  "dedup_keep": "highest_score",
  "score_field": "relevance_score",
  "sort_by": "relevance_score",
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
    "merged_data": [
      {
        "source_id": "knowledge_base_qa",
        "id": "doc_001",
        "relevance": 0.92,
        "raw": "{\"title\": \"信用卡申请流程\", \"text\": \"信用卡申请需要提交身份证、收入证明等材料...\", \"relevance_score\": 0.92, \"doc_id\": \"doc_001\", \"source_table\": \"knowledge_base_qa\"}"
      },
      {
        "source_id": "faq_index",
        "id": "faq_101",
        "relevance": 0.88,
        "raw": "{\"title\": \"如何申请信用卡？\", \"text\": \"您可以通过手机银行、网银或柜台申请信用卡...\", \"relevance_score\": 0.88, \"doc_id\": \"faq_101\", \"source_table\": \"faq_index\"}"
      },
      {
        "source_id": "knowledge_base_qa",
        "id": "doc_002",
        "relevance": 0.85,
        "raw": "{\"title\": \"信用卡额度调整\", \"text\": \"信用卡额度可通过手机银行申请调整...\", \"relevance_score\": 0.85, \"doc_id\": \"doc_002\", \"source_table\": \"knowledge_base_qa\"}"
      },
      {
        "source_id": "faq_index",
        "id": "faq_102",
        "relevance": 0.82,
        "raw": "{\"title\": \"信用卡额度怎么提升？\", \"text\": \"信用卡额度提升可通过以下方式...\", \"relevance_score\": 0.82, \"doc_id\": \"faq_102\", \"source_table\": \"faq_index\"}"
      }
    ],
    "total_count": 4,
    "source_stats": [
      {
        "source_id": "knowledge_base_qa",
        "input_count": 2,
        "output_count": 2,
        "parse_errors": 0
      },
      {
        "source_id": "faq_index",
        "input_count": 2,
        "output_count": 2,
        "parse_errors": 0
      }
    ],
    "dedup_removed": 0
  }
}
```

## 典型编排流水线

### 场景：多表检索合并后重排序

```text
generic_knowledge_retriever (表A: knowledge_base_qa)  ──┐
                                                         ├──> data_merger ──> doc_reranker
generic_knowledge_retriever (表B: faq_index)           ──┘
```

在此场景中：
- 两个 `generic_knowledge_retriever` 算子并行查询不同的表，各自返回 `retrieval_results[].raw_results[]`
- `data_merger` 对两路结果分别做字段映射，统一为 `title` / `text` / `relevance_score` / `doc_id` 等公共字段
- 合并并按 `relevance_score` 降序排序后，下游可继续解析 `merged_data[].raw` 进入精排或后续处理

### 场景：同表多策略合并

```text
generic_knowledge_retriever (向量检索)   ──┐
                                           ├──> data_merger (union 去重) ──> data_filter
generic_knowledge_retriever (全文检索)   ──┘
```

在此场景中：
- 同一张表的向量检索和全文检索结果，字段结构相同（无需映射），但可能有重复文档
- 使用 `union` 策略按 `doc_id` 去重，`dedup_keep=highest_score` 保留高分记录

## 错误处理

| 错误场景 | 处理策略 | 返回码 |
| --- | --- | --- |
| `data_sources` 为空或无有效数据源 | 返回参数错误 | 400 |
| 某数据源的 `records[].raw` 全部解析失败 | 跳过该数据源，在 `source_stats` 中记录错误数 | 206（部分成功） |
| 所有数据源的数据均为空或解析失败 | 返回空结果 | 200（空数据也是合法结果） |
| `intersect` 策略下无交集 | 返回空结果 | 200 |
| `dedup_rules` 指定的字段在映射后数据中不存在 | 记录警告日志，该记录不参与去重 | 200 |

## 使用场景

1. **多表检索合并**：多个知识库的检索结果统一 schema 后合并，传入 reranker 精排
2. **多策略检索合并**：同表的向量检索和全文检索结果去重合并
3. **多源数据整合**：来自不同 API 或数据库的结构化数据进行统一字段后合并分析

## 目录结构（计划）

```text
data_merger_1_0_0/
├── main.py         # 算子入口，参数校验与异常处理
├── core.py         # 数据解析、字段映射、合并、去重、排序核心逻辑
├── response.py     # 响应结构与错误码
├── log.py          # 日志配置
├── operator.yml    # 算子定义文件
└── README.md
```
