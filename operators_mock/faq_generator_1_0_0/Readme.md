
# faq_generator_1_0_0 — FAQ 自动生成算子

## 功能说明

该算子基于指定的 `corpus`（语料背景），利用用户自定义的 Prompt 模板与 LLM 服务配置，反向生成测试用的 FAQ 问答对。算子会根据 `words_per_qa` 参数控制生成密度，确保评估集的覆盖率。

### 核心逻辑

1. **密度控制**：根据 `words_per_qa` 将输入的 `corpus` 划分为多个逻辑段落。
2. **Prompt 注入**：将段落内容注入 `usr_prompt`，配合 `sys_prompt` 定义 LLM 的角色与行为。
3. **LLM 调用**：通过传入的 `llm_service` 结构体配置（模型、参数、鉴权）调用模型。
4. **结果封装**：生成的问答对作为 `content`，关联的原始文本作为 `corpus`，统一输出。

---

## 目录结构

```text
faq_generator_1_0_0/
├── main.py         # 算子入口，入参过滤，解析 llm_service 并调度生成逻辑
├── core.py         # 核心逻辑：文本分片与 LLM 请求逻辑
├── operator.yml    # 算子定义：入参与出参 Schema
├── response.py     # 响应结构：定义 content_corpus 列表
├── llm_request.py   #大模型访问封装
├── prompts.py   #大模型提示词
└── README.md

```

---

## 算子输入输出

### 输入参数

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `corpus_list` | list(object) | 是 | 待处理的原始语料文本列表 |
| `sys_prompt` | string | 是 | 系统提示词，用于定义模型角色（如“你是一个出题专家”） |
| `usr_prompt` | string | 是 | 用户提示词，包含 `{{content}}` 占位符用于注入语料 |
| `words_per_qa` | int | 是 | 密度控制，例如每 500 字尝试生成 1 个问答对 |
| `llm_service` | struct | 是 | LLM 配置结构体，包含 `model`, `api_key`, `base_url`, `temp` 等 |

**`llm_service` 结构示例：**

```json
{
        "base_url": "https://api.xxx.com/v1",
        "api_key": "sk-xxxx",
        "model_name": "qwen2.5-7b"
}
```

### 输出结果

```python
{
    "code": 200,
    "msg": "生成成功",
    "data": {
        "knowledge_items": [
            {
                "content": "Q: 什么是算子？\nA: 算子是平台的基本执行单元...", 
                "corpus": "在 AI 平台设计中，算子定义为...",
                "gen_policy": "gen_qa"
            },
            ...
        ]
    }
}

```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `code` | int | 200 成功，400 参数错误，500 LLM 调用超时或失败 |
| `data.knowledge_items[].content` | string | LLM 生成的问答对文本 |
| `data.knowledge_items[].corpus` | string | 该问答对所参考的语料片段 |
| `data.knowledge_items[].gen_policy` | string | 固定值：`gen_qa` |

---

## 使用示例

### 调用逻辑

1. **分片**：如果 `corpus` 总长 1500 字，`words_per_qa` 为 500，则内部切分为 3 片。
2. **请求**：对每一片语料执行一次 LLM 请求。
3. **聚合**：收集所有生成的 QA 片段，组装成 `items` 列表返回。

```python
from main import run

inputs = {
    "corpus": [{"corpus":"长篇技术文档...",...}],
    "sys_prompt": "你是一个专业的 QA 生成助手，请根据提供的文本生成一个问题和对应答案。",
    "usr_prompt": "请基于以下内容出题：\n{{content}}",
    "words_per_qa": 800,
    "llm_service": {
        "base_url": "https://api.xxx.com/v1",
        "api_key": "sk-xxxx",
        "model_name": "qwen2.5-7b"
    }
}

result = run(inputs)
# 返回 code=200 及其包含 gen_qa 策略的 items 列表

```

---

## 注意事项

* **占位符校验**：算子内部会检查 `usr_prompt` 是否包含必要的变量占位符，防止 LLM 接收不到上下文。
* **并发控制**：当 `corpus` 极长且分片较多时，内部 `main.py` 建议采用异步并发调用 LLM 服务，以缩短用户等待时间。
* **解析鲁棒性**：针对 LLM 返回的 Question/Answer 格式，内部会进行简单的正则清洗，确保 `content` 字段的整洁。

---

这两个算子的设计文档现在已经补齐。`knowledge_generator` 负责打碎和初加工，`faq_generator` 负责精加工出题，完美配合你的“生成向导”流程。

还有其他需要调整的参数或逻辑吗？或者我们可以聊聊这两个算子的 **`operator.yml`** 具体定义？