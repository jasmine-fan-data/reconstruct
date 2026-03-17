# knowledge_generator_1_0_0

## 功能说明

该算子通过“生产环境切分逻辑 + LLM 处理”的方式，将原始文本加工为包含知识片段与上下文背景的结构化结果。

- `简单切分`：直接输出基于生产切分逻辑生成的知识片段
- `摘要总结`：先按生产规则切出 `corpus`，再对每个 `corpus` 调用 LLM 生成摘要
- `事实提取`：先按生产规则切出 `content`，再对每个 `content` 调用 LLM 抽取事实
- 支持通过算子入参 `max_corpus_size`、`max_content_size` 控制切分粒度
- 算子入参 `file_name`，不传时默认使用 `未命名文件`

## 目录结构

```text
knowledge_generator_1_0_0/
├── main.py         # 算子入口，负责参数校验、异常处理、统一返回
├── core.py         # 策略编排与知识项生成主流程
├── text_cutter.py  # 复用生产切分规则的文本切分适配层
├── llm_request.py  # 大模型请求封装，默认重试 3 
├── prompts.py      # 中文提示词模板
├── response.py     # 响应结构、错误码、异常定义
├── log.py          # 日志配置
├── operator.yml    # 算子定义文件
└── README.md
```

## 输入参数

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `raw_text` | string | 是 | 原始输入文本，不能为空 |
| `file_name` | string | 否 | 文件名，用于生成切分前缀与 `content_no`，默认 `未命名文件` |
| `extract_strategy` | string | 是 | `简单切分` / `摘要总结` / `事实提取` |
| `max_corpus_size` | integer | 是 | 一级切分大小上限 |
| `max_content_size` | integer | 是 | 二级切分大小上限，且不能大于 `max_corpus_size` |
| `llm_service` | object | 按策略必填 | `摘要总结`、`事实提取` 时必填；`简单切分` 时可省略 |
| `custom_prompt` | string | 否 | 自定义中文 system prompt，传入后覆盖默认提示词 |
| `deduplicate` | boolean | 否 | 是否按 `content` 去重，默认 `true` |

### 输入示例

```json
{
  "raw_text": "第一章 总则\n本制度用于规范知识点加工流程。\n\n第一条 适用范围\n本制度适用于制度检索与政策解读场景。",
  "file_name": "知识加工制度.docx",
  "extract_strategy": "事实提取",
  "max_corpus_size": 500,
  "max_content_size": 120,
  "custom_prompt": "",
  "deduplicate": true,
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  }
}
```

## 输出参数

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `knowledge_items` | array | 生成的知识片段列表 |
| `knowledge_items[].content` | string | 知识片段内容 |
| `knowledge_items[].corpus` | string | 对应的一级背景文本 |
| `knowledge_items[].gen_policy` | string | 生成策略，值为 `简单切分` / `摘要总结` / `事实提取` |

### 输出示例

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "knowledge_items": [
      {
        "content": "知识加工制度.docx|第一章总则|本制度用于规范知识点加工流程。",
        "corpus": "知识加工制度.docx|第一章总则|本制度用于规范知识点加工流程。",
        "gen_policy": "简单切分"
      }
    ]
  }
}
```

## 切分逻辑说明

切分过程分两层：

1. `corpus` 层切分
   - 优先按附件、章、节、条、中文编号、数字编号等结构化标题切分
   - 当文本已经小于 `max_corpus_size`，且当前分隔符不再是“章/节/条”这类主层级标题时，允许提前停止
   - 当规则分隔符耗尽后仍然超长，会继续尝试更细分隔符；还不够时退化为均等切分

2. `content` 层切分
   - 在 `corpus` 基础上继续按更细的编号、换行、句号切分
   - 同样保留文件名和标题前缀，便于后续知识点溯源

## 本地运行

```bash
uv run python operators_mock/knowledge_generator_1_0_0/main.py
```
