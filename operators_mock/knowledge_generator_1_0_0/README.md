# knowledge_generator_1_0_0 — 知识点提取与加工算子

## 功能说明

该算子通过**递归切分**与 **LLM 处理**相结合的方式，将原始文本转化为包含“知识片段（Content）”与“上下文背景（Corpus）”的结构化数据。

### 实现逻辑流程

1. **Corpus 提取**：首先根据 `max_corpus_size` 对原始文本进行递归切分，生成多个 `corpus` 片段。
2. **分策略处理**：
* **摘要总结**：直接调用大模型，基于每个 `corpus` 生成摘要，生成的摘要作为 `content`。
* **简单切分**：对 `corpus` 进行二次递归切分（依据 `max_content_size`），直接将切分后的子片段作为 `content`。
* **事实提取**：对 `corpus` 进行二次递归切分得到子片段，再由大模型基于子片段提取核心事实作为 `content`。



---

---

## 目录结构

```text
knowledge_generator_1_0_0/
├── main.py         # 算子入口，实现递归切分逻辑与 LLM 调度
├── core.py         # 核心函数：recursive_split() 与 LLM Prompt 管理
├── operator.yml    # 算子定义文件
├── response.py     # 统一响应结构
├── recursive_cut.py   #递归切分实现逻辑
├── llm_request.py   #大模型访问封装
├── regex_config.py  #递归切分词表
├── prompts.py  #大模型提示词
└── README.md

```

## 算子输入输出

### 输入参数

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `raw_text` | string | 是 | 原始输入文本 |
| `extract_strategy` | string | 是 | 枚举：`简单切分` / `摘要总结` / `事实提取` |
| `max_corpus_size` | int | 是 | Corpus（上下文背景）的最大字符长度上限 |
| `max_content_size` | int | 是 | Content（知识点/搜索块）的最大字符长度上限 |
| `llm_service` | object | 是 | 算子引用的大模型服务，使用问答组件平台通用的大模型配置方式 |

### 输入示例
```json
{
    "raw_text": "算子是 AI 评估平台的核心执行单元。在设计上，我们采用了原子化原则，确保每个算子只负责一个独立的功能。例如，unit_normalizer 负责单位换算，而 knowledge_generator 负责知识切分。这种设计极大地提高了系统的可维护性和扩展性，允许开发者像搭积木一样组合不同的评估流程。",
    "extract_strategy": "事实提取",
    "max_corpus_size": 500,
    "max_content_size": 100,
    "llm_service": {
        "base_url": "https://api.xxx.com/v1",
        "api_key": "sk-xxxx",
        "model_name": "qwen2.5-7b"
    }
}
```


### 输出结果

```python
{
    "code": 200,
    "msg": "执行成功",
    "data": {
        "knowledge_items": [
            {
                "content": "算子是 AI 评估平台的核心执行单元，遵循原子化设计原则。",
                "corpus": "算子是 AI 评估平台的核心执行单元。在设计上，我们采用了原子化原则，确保每个算子只负责一个独立的功能。例如，unit_normalizer 负责单位换算，而 knowledge_generator 负责知识切分。",
                "gen_policy": "事实提取"
            },
            {
                "content": "平台的原子化算子设计允许开发者通过组合方式构建评估流程，具有高扩展性。",
                "corpus": "这种设计极大地提高了系统的可维护性和扩展性，允许开发者像搭积木一样组合不同的评估流程。",
                "gen_policy": "事实提取"
            }
        ]
    }
}

```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `code` | int | 200 为成功，500 为切分或 LLM 调用失败 |
| `data.knowledge_items[].content` | string | 最终生成的知识片段（切分块、摘要或事实） |
| `data.knowledge_items[].corpus` | string | 对应的上下文背景文本 |
| `data.knowledge_items[].gen_policy` | string | 本次生成所采用的策略 |

---

## 使用示例

### 1. 摘要总结模式

*输入*：{`max_corpus_size=1000`, `extract_strategy="摘要总结"`}
*逻辑*：文本先切成 1000 字的块，每块由 LLM 出一份摘要。

### 2. 事实提取模式

*输入*：{`max_corpus_size=1000`, `max_content_size=200`, `extract_strategy="事实提取"`}
*逻辑*：先切 1000 字背景，在背景内切出 200 字子块，LLM 从子块提取事实。

### 3. 简单切分模式

*输入*：`max_corpus_size=1000`, `max_content_size=500`, `extract_strategy="简单切分"`
*逻辑*：先切 1000 字背景，在背景内直接切出 500 字子块作为 Content。

---

## 注意事项

* **递归切分算法**：建议在 `core.py` 中使用 `LangChain` 的 `RecursiveCharacterTextSplitter` 类似逻辑，尽量模拟知识加工流程中的切分逻辑，优先按段落、句号切分，保证语义完整性。
* **配置优先级**：当 `extract_strategy` 为 `摘要总结` 时，`max_content_size` 主要用于约束给大模型的上下文大小，而非大模型最终输出结果大小。
* **性能消耗**：事实提取和摘要总结涉及大量 LLM 调用，在向导式 UI 中建议增加“任务预估时间”或异步处理。

