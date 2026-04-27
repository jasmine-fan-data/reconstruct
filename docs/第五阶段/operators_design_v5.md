## 目录

- [目录](#目录)
- [1. 整体概述](#1-整体概述)
  - [1.1 算子清单](#11-算子清单)
    - [1.1.1 知识问答类别](#111-知识问答类别)
    - [1.1.2 指标问答类别](#112-指标问答类别)
    - [1.1.3 多模态与分析类别](#113-多模态与分析类别)
    - [1.1.4 数据加工类别](#114-数据加工类别)
    - [1.1.5 文件解析与操作类别](#115-文件解析与操作类别)
  - [1.2 编排流程](#12-编排流程)
    - [1.2.1 知识问答流程](#121-知识问答流程)
    - [1.2.2 指标问答流程](#122-指标问答流程)
    - [1.2.3 完整问答流程](#123-完整问答流程)
  - [1.3 算子统一返回结构](#13-算子统一返回结构)
    - [1.3.1 返回结构格式](#131-返回结构格式)
    - [1.3.2 标准状态码](#132-标准状态码)
    - [1.3.3 返回的标准实现](#133-返回的标准实现)
    - [1.3.4 自定义错误代码](#134-自定义错误代码)
    - [1.3.5 异常处理要求](#135-异常处理要求)
- [2. 公共服务](#2-公共服务)
  - [2.1 模型服务](#21-模型服务)
    - [2.1.1 LLM服务](#211-llm服务)
    - [2.1.2 Embedding服务](#212-embedding服务)
    - [2.1.3 Rerank服务](#213-rerank服务)
  - [2.2 向量检索库](#22-向量检索库)
- [3. 算子定义](#3-算子定义)
  - [3.1 知识问答算子](#31-知识问答算子)
    - [3.1.1 重写扩展算子](#311-重写扩展算子)
    - [3.1.2 意图识别算子](#312-意图识别算子)
    - [3.1.3 FAQ 检索算子](#313-faq-检索算子)
    - [3.1.4 混合检索算子](#314-混合检索算子)
    - [3.1.5 重排序算子](#315-重排序算子)
    - [3.1.6 筛选过滤算子](#316-筛选过滤算子)
    - [3.1.7 答案聚合算子](#317-答案聚合算子)
  - [3.2 指标问答算子](#32-指标问答算子)
    - [3.2.1 实体抽取算子](#321-实体抽取算子)
    - [3.2.2 指标映射算子](#322-指标映射算子)
    - [3.2.3 函数调用算子](#323-函数调用算子)
    - [3.2.4 参数标准化算子](#324-参数标准化算子)
    - [3.2.5 查询调用算子](#325-查询调用算子)
    - [3.2.6 结果格式化算子](#326-结果格式化算子)
    - [3.2.7 勾稽关系查询算子](#327-勾稽关系查询算子)
  - [3.3 多模态与分析算子](#33-多模态与分析算子)
    - [3.3.1 文生图算子](#331-文生图算子)
    - [3.3.2 命名实体识别算子](#332-命名实体识别算子)
    - [3.3.3 文本分析算子](#333-文本分析算子)
    - [3.3.4 文档元信息查询算子](#334-文档元信息查询算子)
    - [3.3.5 文本转语音算子](#335-文本转语音算子)
    - [3.3.6 深度研究算子](#336-深度研究算子)
    - [3.3.7 文本归纳总结算子](#337-文本归纳总结算子)
    - [3.3.8 通用知识检索算子](#338-通用知识检索算子)
    - [3.3.9 结果表格格式化算子](#339-结果表格格式化算子)
  - [3.4 数据加工算子](#34-数据加工算子)
    - [3.4.1 实体标准化算子](#341-实体标准化算子)
    - [3.4.2 结构化内容抽取算子](#342-结构化内容抽取算子)
    - [3.4.3 单位格式化算子](#343-单位格式化算子)
    - [3.4.4 日期格式化算子](#344-日期格式化算子)
    - [3.4.5 数据转换算子](#345-数据转换算子)
    - [3.4.6 文本纠错算子](#346-文本纠错算子)
    - [3.4.7 文本润色算子](#347-文本润色算子)
    - [3.4.8 内容补全算子](#348-内容补全算子)
    - [3.4.9 文本风格转换算子](#349-文本风格转换算子)
    - [3.4.10 通用过滤算子](#3410-通用过滤算子)
    - [3.4.11 安全护栏算子](#3411-安全护栏算子)
    - [3.4.12 Prompt生成算子](#3412-prompt生成算子)
    - [3.4.13 扩展问题生成算子](#3413-扩展问题生成算子)
    - [3.4.14 HTTP调用算子](#3414-http调用算子)
    - [3.4.15 数据库查询算子](#3415-数据库查询算子)
    - [3.4.16 模型服务调用算子](#3416-模型服务调用算子)
    - [3.4.17 知识生成算子](#3417-知识生成算子)
    - [3.4.18 FAQ生成算子](#3418-faq生成算子)
    - [3.4.19 报告生成算子](#3419-报告生成算子)
    - [3.4.20 数据合并算子](#3420-数据合并算子)
    - [3.4.21 历史对话生成算子](#3421-历史对话生成算子)
    - [3.4.22 上下文压缩算子](#3422-上下文压缩算子)
    - [3.4.23 引用溯源算子](#3423-引用溯源算子)
    - [3.4.24 答案质量评估算子](#3424-答案质量评估算子)
    - [3.4.25 检索质量评估算子](#3425-检索质量评估算子)
    - [3.4.26 查询澄清算子](#3426-查询澄清算子)
    - [3.4.27 问题分解算子](#3427-问题分解算子)
    - [3.4.28 答案模板渲染算子](#3428-答案模板渲染算子)
  - [3.5 文件解析与操作算子](#35-文件解析与操作算子)
    - [3.5.1 图片解析算子](#351-图片解析算子)
    - [3.5.2 PDF解析算子](#352-pdf解析算子)
    - [3.5.3 Word解析算子](#353-word解析算子)
    - [3.5.4 Excel解析算子](#354-excel解析算子)
    - [3.5.5 文件转换算子](#355-文件转换算子)
    - [3.5.6 文件元信息提取算子](#356-文件元信息提取算子)
- [4. 附录](#4-附录)
  - [4.1 术语表](#41-术语表)
  - [4.2 场景映射表](#42-场景映射表)

## 1. 整体概述

将系统的问答流程拆解为可复用的标准化算子，目前包含知识问答、指标问答两个类别。每个算子均具备独立的输入/输出约束，可通过 LangGraph 等编排引擎组合，实现灵活的问答流程。

### 1.1 算子清单

#### 1.1.1 知识问答类别

| 序号 | 算子名称     | 算子编号            | 算子组成             | 开发阶段 | 本期状态 |
| ---- | ------------ | ------------------- | -------------------- | -------- | -------- |
| 1    | 重写扩展算子 | `query_rewriter`    | 上下文重写、问题扩展 | 一期     |          |
| 2    | 意图识别算子 | `intent_classifier` | 意图识别             | 一期     |          |
| 3    | FAQ 检索算子 | `faq_retriever`     | FAQ匹配、FAQ召回     | 一期     |          |
| 4    | 混合检索算子 | `hybrid_retriever`  | 全文检索、向量检索   | 一期     |          |
| 5    | 重排序算子   | `doc_reranker`      | 重排序               | 一期     |          |
| 6    | 筛选过滤算子 | `data_filter`       | 相关性判断、合规筛查 | 一期     |          |
| 7    | 答案聚合算子 | `answer_aggregator` | 答案聚合             | 一期     |          |

#### 1.1.2 指标问答类别

| 序号 | 算子名称       | 算子编号               | 算子组成   | 开发阶段 | 本期状态 |
| ---- | -------------- | ---------------------- | ---------- | -------- | -------- |
| 1    | 实体抽取算子   | `entity_extractor`     | 实体抽取   | 二期     |          |
| 2    | 指标映射算子   | `index_mapper`         | 指标映射   | 二期     |          |
| 3    | 函数调用算子   | `function_caller`        | 函数调用   | 二期     | 优化     |
| 4    | 参数标准化算子 | `parameter_normalizer` | 信息格式化 | 二期     |          |
| 5    | 查询调用算子   | `index_query_caller`   | 查询调用   | 二期     | 优化     |
| 6    | 结果格式化算子 | `result_formatter`     | 结果格式化 | 二期     |          |
| 7    | 勾稽关系查询算子 | `articulation_retriever`     | 勾稽关系查询 | 五期     | 新增     |

#### 1.1.3 多模态与分析类别

| 序号 | 算子名称           | 算子编号              | 算子组成               | 开发阶段 | 本期状态 |
| ---- | ------------------ | --------------------- | ---------------------- | -------- | -------- |
| 1    | 文生图算子         | `image_generator`     | 图像生成               | 三期     |      |
| 2    | 命名实体识别算子   | `ner_extractor`       | 通用实体抽取           | 三期     |      |
| 3    | 文本分析算子       | `text_analyzer`       | 分词、关键词、主题分析 | 三期     |      |
| 4    | 文档元信息查询算子 | `doc_meta_searcher`  | 文档列举、资产统计     | 三期     |      |
| 5    | 文本转语音算子     | `tts_generator`       | 语音合成               | 三期     |      |
| 6    | 深度研究算子       | `deep_researcher`      | 多步骤推理、自动规划、迭代反思 | 三期 |      |
| 7    | 文本归纳总结算子   | `text_summarizer`      | 文本归纳总结           | 三期     |      |
| 8    | 通用知识检索算子   | `generic_knowledge_retriever` | 多表检索、灵活过滤、多策略 | 三期 |      |
| 9    | 结果表格格式化算子 | `result_table_formatter`     | 结果格式化为表格 | 三期     |      |

#### 1.1.4 数据加工类别

| 序号 | 算子名称       | 算子编号                 | 算子组成        | 开发阶段 | 本期状态 |
| ---- |------------|----------------------|-------------| -------- | -------- |
| 1    | 实体标准化算子    | entity_normalizer    | 实体名称标准化     | 四期     | 新增     |
| 2    | 结构化内容抽取算子  | structured_extractor | 非结构化内容字段抽取  | 四期     | 新增     |
| 3    | 单位格式化算子    | unit_normalizer      | 数值单位标准化     | 四期     | 新增     |
| 4    | 日期格式化算子    | date_normalizer      | 日期标准化       | 四期     | 新增     |
| 5    | 数据转换算子     | data_transformer     | 数据格式互转与编码转换 | 四期     | 新增     |
| 6    | 文本纠错算子     | text_corrector       | 文本语法纠错      | 四期     | 新增     |
| 7    | 文本润色算子     | text_polisher        | 文本风格润色      | 四期     | 新增     |
| 8    | 内容补全算子     | text_completer       | 问题补全        | 四期     | 新增     |
| 9    | 文本风格转换算子   | text_style_transfer  | 文本风格转换      | 四期     | 新增     |
| 10   | 通用过滤算子     | generic_filter       | 数据通用过滤      | 四期     | 新增     |
| 11   | 安全护栏算子     | safety_guardrails    | 安全校验与过滤     | 四期     | 新增     |
| 12   | Prompt生成算子 | prompt_generator     | Prompt生成与优化 | 四期     | 新增     |
| 13   | 扩展问题生成算子   | query_expander       | 问题扩展        | 四期     | 新增     |
| 14   | HTTP调用算子   | http_caller          | HTTP请求调用    | 四期     | 新增     |
| 15   | 数据库查询算子    | database_querier     | 数据库查询       | 四期     | 新增     |
| 16   | 大模型服务调用算子  | base_llm_caller      | 大模型服务调用     | 四期     | 新增     |
| 17   | 知识生成算子 | knowledge_generator  | 文本切分、摘要总结、事实提取 | 四期     | 新增     |
| 18 | FAQ生成算子 | faq_generator | FAQ生成 | 四期 | 新增 |
| 19 | 报告生成算子 | report_generator | 富文本聚合生成 | 四期 | 新增 |
| 20 | 数据合并算子 | `data_merger` | 多路数据合并与去重 | 五期 | 新增 |
| 21 | 历史对话生成算子 | `history_messages_generator` | 多格式对话记录转标准 messages | 五期 | 新增 |
| 22 | 上下文压缩算子 | `context_compressor` | 多轮对话上下文长度压缩 | 五期 | 新增 |
| 23 | 引用溯源算子 | `citation_generator` | 答案引用标注与来源溯源 | 五期 | 新增 |
| 24 | 答案质量评估算子 | `answer_evaluator` | 答案质量评估 | 五期 | 新增 |
| 25 | 检索质量评估算子 | `retrieval_evaluator` | 检索结果质量评估与拦截 | 五期 | 新增 |
| 26 | 查询澄清算子 | `clarification_generator` | 模糊问题澄清追问生成 | 五期 | 新增 |
| 27 | 问题分解算子 | `question_decomposer` | 复杂问题拆解为子问题 | 五期 | 新增 |
| 28 | 答案模板渲染算子 | `template_renderer` | 结构化数据模板填充渲染 | 五期 | 新增 |

#### 1.1.5 文件解析与操作类别

| 序号 | 算子名称     | 算子编号       | 算子组成               | 开发阶段 | 本期状态 |
| ---- | ------------ | -------------- | ---------------------- | -------- | -------- |
| 1    | 图片解析算子  | `image_parser` | 图片内容解析           | 四期     | 优化     |
| 2    | PDF解析算子  | `pdf_parser`   | PDF文档解析            | 五期     | 新增     |
| 3    | Word解析算子 | `word_parser`  | Word文档解析           | 五期     | 新增     |
| 4    | Excel解析算子 | `excel_parser` | Excel文档解析          | 五期     | 新增     |
| 5    | 文件转换算子 | `file_converter` | 文件获取与Base64编码转换 | 五期 | 新增 |
| 6    | 文件元信息提取算子 | `file_meta_extractor` | 文件类型识别与属性提取 | 五期 | 新增 |

### 1.2 编排流程

#### 1.2.1 知识问答流程

一期：本编排流程只包含知识问答，分为“开放域”、“知识问答”2个意图。

```
用户输入
   │
   ▼
[Query Rewriter 重写扩展算子]
   │
   ▼
[Intention Classifier 意图识别算子]
   │
   ├──（意图 = 开放问答）
   │         │
   │         ▼
   │     [Answer Aggregator 答案聚合算子]                          
   │         │
   │         ▼
   │     输出答案（LLM回答）
   │
   └──（意图 = 知识问答）
             │
             ▼
        [FAQ Retriever FAQ 检索算子] 
          │
          ├──（FAQ 命中）
          │         │  用FAQ检索的结果
          │         ▼                                              
          │   [Answer Aggregator 答案聚合算子]                             
          │         │                                                   
          │         ▼                                                   
          │     输出答案（LLM回答）                                            
          │                                                            
          └──（FAQ 未命中）                                            
                    │  走向量检索                                            
                    ▼                                                   
        [Hybrid Retriever 混合检索算子]                                   
                    │                                                   
                    ▼                                                   
        [Doc Reranker 重排序算子]
                    │
                    ▼
        [Data Filter 筛选过滤算子]
                    │
                    ▼
        [Answer Aggregator 答案聚合算子]
                    │
                    ▼
             输出答案（LLM回答）
```

#### 1.2.2 指标问答流程

二期：本编排流程只包含指标问答，分为“开放域”、“指标问答”2个意图。

```
              用户输入
                 │
                 ▼
         [Query Rewriter 重写扩展算子]
                 │
                 ▼
          [FAQ Retriever FAQ 检索算子] 
             │
             ├──（FAQ 置信度高）
             │         │  用FAQ检索的结果
             │         ▼                                                              
             │   [Answer Aggregator 答案聚合算子]                             
             │         │                                                   
             │         ▼                                                   
             │      输出答案（LLM回答）                                          
             │                                                            
             └──（FAQ 未命中）                                            
                        │  走指标问答          
                        │
                        ▼
                  [Entity Extractor 实体抽取算子]
                        │
                        ▼
                  [Index Mapper 指标映射算子]
                        │
                        ▼
                  [Function Caller函数调用算子]（自动识别所有场景，串行处理，每个场景选择最合适的函数）
                        │
                        ▼
                  [Parameter Normalizer 参数标准化算子]（标准化参数、收集实体映射、构建API请求）
                        │
                        ▼
                [Index Query Caller 查询调用算子]（调用MDI/GGXX接口，完成指标值查询）
                        │
                        ▼
                [Result Formatter 结果格式化算子]（渲染表格，调用LLM生成自然语言回答，附带表格内容）
                        │
                        ▼
                    输出答案（LLM回答 + Markdown表格数据）
```

#### 1.2.3 完整问答流程

二期：本编排流程融合了知识问答与指标问答，分为“开放域”、“知识问答”、“指标问答”3个意图。

```
用户输入
   │
   ▼
[Query Rewriter 重写扩展算子]
   │
   ▼
[Intention Classifier 意图识别算子]
   │
   ├──（意图 = 开放问答）
   │         │
   │         ▼
   │     [Answer Aggregator 答案聚合算子]                          
   │         │
   │         ▼
   │      输出答案（LLM回答）
   │
   ├──（意图 = 知识问答）
   │            │
   │            ▼
   │       [FAQ Retriever FAQ 检索算子] 
   │         │
   │         ├──（FAQ 命中）
   │         │         │  用FAQ检索的结果
   │         │         ▼                                              
   │         │   [Answer Aggregator 答案聚合算子]                             
   │         │         │                                                   
   │         │         ▼                                                   
   │         │     输出答案（LLM回答）                                            
   │         │                                                            
   │         └──（FAQ 未命中）                                            
   │                   │  走向量检索                                            
   │                   ▼                                                      
   │         [Hybrid Retriever 混合检索算子]                                   
   │                   │                                                   
   │                   ▼                                                   
   │         [Doc Reranker 重排序算子]
   │                   │
   │                   ▼
   │         [Data Filter 筛选过滤算子]
   │                   │
   │                   ▼
   │         [Answer Aggregator 答案聚合算子]
   │                   │
   │                   ▼
   │               输出答案（LLM回答）
   │
   └──（意图 = 指标问答）
                 │
                 ▼
          [FAQ Retriever FAQ 检索算子] 
             │
             ├──（FAQ 置信度高）
             │         │  用FAQ检索的结果
             │         ▼                                                              
             │   [Answer Aggregator 答案聚合算子]                             
             │         │                                                   
             │         ▼                                                   
             │      输出答案（LLM回答）                                          
             │                                                            
             └──（FAQ 未命中）                                            
                        │  走指标问答          
                        │
                        ▼
                  [Entity Extractor 实体抽取算子]
                        │
                        ▼
                  [Index Mapper 指标映射算子]
                        │
                        ▼
                  [Function Caller 函数调用算子]（自动识别所有场景，串行处理，每个场景选择最合适的函数）
                        │
                        ▼
                  [Parameter Normalizer 参数标准化算子]（标准化参数、收集实体映射、构建API请求）
                        │
                        ▼
                [Index Query Caller 查询调用算子]（调用MDI/GGXX接口，完成指标值查询）
                        │
                        ▼
                [Result Formatter 结果格式化算子]（将查询结果转换为表格格式，支持Markdown/HTML）
                        │
                        ▼
                    输出答案（表格数据）
```

### 1.3 算子统一返回结构

所有算子必须遵循统一的返回结构规范，确保算子之间的数据交互一致性和可预测性。

#### 1.3.1 返回结构格式

所有算子的 `run()` 函数必须返回包含以下三个字段的字典：

```python
{
    "code": 200,              # 状态码（int）
    "msg": "请求成功",         # 响应消息（str）
    "data": {...}             # 业务数据（dict/list/any）
}
```

**字段说明：**

- **code**：状态码，用于标识请求处理结果的状态
- **msg**：响应消息，提供状态码对应的文字说明或详细错误信息
- **data**：业务数据，包含算子的实际输出结果，字段结构应与 `operator.yml` 中定义的 `output_params` 一致

#### 1.3.2 标准状态码

系统定义了以下标准状态码，所有算子应优先使用这些标准状态码：

| 状态码 | 说明             | 使用场景                                      |
| ------ | ---------------- | --------------------------------------------- |
| 200    | 请求成功         | 算子执行成功，返回完整的预期结果              |
| 206    | 请求部分成功     | 算子部分执行成功，如多索引检索时部分索引失败  |
| 400    | 参数校验失败     | 输入参数缺失、格式错误或不符合校验规则        |
| 500    | 业务处理失败     | 算子执行过程中发生异常或业务逻辑处理失败      |

#### 1.3.3 返回的标准实现

每个算子目录应包含 `response.py` 文件，定义标准的响应代码和消息常量：

```python
# -*- coding: utf-8 -*-

class ResponseCode(object):
    """响应状态码常量"""
    SUCCESS = 200           # 请求成功
    PARTIAL_SUCCESS = 206   # 请求部分成功
    PARAM_FAIL = 400        # 参数校验失败
    BUSINESS_FAIL = 500     # 业务处理失败


class ResponseMessage(object):
    """响应消息常量"""
    SUCCESS = "请求成功"
    PARTIAL_SUCCESS = "请求部分成功"
    PARAM_FAIL = "参数校验失败"
    BUSINESS_FAIL = "业务处理失败"


class ResMsg(object):
    """
    标准响应结构封装（可选使用）
    返回结构格式:
    {
        "code": 200,
        "msg": "请求成功",
        "data": {...},
        ...  # 可扩展字段
    }
    """
```

#### 1.3.4 自定义错误代码

对于需要更细粒度错误分类的算子，可以在 `response.py` 中定义自定义错误代码：

```python
class ResponseCode(object):
    # 标准状态码
    SUCCESS = 200
    PARTIAL_SUCCESS = 206
    PARAM_FAIL = 400
    BUSINESS_FAIL = 500
    
    # 自定义错误代码（建议从 501 开始，避免与标准代码冲突）
    INDEX_CONNECTION_ERROR = 510     # 索引连接错误
    INDEX_NOT_FOUND = 511            # 索引不存在
    INDEX_TIMEOUT = 512              # 索引检索超时
    EMBEDDING_SERVICE_ERROR = 513    # Embedding服务错误
    VECTOR_STORE_ERROR = 514         # 向量库错误
    FILTER_EXPRESSION_ERROR = 515    # 过滤条件表达式错误
    UNKNOWN_ERROR = 599              # 未知错误
```

**自定义错误代码使用规范：**

- 错误代码建议从 501 开始，避免与标准代码（200/206/400/500）冲突
- 5xx 系列用于服务端错误的细分，如外部服务调用失败、超时等
- 每个自定义错误代码应有清晰的注释说明其含义
- 在 `ResponseMessage` 中同步定义对应的错误消息

#### 1.3.5 异常处理要求

所有算子必须遵循以下异常处理规范：

1. 禁止向外抛出异常：算子的 `run()` 函数不得向外部抛出任何异常
2. 最外层捕获所有异常：使用 `try-except Exception:` 包裹整个函数逻辑
3. 使用 logger 记录异常：使用 `logger.exception()` 记录完整异常堆栈
4. 返回标准错误格式：异常时返回 `ResponseCode.BUSINESS_FAIL` 和合适的默认数据
5. 提供详细错误信息：在 `msg` 字段中包含具体错误原因，便于问题定位

## 2. 公共服务

### 2.1 模型服务

#### 2.1.1 LLM服务

```json
"llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
}
```

#### 2.1.2 Embedding服务

```json
"embedding_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "sk-xxxx",
    "ApiName": "bge-m3-fengxian-new",
}
```

#### 2.1.3 Rerank服务

```json
"rerank_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "sk-xxxx",
    "ApiName": "bge-rerank-fengxian-new",
}
```

### 2.2 向量检索库

```json
"vector_store": {
    "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
    "TRS_DATABASE_DB": "index_qa_db",
    "TRS_DATABASE_LICENSE": "xxxx"
}
```

含义说明：

| 序号 | 配置项               | 说明     |
| ---- | -------------------- | -------- |
| 1    | TRS_DATABASE_HOSTS   | 连接地址 |
| 2    | TRS_DATABASE_DB      | schema名 |
| 3    | TRS_DATABASE_LICENSE | 许可证   |

## 3. 算子定义

### 3.1 知识问答算子

#### 3.1.1 重写扩展算子

**算子名称：** query_rewriter

**功能说明**：对用户输入进行重写（多轮对话指代消歧），提高检索准确率；同时对问题进行扩展，提升召回率。

当开启“同义词标准化”后，算子会在 LLM 重写完成后追加一步处理：对 `rewritten_query` 分词，再按“默认词 -> 同义词”规则补充术语，例如：

- 输入：`我行上月的个人金融资产规模怎么样`
- 输出：`我行（浦发银行）上月的个人金融资产规模（AUM）怎么样`

**输入参数：**

| 参数名            | 类型       | 是否必填 | 默认值 | 取值范围 | 说明                                               | 来源         |
| ----------------- | ---------- | -------- | ------ | -------- | -------------------------------------------------- | ------------ |
| `messages`        | json       | 是       | 无     | -        | 原始输入（支持多轮会话）                         | 上游传入（来自用户原始对话） |
| `llm_service`     | json       | 是       | 无     | -        | 使用的大模型连接信息                             | 本轮配置     |
| `rewrite_rounds`  | int        | 否       | 3      | 1～10     | 用来重写和扩展问题所参考的历史对话轮数           | 本轮配置     |
| `expand_size`     | int        | 否       | 3      | 0～10     | 扩展查询条数；**0 表示关闭扩展**，仅返回改写主查询 | 本轮配置     |
| `enable_synonym`  | boolean    | 否       | false  | true/false | 是否开启术语同义补充；开启后会对 `rewritten_query` 再做词典补充 | 本轮配置 |
| `custom_synonyms` | json array | 否       | `[]`   | -        | 自定义同义词列表（命中 `default_term` 后补充 `synonym_term`） | 本轮配置 |

`custom_synonyms` 单项结构如下：

```json
{
  "default_term": "我行",
  "synonym_term": "浦发银行"
}
```

**词典文件：**

算子 `data/` 目录内包含两份可直接使用的词典文件：

- `data/jieba_user_dict.txt`：`jieba` 自定义词典，格式为“词 频次”，每行一个词
- `data/synonym_dict.csv`：同义词词典，当前实际使用 `default_term` 与 `synonym_term` 两列；

**输入示例：**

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

**输出参数：**

| 参数名             | 类型  | 说明               |
| ------------------ | ----- | ------------------ |
| `rewritten_query`  | string | 改写后的主查询     |
| `expanded_queries` | array  | LLM 生成的扩展查询列表 |

**输出示例：**

```json
{
  "rewritten_query": "如何申请信用卡额度？具体需要满足哪些条件",
  "expanded_queries": [
    { "query": "上月我行金融资产规模情况如何？" },
    { "query": "浦发银行上月 AUM 表现怎么样？" }
  ]
}
```

#### 3.1.2 意图识别算子

**算子名称：** intent_classifier

**功能说明**：识别用户问题意图，决定是走知识库检索还是开放域回答，后续可扩展更多更精细的意图。

**输入参数：**

| 参数名             | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                     | 来源                         |
| ------------------ | ------ | -------- | ------ | -------- | ------------------------ | ---------------------------- |
| `rewritten_query`  | string | 否       | 无     | -        | 问题重写后的输入         | 上游传入（来自重写扩展算子） |
| `expanded_queries` | array  | 否       | 无     | -        | 问题扩展后的输入         | 上游传入（来自重写扩展算子） |
| `messages`         | array  | 是       | 无     | -        | 原始输入（支持多轮会话） | 上游传入（来自用户原始对话） |
| `llm_service`      | json   | 是       | 无     | -        | LLM 服务连接信息         | 本轮配置                     |
| `intents`          | array  | 否       | 固定值 | -        | 意图类别集合             | 本轮配置                     |
| `custom_intents`   | array  | 否       | []     | -        | 自定义意图配置列表       | 本轮配置                     |

intents取值返回：

```json
"intents": ["open_domain", "knowledge_base", "index_base"]
```

| 序号 | 取值             | 含义     | 描述                               |
| :--- | :--------------- | :------- | ---------------------------------- |
| 1    | `open_domain`    | 开放问答 | 处理广泛的、非限定领域的通用问题。 |
| 2    | `knowledge_base` | 知识问答 | 基于内部知识库与FAQ内容进行回答。  |
| 3    | `index_base`     | 指标问答 | 基于特定的业务指标进行查询和回答。 |

custom_intents 结构说明：

| 字段          | 类型   | 是否必填 | 说明                             |
| ------------- | ------ | -------- | -------------------------------- |
| `label`       | string | 是       | 意图唯一标识符（英文）           |
| `name`        | string | 是       | 意图显示名称                     |
| `description` | string | 是       | 意图描述，用于 LLM 理解           |
| `few_shots`   | array  | 否       | 示例问题列表（每项包含 query）    |

**输入示例：**

```json
{
    "messages": [
        {
            "role": "user",
            "content": "我银行卡密码忘了怎么办？"
        },
        {
            "role": "assistant",
            "content": "请问您银行卡属于哪个银行？"
        },
        {
            "role": "user",
            "content": "是建设银行的"
        }
    ],
    "rewritten_query": "银行卡密码忘了怎么办？",
    "expanded_queries": [
        {"query": "如何重置银行卡密码"},
        {"query": "想不起来银行卡密码了"}
    ],
    "llm_service": {
        "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
        "api_key": "sk-xxxx",
        "model_name": "qwen2.5-7b"
    },
    "intents": [
        "open_domain",
        "knowledge_base",
        "index_base"
    ],
    "custom_intents": [
        {
            "label": "product_inquiry",
            "name": "产品咨询",
            "description": "用户询问银行产品的详细信息、办理条件、收费标准等",
            "few_shots": [
                {"query": "信用卡年费是多少？"},
                {"query": "理财产品的收益率怎么样？"}
            ]
        }
    ]
}
```

**输出参数：**

| 参数名         | 类型   | 说明                     |
| -------------- | ------ | ------------------------ |
| `intent_label` | string | 识别出的意图类型         |
| `confidence`   | float  | 置信度，用于决定流程分支 |

**输出示例：**

```json
{
  "intent_label": "knowledge_base",
  "confidence": 0.92
}
```

#### 3.1.3 FAQ 检索算子

**算子名称：**faq_retriever

**功能说明**：根据用户查询在 FAQ 知识库中进行匹配，若置信度足够高，直接返回 FAQ 标准答案。

**输入参数：**

| 参数名                 | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                     | 来源                         |
| ---------------------- | ------ | -------- | ------ | -------- | ---------------------------------------- | ---------------------------- |
| `intent_label`         | string | 是       | 无     | -        | 意图标签                                 | 上游传入（来自意图识别算子） |
| `rewritten_query`      | string | 否       | 无     | -        | 问题重写后的输入                         | 上游传入（来自重写扩展算子） |
| `expanded_queries`     | array  | 否       | 无     | -        | 问题扩展后的输入                         | 上游传入（来自重写扩展算子） |
| `messages`             | array  | 是       | 无     | -        | 原始输入（支持多轮会话）                 | 上游传入（来自用户原始对话） |
| `vector_store`         | json   | 是       | 无     | -        | 向量检索库连接信息                       | 本轮配置                     |
| `index_config`         | json   | 是       | 无     | -        | FAQ向量库索引（含名称和配置）            | 本轮配置                     |
| `confidence_threshold` | float  | 否       | 0.9    | 0–1      | 置信度阈值，最高得分低于此值则视为未命中 | 本轮配置                     |
| `embedding_service`    | json   | 是       | 无     | -        | Embedding服务连接信息                    | 本轮配置                     |

**index_config示例：**

```json
{
  "index_config": [
    {
      "index_name": "faq_index1",
      "top_k": 5
    },
    {
      "index_name": "faq_index2",
      "top_k": 10
    }
  ]
}
```

**输入示例：**

```json
{
    "intent_label": "knowledge_base",
    "messages": [
        {
            "role": "user",
            "content": "我银行卡密码忘了怎么办？"
        },
        {
            "role": "assistant",
            "content": "请问您银行卡属于哪个银行？"
        },
        {
            "role": "user",
            "content": "是建设银行的"
        }
    ],
    "rewritten_query": "银行卡密码忘了怎么办？",
    "expanded_queries": [
        {"query": "如何重置银行卡密码"},
        {"query": "想不起来银行卡密码了"}
    ],
    "vector_store": {
        "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
        "TRS_DATABASE_DB": "index_qa_db",
        "TRS_DATABASE_LICENSE": "xxxx"
    },
    "embedding_service": {
        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "sk-xxxx",
        "ApiName": "bge-m3-fengxian-new",
    }
    "index_config": [
        {
            "index_name": "faq_index1",
            "top_k": 5
        },
        {
            "index_name": "faq_index2",
            "top_k": 10
        }
    ],
    "confidence_threshold": 0.9
}
```

**输出参数：**

| 参数名       | 类型   | 说明                                                  |
| ------------ | ------ | ----------------------------------------------------- |
| `hit`        | bool   | 是否命中 FAQ（最高相似度 ≥ 置信度阈值）               |
| `faq_id`     | string | 若命中，返回命中的 FAQ ID；未命中时为空字符串         |
| `faq_answer` | string | 若命中，输出最高分 FAQ 的标准答案；未命中时为空字符串 |
| `candidates` | array  | 召回的所有 FAQ 候选                                   |

**输出示例：**

```json
{
  "hit": true,
  "faq_id": "doc_3421",
  "faq_answer": "请携带身份证前往任意营业网点办理密码重置。",
  "candidates": [
        {  
            "retriever_from":"faq_res",
            "content_no": "doc_3422",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.86,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        },
        {
            "retriever_from":"faq_res",
            "content_no": "doc_3421",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.704,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        }   
    ]
}
```

#### 3.1.4 混合检索算子

**算子名称：**hybrid_retriever

**功能说明**：执行向量检索与全文检索（目前先双路召回，后续可再扩展），并融合两者结果，返回候选文档列表。

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                           | 来源                         |
| ------------------- | ------ | -------- | ------ | -------- | ------------------------------ | ---------------------------- |
| `rewritten_query`   | string | 否       | 无     | -        | 问题重写后的输入               | 上游传入（来自重写扩展算子） |
| `expanded_queries`  | array  | 否       | 无     | -        | 问题扩展后的输入               | 上游传入（来自重写扩展算子） |
| `messages`          | array  | 是       | 无     | -        | 原始输入（支持多轮会话）       | 上游传入（来自用户原始对话） |
| `vector_store`      | json   | 是       | 无     | -        | 向量检索库连接信息             | 本轮配置                     |
| `embedding_service` | json   | 是       | 无     | -        | Embedding服务连接信息          | 本轮配置                     |
| `index_config`      | json   | 是       | 无     | -        | 文档向量库索引（含名称和配置） | 本轮配置                     |

index_config示例：

```json
{
  "index_config": [
    {
      "index_name": "document_index1",
      "top_k": 5
    },
    {
      "index_name": "document_index2",
      "top_k": 10
    }
  ]
}
```

**输入示例：**

```json
{
    "messages": [
        {
            "role": "user",
            "content": "我银行卡密码忘了怎么办？"
        },
        {
            "role": "assistant",
            "content": "请问您银行卡属于哪个银行？"
        },
        {
            "role": "user",
            "content": "是建设银行的"
        }
    ],
    "rewritten_query": "银行卡密码忘了怎么办？",
    "expanded_queries": [
        {"query": "如何重置银行卡密码"},
        {"query": "想不起来银行卡密码了"}
    ],
    "vector_store": {
        "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
        "TRS_DATABASE_DB": "index_qa_db",
        "TRS_DATABASE_LICENSE": "xxxx"
    },
    "embedding_service": {
        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "sk-xxxx",
        "ApiName": "bge-m3-fengxian-new",
    },
    "index_config": [
        {
            "index_name": "document_index1",
            "top_k": 5
        },
        {
            "index_name": "document_index2",
            "top_k": 10
        }
    ]
}
```

**输出参数：**

| 参数名              | 类型          | 说明               |
| ---------------- | ----------- | ---------------- |
| `candidate_docs` | array[JSON] | 候选文档列表（包含的字段见示例） |

**输出示例：**

```json
{
    "candidate_docs": [
        {  
            "retriever_from":"emb_res",
            "content_no": "doc_3422",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.86,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        },
        {
            "retriever_from":"text_res",
            "content_no": "doc_3421",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.704,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        }
    ]
}
```

注：corpus是带上下文的切片，是实际给大模型用于总结的字段。
#### 3.1.5 重排序算子

**算子名称：**doc_reranker

**功能说明**：通过 Rerank 模型对每条候选文档与查询进行逐对评分，得到更精确的排序结果，精排后的结果将用于后续的筛选过滤与答案生成。

**输入参数：**

| 参数名             | 类型        | 是否必填 | 默认值 | 取值范围 | 说明                       | 来源                                 |
| ------------------ | ----------- | -------- | ------ | -------- | -------------------------- | ------------------------------------ |
| `rewritten_query`  | string      | 否       | 无     | -        | 问题重写后的输入           | 上游传入（来自重写扩展算子）         |
| `expanded_queries` | array       | 否       | 无     | -        | 问题扩展后的输入           | 上游传入（来自重写扩展算子）         |
| `messages`         | array       | 是       | 无     | -        | 原始输入（支持多轮会话）   | 上游传入（来自用户原始对话）         |
| `candidate_docs`   | array[json] | 是       | 无     | -        | 候选文档列表               | 上游传入（来自 FAQ 检索、混合检索或 `data_merger`） |
| `rerank_service`   | json        | 是       | 无     | -        | Rerank 服务连接信息        | 本轮配置                             |
| `top_k`            | int         | 否       | 5      | ≥1       | 重排序后返回的最终文档数量 | 本轮配置                             |

**输入示例：**

```json
{
    "rewritten_query": "信用卡被冻结后怎么解除？",
    "expanded_queries": [
        {"query": "如何重置银行卡密码"},
        {"query": "想不起来银行卡密码了"}
    ],
    "messages": [
        {
            "role": "user",
            "content": "信用卡被冻结后怎么解除？"
        }
    ],
    "candidate_docs": [
        {  
            "retriever_from":"emb_res",
            "content_no": "doc_3422",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.86,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        },
        {
            "retriever_from":"text_res",
            "content_no": "doc_3421",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.704,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        }
    ],
    "rerank_service": {
        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "sk-xxxx",
        "ApiName": "bge-rerank-fengxian-new",
    },
    "top_k": 5
}
```

注：`candidate_docs` 至少应包含 `content_no`、`content`、`score`、`metadata.doc_id`、`metadata.name`、`metadata.corpus`；`metadata` 中可继续携带其他扩展字段。

**输出参数：**

| 参数名             | 类型          | 说明                 |
| --------------- | ----------- | ------------------ |
| `candidate_docs` | array[json] | 精排后的文档列表（包含的字段见示例） |

**输出示例：**

```json
{
    "candidate_docs": [
        {  
            "retriever_from":"emb_res",
            "content_no": "doc_3422",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.86,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        },
        {
            "retriever_from":"text_res",
            "content_no": "doc_3421",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.704,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        }   
    ]
}
```

#### 3.1.6 筛选过滤算子

**算子名称：**data_filter

**功能说明**：对候选文档执行过滤处理，包括相关性判断、合规筛选（如敏感信息、违规内容、涉政涉黄等）等。用于去除不相关、不可用或不合规的文档，确保最终进入答案生成的内容安全、干净且与问题高度一致。

**输入参数：**

| 参数名             | 类型        | 是否必填 | 默认值 | 说明                                            | 来源                                 |
| ------------------ | ----------- | -------- | ------ | ----------------------------------------------- | ------------------------------------ |
| `rewritten_query`  | string      | 否       | 无     | 重写后的问题                                    | 上游传入（来自重写扩展算子）         |
| `expanded_queries` | array       | 否       | 无     | 扩展后的问题                                    | 上游传入（来自重写扩展算子）         |
| `messages`         | array       | 是       | 无     | 原始输入（支持多轮会话）                        | 上游传入（来自用户原始对话）         |
| `candidate_docs`   | array[json] | 是       | 无     | 候选文档列表                                    | 上游传入（来自FAQ检索/混合检索算子） |
| `filter_types`     | array       | 是       | 无     | 过滤类型（可多选，例如：relevance、compliance） | 本轮配置                             |
| `llm_service`      | json        | 是       | 无     | LLM 调用配置                                    | 本轮配置                             |

过滤类型可选值（复选）：

- `relevance`：相关性过滤（如内容与 query 不符的去掉）
- `compliance`：合规过滤（涉政、涉黄、涉暴、敏感词等）

**输入示例**

```json
{
    "llm_service": {
        "base_url": "https://api.siliconflow.cn/v1",
        "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
        "model_name": "Qwen/Qwen3-14B"
    },
    "messages": [
        {
            "role": "user",
            "content": "我信用卡被冻结了咋办啊？"
        }
    ],
    "rewritten_query": "我信用卡被冻结了怎么办？",
    "expanded_queries": [
        {
            "query": "信用卡为什么会被冻结？如何解冻？"
        },
        {
            "query": "信用卡被暂停使用怎么办？"
        }
    ],
    "candidate_docs": [
        {
            "retriever_from": "emb_res",
            "content_no": "doc_3422",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.86,
            "metadata": {
                "doc_id": "xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope": "面向员工知识",
                "department": "xxx",
                "knowledge_field": "xxx",
                "knowledge_type": "xxx",
                "knowledge_column": "xxx",
                "type": "xxx",
                "is_valid": "xxx",
                "datetime": "xxx",
            }
        },
        {
            "retriever_from": "text_res",
            "content_no": "doc_3421",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.704,
            "metadata": {
                "doc_id": "xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope": "面向员工知识",
                "department": "xxx",
                "knowledge_field": "xxx",
                "knowledge_type": "xxx",
                "knowledge_column": "xxx",
                "type": "xxx",
                "is_valid": "xxx",
                "datetime": "xxx",
            }
        }
    ],
    "filter_types": [
        "relevance",
        "compliance"
    ]
}
```

**输出参数：**

| 参数名              | 类型          | 说明         |
| ---------------- | ----------- | ---------- |
| `candidate_docs` | array[json] | 过滤后的候选文档列表 |

**输出示例：**

```json
{
    "candidate_docs": [
        {  
            "retriever_from":"emb_res",
            "content_no": "doc_3422",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.86,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        },
        {
            "retriever_from":"text_res",
            "content_no": "doc_3421",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.704,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        }   
    ]
}
```

#### 3.1.7 答案聚合算子

**算子名称：**answer_aggregator

**功能说明**：对 FAQ、RAG等多来源答案进行融合，按照用户的风格需求，生成最终输出答案。

**输入参数：**

| 参数名             | 类型        | 是否必填 | 默认值 | 说明                               | 来源                                 |
| ------------------ | ----------- | -------- | ------ | ---------------------------------- | ------------------------------------ |
| `rewritten_query`  | string      | 否       | 无     | 重写后的问题                       | 上游传入（来自重写扩展算子）         |
| `expanded_queries` | array       | 否       | 无     | 扩展后的问题                       | 上游传入（来自重写扩展算子）         |
| `messages`         | array       | 是       | 无     | 原始输入（支持多轮会话）           | 上游传入（来自用户原始对话）         |
| `candidate_docs`   | array[json] | 是       | 无     | 筛选后的候选文档，用于最终答案生成 | 上游传入（来自FAQ检索/混合检索算子） |
| `llm_service`      | json        | 是       | 无     | LLM 调用配置，用于生成最终答案     | 本轮配置                             |

**输入示例：**

```json
{
    "messages": [
        {
            "role": "user",
            "content": "我信用卡被冻结了咋办啊？"
        }
    ],
    "rewritten_query": "我信用卡被冻结了怎么办？",
    "expanded_queries": [
        {"query": "信用卡为什么会被冻结？如何解冻？"},
        {"query": "信用卡被暂停使用怎么办？"}
    ],
    "candidate_docs": [
        {  
            "retriever_from":"emb_res",
            "content_no": "doc_3422",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.86,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        },
        {
            "retriever_from":"text_res",
            "content_no": "doc_3421",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.704,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        }   
    ],
    "llm_service": {
        "base_url": "https://api.xxx.com/v1/chat/completions",
        "api_key": "sk-xxxx",
        "model_name": "qwen2.5-7b"
    }
}
```

整体遵循OpenAI输出格式，附加上reference即可。

```json
{
  "id": "resp-3b7df8c2",
  "object": "chat.completion",
  "model": "qwen2.5-7b",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "您的信用卡被冻结可能由于风险监控触发或长期未激活。您可以采取以下方式解除冻结：\n\n1. 拨打客服热线或携带身份证前往银行营业网点进行身份核验；\n2. 若因未激活导致冻结，可登录手机银行进行在线申请解冻。",
        "reference": [
        {  
            "retriever_from":"emb_res",
            "content_no": "doc_3422",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.86,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        },
        {
             "retriever_from":"text_res",
            "content_no": "doc_3421",
            "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点进行身份核验后解除。",
            "score": 0.704,
            "metadata":
            {
                "doc_id":"xxxx",
                "name": "信用卡风险管理办法.pdf",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。遇到此类情况，可拨打官方客服热线或携带身份证亲赴营业网点进行身份核验，以解除冻结状态。",
                "sharing_scope":"面向员工知识",
                "department":"xxx",
                "knowledge_field":"xxx",
                "knowledge_type":"xxx",
                "knowledge_column":"xxx",
                "type":"xxx",
                "is_valid":"xxx",
                "datetime":"xxx",
            }
        }   
    ]
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 842,
    "completion_tokens": 128,
    "total_tokens": 970
  }
}
```

### 3.2 指标问答算子

#### 3.2.1 实体抽取算子

**算子名称：** `entity_extractor`

**功能说明：** 从用户问题中提取指标名称、时间、机构、行业、客群等实体信息，支持多轮对话的指代消解。算子内部自动计算时间上下文（今天、昨天、上月末、上季末、去年末等相对日期）。

**输入参数：**

| 参数名             | 类型   | 是否必填 | 默认值 | 取值范围 | 说明             | 来源                         |
| ------------------ | ------ | -------- | ------ | -------- | ---------------- | ---------------------------- |
| `rewritten_query`  | string | 否       | 无     | -        | 问题重写后的输入 | 上游传入（来自重写扩展算子） |
| `expanded_queries` | array  | 否       | 无     | -        | 问题扩展后的输入 | 上游传入（来自重写扩展算子） |
| `messages`         | array  | 是       | 无     | -        | 用户的原始输入   | 上游传入（来自用户原始对话） |
| `llm_service`      | json   | 是       | 无     | -        | LLM服务连接信息  | 本轮配置                     |

**输入示例：**

```json
{
  "rewritten_query": "2023年通用设备制造业小型和中型企业在长三角地区的流动资产周转率客群均值怎么样？单位为万元",
  "expanded_queries": [],
  "messages": [
    {
      "role": "user",
      "content": "帮我看一下去年的数据"
    }
  ],
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  }
}
```

**输出参数：**

| 字段名            | 类型   | 说明                                                         |
| ----------------- | ------ | ------------------------------------------------------------ |
| `kpi_name`        | array  | 指标名称列表，例如：['流动资产周转率客群均值','存货周转率客群均值'] |
| `statis_dt`       | array  | 日期列表，格式：yyyyMMdd                                     |
| `hy_name`         | array  | 行业名称列表，例如：['通用设备制造业']                       |
| `cust_scale_name` | array  | 客群规模名称列表，可选：小型、中型、大型，如无则为空         |
| `org_name`        | array  | 机构名称列表，例如：['招商银行', '浦发银行']，如无则为空     |
| `meter`           | array | 单位，默认：元，可选：十元、百元、千元、万元、百万元等       |
| `province_name`   | array  | 省份或直辖市名称列表，例如：['上海市', '江苏省']，如无则为空 |
| `area_name`       | array  | 区域名称列表，如：['长三角地区', '东北地区']，如无则为空     |
| `branch_name`     | array  | 分行名称列表，例如：['苏州分行', '南京分行']，如无则为空     |

**输出示例：**

```json
{
    "kpi_name": [{"item": "流动资产周转率客群均值"}],
    "statis_dt": [{"item": "  20231231"}],
    "hy_name": [{"item": "通用设备制造业"}],
    "cust_scale_name": [{"item": "小型"}, {"item": "中型"}],
    "org_name": [],
    "meter": [{"item": "万元"}],
    "province_name": [],
    "area_name": [{"item": "长三角地区"}],
    "branch_name": []
}
```

#### 3.2.2 指标映射算子

**算子名称：** `index_mapper`

**功能说明：** 将用户提到的指标名称映射到标准指标ID，支持向量召回+Rerank精排，判断所属场景。

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                       | 来源                         |
| ------------------- | ------ | -------- | ------ | -------- | -------------------------- | ---------------------------- |
| `kpi_name`          | array  | 是       | 无     | -        | 提取的指标名称列表         | 上游传入（来自实体抽取算子） |
| `emp_id`            | string | 是       | 无     | -        | 员工ID（用于权限控制）     | 本轮配置                     |
| `vector_store`      | json   | 是       | 无     | -        | 向量检索库连接信息         | 本轮配置                     |
| `embedding_service` | json   | 是       | 无     | -        | Embedding服务连接信息      | 本轮配置                     |
| `rerank_service`    | json   | 是       | 无     | -        | Rerank服务连接信息         | 本轮配置                     |
| `index_config`      | json   | 是       | 无     | -        | 向量库索引（含名称和配置） | 本轮配置                     |
| `rerank_num`        | int    | 否       | 5      | ≥1       | Rerank后取前N条            | 本轮配置                     |
| `retrieval_score`   | float  | 否       | 0.7    | 0-1      | 召回相似度阈值             | 本轮配置                     |

**输入示例：**

```json
{
  "kpi_name": [{"item": "营业利润"}, {"item": "营业收入"}],
  "emp_id": "12056243",
  "vector_store": {
    "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
    "TRS_DATABASE_DB": "index_qa_db",
    "TRS_DATABASE_LICENSE": "xxxx"
  },
  "embedding_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-m3-fengxian-new"
  },
  "rerank_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-rerank-fengxian-new"
  },
  "index_config": [
    {
      "index_name": "index1",
      "top_k": 5
    },
    {
      "index_name": "index2",
      "top_k": 10
    }
  ],
  "rerank_num": 5,
  "retrieval_score": 0.7
}
```

**输出参数：**

| 参数名           | 类型  | 说明               |
| ---------------- | ----- | ------------------ |
| `mapped_indices` | array | 成功映射的指标列表 |

**mapped_indices 数组元素字段说明：**

| 字段名       | 类型   | 说明                                             |
| ------------ | ------ | ------------------------------------------------ |
| `kpi_name`   | string | 标准指标名称（从metadata.knowledge_content获取） |
| `kpi_id`     | string | 标准指标ID（从metadata.knowledge_id获取）        |
| `scene`      | string | 场景标识（从metadata.label_1_id获取）            |
| `scene_name` | string | 场景名称（从metadata.label_1_name获取）          |
| `score`      | number | 匹配相似度分数（Rerank后的分数，范围0-1）        |
| `metadata`   | object | 完整的元数据信息（来自向量库）                   |

**mapped_indices 结构：**

```json
[
  {
    "kpi_name": "营业利润行业均值",
    "kpi_id": "gd0200101",
    "scene": "cwfx_index",
    "scene_name": "财务分析指标查询",
    "score": 0.98,
    "metadata": {
      "statis_dt": "20250711",
      "knowledge_type": "INDEX",
      "doc_id": "CWFX_INDEX_METADATA",
      "doc_name": "财务分析指标元数据",
      "is_valid": "1",
      "label_1_name": "财务分析指标查询",
      "label_1_id": "cwfx_index",
      "label_2_name": "行业均值",
      "label_2_id": "HYJZ",
      "knowledge_id": "gd0200101",
      "knowledge_content": "营业利润行业均值",
      "knowledge_sup": "营业利润行业均值",
      "search_method": "MDI",
      "data_source": "财报分析",
      "dep_name": "总行数管",
      "backup_field1": "万元",
      "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围"
    }
  }
]
```

**输出示例：**

```json
{
  "mapped_indices": [
    {
      "kpi_name": "营业利润行业均值",
      "kpi_id": "gd0200101",
      "scene": "cwfx_index",
      "scene_name": "财务分析指标查询",
      "score": 0.98,
      "metadata": {
        "statis_dt": "20250711",
        "knowledge_type": "INDEX",
        "doc_id": "CWFX_INDEX_METADATA",
        "doc_name": "财务分析指标元数据",
        "is_valid": "1",
        "label_1_name": "财务分析指标查询",
        "label_1_id": "cwfx_index",
        "label_2_name": "行业均值",
        "label_2_id": "HYJZ",
        "knowledge_id": "gd0200101",
        "knowledge_content": "营业利润行业均值",
        "knowledge_sup": "营业利润行业均值",
        "search_method": "MDI",
        "data_source": "财报分析",
        "dep_name": "总行数管",
        "backup_field1": "万元",
        "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围"
      }
    },
    {
      "kpi_name": "营业收入行业均值",
      "kpi_id": "gd0200102",
      "scene": "cwfx_index",
      "scene_name": "财务分析指标查询",
      "score": 0.95,
      "metadata": {
        "statis_dt": "20250711",
        "knowledge_type": "INDEX",
        "doc_id": "CWFX_INDEX_METADATA",
        "doc_name": "财务分析指标元数据",
        "is_valid": "1",
        "label_1_name": "财务分析指标查询",
        "label_1_id": "cwfx_index",
        "label_2_name": "行业均值",
        "label_2_id": "HYJZ",
        "knowledge_id": "gd0200102",
        "knowledge_content": "营业收入行业均值",
        "knowledge_sup": "营业收入行业均值",
        "search_method": "MDI",
        "data_source": "财报分析",
        "dep_name": "总行数管",
        "backup_field1": "万元",
        "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围"
      }
    }
  ]
}
```

#### 3.2.3 函数调用算子

**算子名称：** `function_caller`

**功能说明：** 使用LLM的Function Call能力，根据用户问题和指标映射结果，自动识别所有涉及的场景，为每个场景规划API调用方案并提取函数参数。支持5个场景（财务分析、财务客群、同业、管会、监管）的自动处理，每个场景选择最合适的一个函数。支持通过 `sense_list` 参数进行用户权限控制，过滤不允许查询的口径。

**输入参数：**

| 参数名             | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                                   | 来源                         |
| ------------------ | ------ | -------- | ------ | -------- | ------------------------------------------------------ | ---------------------------- |
| `rewritten_query`  | string | 否       | 无     | -        | 问题重写后的输入                                       | 上游传入（来自重写扩展算子） |
| `expanded_queries` | array  | 否       | 无     | -        | 问题扩展后的输入                                       | 上游传入（来自重写扩展算子） |
| `messages`         | array  | 是       | 无     | -        | 用户的原始输入                                         | 上游传入（来自用户原始对话） |
| `mapped_indices`   | array  | 是       | 无     | -        | 指标映射结果（包含场景信息）                           | 上游传入（来自指标映射算子） |
| `emp_id`           | string | 是       | 无     | -        | 员工ID                                                 | 本轮配置                     |
| `sense_list`       | array  | 否       | []     | -        | 允许查询的口径列表，为空或不传参时代表可以查询所有口径 | 本轮配置                     |
| `custom_scenes`    | array  | 否       | []     | -        | 自定义场景函数识别配置列表，支持用户扩展新的业务场景   | 本轮配置                     |
| `llm_service`      | json   | 是       | 无     | -        | LLM服务连接信息                                        | 本轮配置                     |

**输入示例：**

```json
{
  "messages": [
    {
      "role": "user",
      "content": "今年零售业的营业利润和通用设备制造业的营业收入"
    }
  ],
  "expanded_queries": [],
  "rewritten_query": "2023年零售业的营业利润和通用设备制造业的营业收入怎么样？",
  "mapped_indices": [
    {
      "kpi_name": "营业利润行业均值",
      "kpi_id": "COCAZ00010013BA1001M_001",
      "scene": "cwfx_index",
      "scene_name": "上市公司标准值口径",
      "metadata": {
        "knowledge_content": "营业利润行业均值",
        "knowledge_id": "COCAZ00010013BA1001M_001",
        "label_1_id": "cwfx_index",
        "backup_field1": "万元"
      }
    },
    {
      "kpi_name": "营业收入行业均值",
      "kpi_id": "COCAZ00010013BA1001M_002",
      "scene": "cwfx_index",
      "scene_name": "上市公司标准值口径",
      "metadata": {
        "knowledge_content": "营业收入行业均值",
        "knowledge_id": "COCAZ00010013BA1001M_002",
        "label_1_id": "cwfx_index",
        "backup_field1": "万元"
      }
    }
  ],
  "emp_id": "12056243",
  "sense_list": [
    {"sense": "cwfx_index"},
    {"sense": "ncma_index"}
  ],
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-72b"
  }
}
```

**sense_list 参数说明：**

- **不设置或设置为空列表** `[]`：允许查询所有口径（cwfx、cwfxkq、tj_ty、ncma、jg）
- **设置具体口径**：只允许查询指定口径，其他口径的指标会被过滤
  - 示例：`[{"sense": "cwfx_index"}, {"sense": "ncma_index"}]` - 只允许查询财务分析和管会口径
  - 示例：`[{"sense": "cwfx_index"}]` - 只允许查询财务分析口径
- **口径格式**：支持 `cwfx_index` 或 `cwfx` 两种格式（算子内部会自动标准化）

**custom_scenes 参数说明：**

支持传入自定义场景配置列表，每个元素包含以下字段：

| 字段名          | 类型   | 是否必填 | 说明                                                                      |
| --------------- | ------ | -------- | ------------------------------------------------------------------------- |
| `scene_id`      | string | 是       | 场景唯一标识（英文），用于匹配 mapped_indices 中的 scene 字段，如 `my_scene` |
| `scene_name`    | string | 是       | 场景显示名称                                                              |
| `functions`     | string | 是       | OpenAI Function Calling 格式的函数定义JSON字符串（key=函数名）              |
| `few_shots`     | string | 否       | 示例问答对JSON字符串（key=函数名）                                          |
| `system_prompt` | string | 是       | 系统提示词模板，支持变量 `{function_list}`, `{few_shots}` 等                |
| `user_prompt`   | string | 否       | 用户提示词模板，默认：用户问题：`{query_input}`\n参考指标：`{index_list}`\n回答： |

**custom_scenes 示例：**

```json
[
  {
    "scene_id": "my_custom_scene",
    "scene_name": "自定义场景",
    "functions": "{\"get_custom_data\": {\"type\": \"function\", \"function\": {\"name\": \"get_custom_data\", \"description\": \"自定义查询函数\", \"parameters\": {\"type\": \"object\", \"properties\": {\"param1\": {\"type\": \"string\", \"description\": \"参数1\"}, \"param2\": {\"type\": \"string\", \"description\": \"参数2\"}}, \"required\": [\"param1\"]}}}}",
    "few_shots": "{\"get_custom_data\": [{\"用户问题\": \"查询示例\", \"参考指标\": [\"指标A\"], \"回答\": {\"function\": \"get_custom_data\", \"parameters\": {\"param1\": \"value\"}}}]}",
    "system_prompt": "你是自定义场景专家。\n\n## 函数列表:\n{function_list}\n\n## 样例:\n{few_shots}"
  }
]
```

**输出参数：**

| 参数名            | 类型  | 说明                                       |
| ----------------- | ----- | ------------------------------------------ |
| `function_params` | array | 提取的函数参数列表，包含所有场景的函数调用 |

**function_params 结构说明：**

每个元素包含：

- `function`: 函数名称（如 get_index_cwfx）
- `arguments`: 函数参数字典（结构不固定，转字符串）
- `scene`: 该函数所属的场景标识（如 cwfx、cwfxkq等）

**function_params 结构（财务分析场景示例）：**

```json
[
  {
    "function": "get_index_cwfx",
    "arguments": "{\"kpi_name\": \"营业利润行业均值\", \"statis_dt\": \"20231231\", \"hy_name\": \"零售业\", \"cust_scale_name\": \"\", \"idx_val\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"万元\"}",
    "scene": "cwfx_index"
  }
]
```

**输出示例（多场景）：**

```json
{
  "function_params": [
    {
      "function": "get_index_cwfx",
      "arguments": "{\"kpi_name\": \"营业利润行业均值\", \"statis_dt\": \"20231231\", \"hy_name\": \"零售业\", \"cust_scale_name\": \"\", \"idx_val\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"万元\"}",
      "scene": "cwfx_index"
    }
  ]
}
```

#### 3.2.4 参数标准化算子

**算子名称：** `parameter_normalizer`

**功能说明：** 对提取的函数参数进行标准化处理，同时收集实体ID-名称映射关系并构建API请求参数。功能包括：日期格式标准化、行业/机构/客群ID映射、单位转换、实体映射收集、API请求构建（支持MDI和安鲸两种接口）。支持处理多场景的函数参数列表。

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                                     | 来源                         |
| ------------------- | ------ | -------- | ------ | -------- | -------------------------------------------------------- | ---------------------------- |
| `function_params`   | array  | 是       | 无     | -        | 函数参数列表（每个函数对象包含scene属性）                | 上游传入（来自函数调用算子） |
| `mapped_indices`    | array  | 是       | 无     | -        | 指标映射结果（包含kpi_name到kpi_id的映射，避免重复检索） | 上游传入（来自指标映射算子） |
| `emp_id`            | string | 是       | 无     | -        | 员工ID（用于权限控制）                                   | 本轮配置                     |
| `vector_store`      | json   | 否       | null   | -        | 向量检索库连接信息（可选，用于其他实体ID映射）           | 本轮配置                     |
| `index_config`      | json   | 是       | 无     | -        | 向量库索引（含名称和配置）                               | 本轮配置                     |
| `embedding_service` | json   | 否       | null   | -        | Embedding服务连接信息（可选，用于其他实体ID映射）        | 本轮配置                     |

**function_params 数组元素结构：**

| 字段名      | 类型   | 说明                                                 |
| ----------- | ------ | ---------------------------------------------------- |
| `function`  | string | 函数名称                                             |
| `arguments` | string | 函数参数（因为结构不固定，因此是将object转成string） |
| `scene`     | string | 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）                |

**mapped_indices 数组元素结构：**

| 字段名     | 类型   | 说明                         |
| ---------- | ------ | ---------------------------- |
| `kpi_name` | string | 标准指标名称                 |
| `kpi_id`   | string | 标准指标ID                   |
| `scene`    | string | 场景标识（可选）             |
| `metadata` | object | 指标元数据（包含单位等信息） |

**输入示例：**

```json
{
    "function_params": [
        {
            "function": "get_index_cwfxkq",
            "arguments": "{\"kpi_name\": [\"流动资产周转率客群均值\"], \"hy_name\": [\"通用设备制造业\"], \"cust_scale_name\": [\"中型\", \"小型\"], \"statis_dt\": \"20231231\", \"index_value_n\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"无\"}",
            "scene": "cwfxkq_index"
        }
    ],
    "mapped_indices": [
        {
            "kpi_name": "流动资产周转率客群均值",
            "kpi_id": "gd3c1762d0",
            "scene": "cwfxkq_index",
            "scene_name": "行内客户标准值口径",
            "score": 0.98,
            "metadata": {
                "statis_dt": "20250711",
                "knowledge_type": "INDEX",
                "doc_id": "CWFXKQ_INDEX_METADATA",
                "doc_name": "财务分析客群指标元数据",
                "is_valid": "1",
                "label_1_name": "财务分析客群指标查询",
                "label_1_id": "cwfxkq_index",
                "label_2_name": "客群指标",
                "label_2_id": "KQZB",
                "label_3_name": "None",
                "label_3_id": "None",
                "label_4_name": "None",
                "label_4_id": "None",
                "knowledge_id": "gd3c1762d0",
                "knowledge_content": "流动资产周转率客群均值",
                "knowledge_sup": "流动资产周转率客群均值",
                "knowledge_scope": "None",
                "search_method": "MDI",
                "data_source": "财报分析",
                "dep_name": "总行数管",
                "backup_field1": "元",
                "backup_field2": "None",
                "backup_field3": "None",
                "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
                "backup_field5": "None"
            }
        }
    ],
    "emp_id": "12056243",
    "vector_store": {
        "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
        "TRS_DATABASE_DB": "index_qa_db",
        "TRS_DATABASE_LICENSE": "xxxx"
    },
    "index_config": [
        {
            "index_name": "entity_mapping",
            "top_k": 5
        }
    ],
    "embedding_service": {
        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "AIIfcCptyGtwStmSvc",
        "ApiName": "bge-m3-fengxian-new"
    }
}
```

**输出参数：**

| 参数名             | 类型   | 说明                                                         |
| ------------------ | ------ | ------------------------------------------------------------ |
| `api_requests`     | array  | API请求参数列表（每个请求包含函数名称，便于追踪和调试）      |
| `entities_mapping` | string | 分类的ID-名称映射关系（按实体类型组织，用于结果反查。因为结构不固定，因此是将object转成string） |

**api_requests 数组元素结构：**

| 字段名         | 类型   | 说明                                                    |
| -------------- | ------ | ------------------------------------------------------- |
| `function`     | string | 函数名称（如 get_index_cwfx）                           |
| `request_type` | string | 接口类型（mdi 或 ggxx）                                 |
| `api_params`   | string | API接口参数（因为结构不固定，因此是将object转成string） |
| `scene`        | string | 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）                   |

**entities_mapping 结构：**

按实体类型分类的ID到名称的映射字典

**输出示例：**

`api_requests` 中每个元素的 `api_params` 字段为 JSON 字符串（与下游 index_query_caller 约定一致）。

```json
{
    "api_requests": [
      {
        "function": "get_index_cwfxkq",
        "request_type": "mdi",
        "api_params": "{\"mdiId\":\"COCAZ00010013BA1001M\",\"selectWD\":\"idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt\",\"selectDL\":\"000\",\"whereParam\":\"{\\\"idx_cd\\\":[\\\"gd3c1762d0\\\"],\\\"idx_dt\\\":[\\\"2023-12-31\\\"],\\\"idx_cd\\\":[\\\"HY001\\\"],\\\"cust_scale_name\\\":[\\\"中型\\\"]}\",\"orderBy\":\"\",\"limit\":\"\"}",
        "scene": "cwfxkq"
      }
    ],
    "entities_mapping": "{\"kpi\": {\"gd3c1762d0\": \"流动资产周转率客群均值\"}, \"industry\": {\"HY001\": \"通用设备制造业\"}, \"organization\": {}, \"customer_group\": {\"KQ001\": \"中型\"}, \"bank\": {}, \"department\": {}}"
  }
```

#### 3.2.5 查询调用算子

**算子名称：** `index_query_caller`

**功能说明：** 调用指标查询接口获取数据，支持MDI和安鲸两种接口，处理接口返回码、异常、权限判断，支持降级重试机制。对返回结果进行指标反查、筛选过滤、名称标准化处理。

**输入参数：**

| 参数名             | 类型    | 是否必填 | 默认值 | 取值范围 | 说明                                   | 来源                           |
| ------------------ | ------- | -------- | ------ | -------- | -------------------------------------- | ------------------------------ |
| `api_requests`     | array   | 是       | 无     | -        | API接口请求参数列表                    | 上游传入（来自参数标准化算子） |
| `entities_mapping` | string  | 否       | {}     | -        | 实体参数字典（用于结果反查和名称映射） | 上游传入（来自参数标准化算子） |
| `emp_id`           | string  | 是       | 无     | -        | 员工ID（权限控制和日志追踪）           | 本轮配置                       |
| `mdi_service`      | object  | 是       | 无     | -        | MDI ESF API服务配置                    | 本轮配置                       |
| `ggxx_service`     | object  | 是       | 无     | -        | 安鲸 ESF API服务配置                   | 本轮配置                       |
| `call_esf_url`     | string  | 是       | 无     | -        | ESF边车服务地址                        | 本轮配置                       |
| `max_retry`        | integer | 否       | 3      | 1-5      | 最大重试次数（用于日期降级）           | 本轮配置                       |
| `enable_fallback`  | boolean | 否       | true   | -        | 是否启用降级策略（日期回退）           | 本轮配置                       |

**mdi_service 结构：**

```json
{
  "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
  "source_sys_id": "03650004",
  "consumer_id": "05600004",
  "rule_name": "get_mdi_index",
  "token": "mdi_token_xxxx"
}
```

**ggxx_service 结构：**

```json
{
  "api_url": "http://esb.spdbbiz.com:7603/services/S120021485",
  "source_sys_id": "03650005",
  "consumer_id": "05600005",
  "rule_name": "get_ggxx_index",
  "token": "ggxx_token_yyyy"
}
```

**输入示例：**

```json
{
        "api_requests": [
        {
            "function": "get_index_cwfxkq",
            "request_type": "mdi",
            "api_params": "{\"mdiId\": \"COCAZ00010013BA1001M\", \"selectWD\": \"idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt\", \"selectDL\": \"000\", \"whereParam\": {\"idx_cd\":[\"COCAZ00010013BA1001M_001\"],\"idy_cd\":[\"HY001\"],\"cust_scale_name\":[\"小型\"],\"idx_dt\":[\"2023-12-31\"]}, \"orderBy\": \"\", \"limit\": \"\"}}",
            "scene": "cwfx_index"
        },
        {
            "function": "get_index_cwfxkq",
            "request_type": "ggxx",
            "api_params": "{\"indexId\": \"NCMA_001\", \"selectFields\": \"idx_name,idx_cd,branch_name,branch_cd,idx_dt\", \"queryConditions\": {\"idx_cd\": \"NCMA_001\", \"branch_cd\": \"BR001\", \"idx_dt\": \"2023-12-31\"}, \"orderBy\": \"\", \"limit\": 100}}",
            "scene": "ncma_index"
        }
        ],
        "entities_mapping": "{\"entities_mapping\": {\"index_dict\": {\"流动资产周转率客群均值\": \"COCAZ00010013BA1001M_001\", \"某管会指标\": \"NCMA_001\"}}}",
        "emp_id": "12056243",
        "mdi_service": {
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
            "source_sys_id": "03650004",
            "consumer_id": "05600004",
            "rule_name": "get_mdi_index",
            "token": "mdi_token_xxxx"
        },
        "ggxx_service": {
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021485",
            "source_sys_id": "03650005",
            "consumer_id": "05600005",
            "rule_name": "get_ggxx_index",
            "token": "ggxx_token_yyyy"
        },
        "call_esf_url": "http://localhost:8080",
        "max_retry": 3,
        "enable_fallback": True
    }
```

**输出参数：**

| 参数名         | 类型  | 说明                                               |
| -------------- | ----- | -------------------------------------------------- |
| `query_result` | array | 经过指标反查、筛选过滤、名称标准化后的查询结果列表 |

**query_result 数组元素结构：**

| 字段名         | 类型   | 说明                                                         |
| -------------- | ------ | ------------------------------------------------------------ |
| `request_type` | string | 接口类型（mdi/ggxx）                                         |
| `scene`        | string | 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）                        |
| `data`         | array  | 标准化后的数据列表，字段名已映射为中文（如"指标名"、"指标值"等），（因为结构不固定，因此是将object转成string） |

**说明：**

- 算子内部会根据 `entities_mapping` 参数进行指标反查，将指标ID映射回指标名称
- 根据不同场景对字段进行标准化映射（如 `idx_name` → `指标名`，`COCAZ00010013BA1001M` → `指标值`）
- 自动过滤无效数据（如指标值为 null 的记录）
- 支持 Mock 模式，通过环境变量 `USE_MOCK=true` 启用（默认启用，方便测试）

**输出示例：**

```json
{
  "code": 200,
  "msg": "success",
  "data": {
    "query_result": [
      {
        "request_type": "mdi",
        "scene": "cwfx",
        "data": "[{\"kpi_name\":\"流动资产周转率客群均值\",\"kpi_value\":\"2.35%\",\"industry_name\":\"通用设备制造业\",\"cust_scale_name\":\"中型\",\"statis_dt\":\"2024-12-31\"},{\"kpi_name\":\"流动资产周转率客群均值\",\"kpi_value\":\"2.78%\",\"industry_name\":\"通用设备制造业\",\"cust_scale_name\":\"中型\",\"statis_dt\":\"2023-12-31\"}]"
      },
      {
        "request_type": "ggxx",
        "scene": "ncma",
        "data": "[]"
      }
    ]
  }
}
```

#### 3.2.6 结果格式化算子

**算子名称：** `result_formatter`

**功能说明：** 根据指标查询结果调用LLM模型生成自然语言回答，并在答案后附带渲染的表格内容。输出格式与 `answer_aggregator` 完全一致，可直接作为最终响应返回。

**输入参数：**

| 参数名             | 类型   | 是否必填 | 默认值 | 说明                           | 来源                         |
| ------------------ | ------ | -------- | ------ | ------------------------------ | ---------------------------- |
| `rewritten_query`  | string | 否       | 无     | 重写后的问题                   | 上游传入（来自重写扩展算子） |
| `expanded_queries` | array  | 否       | 无     | 扩展后的问题                   | 上游传入（来自重写扩展算子） |
| `messages`         | array  | 是       | 无     | 原始输入（支持多轮会话）       | 上游传入（来自用户原始对话） |
| `query_result`     | array  | 是       | 无     | 指标检索结果，用于最终答案生成 | 上游传入（来自查询调用算子） |
| `llm_service`      | json   | 是       | 无     | LLM 调用配置，用于生成最终答案 | 本轮配置                     |

**index_query_result 数组元素结构：**

| 字段名         | 类型   | 说明                                                         |
| -------------- | ------ | ------------------------------------------------------------ |
| `request_type` | string | 接口类型（mdi/ggxx）                                         |
| `scene`        | string | 场景标识（ncma_index/cwfx_index/cwfxkq_index/jg_index/tj_ty_index） |
| `data`         | string | 标准化后的数据                                               |

**输入示例：**

```json
{
  "rewritten_query": "2023年设备制造业小型企业的流动资产客群均值是多少？",
  "expanded_queries": [],
  "messages": [
    {
      "role": "user",
      "content": "2024年设备制造业大型企业流动资产客群均值是多少？"
    }
  ],
  "query_result": [
    {
      "request_type": "mdi",
      "scene": "cwfx",
      "data": "[{\"kpi_name\":\"流动资产周转率客群均值\",\"kpi_value\":\"100万元\",\"industry_name\":\"通用设备制造业\",\"cust_scale_name\":\"小型\",\"statis_dt\":\"2023-12-31\"}]"
    }
  ],
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-72b"
  }
}
```

**输出参数：**

| 参数名    | 类型   | 说明                                 |
| --------- | ------ | ------------------------------------ |
| `id`      | string | 响应唯一 ID                          |
| `object`  | string | 响应对象类型，固定为 chat.completion |
| `model`   | string | 本次调用使用的模型名称               |
| `choices` | array  | 回答内容列表                         |
| `usage`   | object | Token 使用统计                       |

**choices 数组元素结构：**

| 字段名          | 类型   | 说明                               |
| --------------- | ------ | ---------------------------------- |
| `index`         | int    | 当前回答项的下标                   |
| `message`       | object | 回答主体内容                       |
| `finish_reason` | string | 回答结束原因（如 stop = 正常结束） |

**message 对象结构：**

| 字段名      | 类型   | 说明                                               |
| ----------- | ------ | -------------------------------------------------- |
| `role`      | string | 角色，固定为 assistant                             |
| `content`   | string | LLM生成的自然语言答案（包含表格的Markdown格式）    |
| `reference` | array  | 参考文档列表（可为空，指标查询场景可不填充此字段） |

**usage 对象结构：**

| 字段名              | 类型 | 说明                      |
| ------------------- | ---- | ------------------------- |
| `prompt_tokens`     | int  | 本次请求消耗的提示Token数 |
| `completion_tokens` | int  | 模型生成的Token数         |
| `total_tokens`      | int  | 提示和生成Token总数       |

**输出示例：**

```json
{
  "id": "chatcmpl-9f8e2b1d-4a3c-4f5e-8b9a-1c2d3e4f5a6b",
  "object": "chat.completion",
  "model": "qwen2.5-72b",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "根据查询结果，2023年通用设备制造业小型企业的流动资产周转率客群均值为100万元。\n\n以下是详细数据：\n\n| 指标名称 | 指标值 | 行业名称 | 客群规模 | 统计日期 |\n| --- | --- | --- | --- | --- |\n| 流动资产周转率客群均值 | 100万元 | 通用设备制造业 | 小型 | 2023-12-31 |",
        "reference": []
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 256,
    "completion_tokens": 128,
    "total_tokens": 384
  }
}
```

**说明：**

- 算子内部首先将查询结果转换为Markdown表格
- 然后调用LLM模型，将用户问题和表格数据作为上下文生成自然语言回答
- LLM生成的回答会自动在文本后附带表格内容
- `reference` 字段可以为空（指标查询场景不需要文档引用）
- 输出格式与 `answer_aggregator` 完全一致，可直接返回给用户

#### 3.2.7 勾稽关系查询算子

**算子名称：** `articulation_retriever`

**功能说明：** 使用指标映射算子返回的指标映射结果，然后根据指标，查询其勾稽关系（查询是否存在父类指标和子类指标，如果存在则以树状形式返回）

### 3.3 多模态与分析算子

#### 3.3.1 文生图算子

**算子名称：** `image_generator`

**功能说明：** 根据自然语言指令生成符合语义描述的图像内容，作为文本问答的补充表达方式。支持中文指令输入，可选风格控制（示意图、流程图、写实、插画等），可输出多分辨率、多风格结果。

**输出格式说明：**

- `url` 模式：生成的图像将自动上传至配置的对象存储服务（如 S3、阿里云OSS、MinIO等），返回对象存储中的文件路径（不含域名和bucket）。适用于需要持久化存储和分享的场景。
- `base64` 模式：图像以 Base64 编码格式直接返回，适用于即时展示或临时使用的场景。

**输入参数：**

| 参数名               | 类型   | 是否必填 | 默认值    | 取值范围                                                | 说明                                                     | 来源      |
| -------------------- | ------ | -------- | --------- | ------------------------------------------------------- | -------------------------------------------------------- | -------------- |
| `prompt`             | string | 是       | 无        | -                                                       | 图像描述（中文或英文）                                     | 本轮配置 |
| `style`              | string | 否       | "default" | default/diagram/flowchart/realistic/illustration/sketch | 图像风格                                                   | 本轮配置       |
| `resolution`         | string | 否       | "512x512" | 256x256/512x512/1024x1024/1024x768/768x1024         | 输出分辨率                                                   | 本轮配置       |
| `output_format`      | string | 否       | "url"     | url/base64                                              | 输出格式                                                   | 本轮配置       |
| `num_images`         | int    | 否       | 1         | 1-4                                                     | 生成图像数量                                               | 本轮配置       |
| `num_inference_steps` | int    | 否       | 1      | 1-100                                                   | 推理步数（可选，步数越多质量越高但速度越慢，默认值为1） | 本轮配置       |
| `image_service`      | json   | 是       | 无        | -                                                       | 图像生成服务配置                                           | 本轮配置       |
| `storage_service`    | json   | 否       | 无        | -                                                       | 对象存储服务配置（output_format为url时必填）                   | 本轮配置       |

**image_service 结构：**

```json
{
  "base_url": "https://api.xxx.com/v1/images/generations",
  "api_key": "sk-xxxx",
  "model_name": "dall-e-3"
}
```

**storage_service 结构：**

```json
{ 
  "endpoint": "https://s3.cn-north-1.amazonaws.com.cn",
  "access_key": "your-access-key",
  "secret_key": "your-secret-key",
  "bucket_name": "znwd-images",
  "image_path": "generated/images/",
  "secure": true
}
```

| 字段名        | 类型    | 是否必填 | 说明                                                    |
| ------------- | ------- | -------- | ------------------------------------------------------- |
| `endpoint`    | string  | 是       | 对象存储服务地址                                        |
| `access_key`  | string  | 是       | 访问密钥                                                |
| `secret_key`  | string  | 是       | 访问密钥                                                |
| `bucket_name` | string  | 是       | 存储桶名称                                              |
| `image_path`  | string  | 否       | 图像存储路径前缀，默认为空（根目录）                    |
| `secure`      | boolean | 否       | 是否使用HTTPS，默认为true                               |

**输入示例：**

```json
{
  "prompt": "请生成一张银行贷款审批流程的示意图，包含申请、审核、放款三个主要步骤",
  "style": "flowchart",
  "resolution": "1024x768",
  "output_format": "url",
  "num_images": 1,
  "image_service": {
    "base_url": "https://api.xxx.com/v1/images/generations",
    "api_key": "sk-xxxx",
    "model_name": "dall-e-3"
  },
  "storage_service": {
    "endpoint": "https://s3.cn-north-1.amazonaws.com.cn",
    "access_key": "your-access-key",
    "secret_key": "your-secret-key",
    "bucket_name": "znwd-images",
    "image_path": "generated/images/",
    "secure": true
  }
}
```

**输出参数：**

| 参数名            | 类型   | 说明                                     |
| ----------------- | ------ | ---------------------------------------- |
| `images`          | array  | 生成的图像列表                           |
| `generation_info` | object | 生成信息（包含使用的参数、耗时、token等） |

**images 数组元素结构：**

| 字段名          | 类型   | 说明                                                         |
| --------------- | ------ | ------------------------------------------------------------ |
| `image_path`    | string | 对象存储路径（output_format为url时返回，上传至对象存储后的文件路径，不含域名和bucket） |
| `image_base64`  | string | Base64编码图像数据（output_format为base64时返回）             |
| `image_format`  | string | 图像格式（png/jpg/webp）                                      |
| `revised_prompt`| string | 模型优化后的提示词（如有）                                    |

**输出示例：**

```json
{
  "images": [
    {
      "image_path": "generated/images/img_20250128_101530_a1b2c3d4.png",
      "image_base64": "",
      "image_format": "png",
      "revised_prompt": "A flowchart diagram showing bank loan approval process with three main steps: application submission, review and approval, and loan disbursement, in a clean professional style"
    }
  ],
  "generation_info": {
    "model": "dall-e-3",
    "style": "flowchart",
    "resolution": "1024x768",
    "created_at": "2025-01-28T10:30:00Z",
    "duration_ms": 3500
  }
}
```

**使用场景：**

1. **图文混合回答**：在文字回答后附带解释性配图，增强用户理解
2. **流程介绍回答场景**：生成业务流程图、操作示意图
3. **概念可视化**：将抽象概念转化为直观图像

#### 3.3.2 命名实体识别算子

**算子名称：** `ner_extractor`

**功能说明：** 从文本中抽取可被检索、关联、统计的关键实体信息。支持通用实体类型（人名、机构名、地点、时间、金额、编号）以及自定义业务实体（资产、系统名、项目名等）。支持实体位置标注和出现频次统计，结果可直接作为检索增强信号或 Function Call 参数来源。

**与 entity_extractor 算子的关系：**

- `entity_extractor`：专用于指标问答场景，提取指标名、时间、行业、机构等金融业务实体，输出结构固定
- `ner_extractor`：通用命名实体识别，支持更广泛的实体类型，输出结构灵活，可配置

**输入参数：**

| 参数名             | 类型    | 是否必填 | 默认值                              | 取值范围 | 说明                                   | 来源       |
| ------------------ | ------- | -------- | ----------------------------------- | -------- | -------------------------------------- | ---------- |
| `text`             | string  | 是       | 无                                  | -        | 待抽取的文本内容                       | 上游传入   |
| `entity_types`     | array   | 否       | ["PER","ORG","LOC","TIME","MONEY"] | -        | 需要识别的实体类型列表                 | 本轮配置   |
| `custom_entities`  | array   | 否       | []                                  | -        | 自定义业务实体配置                     | 本轮配置   |
| `return_positions` | boolean | 否       | true                                | -        | 是否返回实体位置信息                   | 本轮配置   |
| `return_frequency` | boolean | 否       | true                                | -        | 是否返回出现频次                       | 本轮配置   |
| `return_context`   | boolean | 否       | false                               | -        | 是否返回实体上下文                     | 本轮配置   |
| `context_window`   | int     | 否       | 20                                  | 5-50     | 上下文窗口大小（字符数）               | 本轮配置   |
| `llm_service`      | json    | 是       | 无                                  | -        | LLM服务连接信息                        | 本轮配置   |

**entity_types 预定义类型：**

| 类型标识 | 类型名称 | 说明                                         |
| -------- | -------- | -------------------------------------------- |
| `PER`    | 人名     | 人物姓名，如：张三、李四                     |
| `ORG`    | 机构名   | 组织机构名称，如：浦发银行、阿里巴巴         |
| `LOC`    | 地点     | 地理位置名称，如：上海市、长三角地区         |
| `TIME`   | 时间     | 时间表达式，如：2024年、上个月、第三季度     |
| `MONEY`  | 金额     | 金额数值，如：100万元、5000美元              |
| `NUM`    | 编号     | 各类编号，如：身份证号、合同编号、订单号     |
| `PRODUCT`| 产品     | 产品名称，如：信用卡、理财产品               |
| `EVENT`  | 事件     | 事件名称，如：年度报告、股东大会             |
| `KPI`  | 指标     | 指标名称，如：营业收入、净利润               |


**custom_entities 结构：**

```json
[
  {
    "type_id": "ASSET",
    "type_name": "资产类型",
    "examples": [
      {"item": "固定资产"}, 
      {"item""流动资产"}, 
      {"item""无形资产"}
    ],
    "description": "企业资产分类"
  },
  {
    "type_id": "SYSTEM",
    "type_name": "系统名称",
    "examples": [
      {"item": "OA系统"}, 
      {"item": "CRM系统"}, 
      {"item": "核心系统"}
    ],
    "description": "企业内部系统名称"
  }
]
```

**输入示例：**

```json
{
  "text": "2024年第三季度，浦发银行上海分行的张经理负责处理了一笔500万元的企业贷款申请，涉及固定资产抵押。该笔贷款已于2024年10月15日完成审批。",
  "entity_types": ["PER", "ORG", "LOC", "TIME", "MONEY"],
  "custom_entities": [
    {
      "type_id": "ASSET",
      "type_name": "资产类型",
      "examples": [
        {"item": "固定资产"}, 
        {"item": "流动资产"}, 
        {"item": "无形资产"}
      ],
      "description": "企业资产分类"
    }
  ],
  "return_positions": true,
  "return_frequency": true,
  "return_context": true,
  "context_window": 20,
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  }
}
```

**输出参数：**

| 参数名          | 类型  | 说明                           |
| --------------- | ----- | ------------------------------ |
| `entities`      | array | 识别出的实体列表               |
| `entity_summary`| object| 实体统计摘要（按类型分组计数） |

**entities 数组元素结构：**

| 字段名         | 类型   | 说明                                           |
| -------------- | ------ | ---------------------------------------------- |
| `text`         | string | 实体文本                                       |
| `type`         | string | 实体类型标识                                   |
| `type_name`    | string | 实体类型名称                                   |
| `start_offset` | int    | 起始位置（字符偏移，return_positions=true时）  |
| `end_offset`   | int    | 结束位置（字符偏移，return_positions=true时）  |
| `frequency`    | int    | 出现频次（return_frequency=true时）            |
| `context`      | string | 实体上下文（return_context=true时）            |
| `confidence`   | float  | 置信度（0-1）                                  |

**输出示例：**

```json
{
  "entities": [
    {
      "text": "2024年第三季度",
      "type": "TIME",
      "type_name": "时间",
      "start_offset": 0,
      "end_offset": 9,
      "frequency": 1,
      "context": "2024年第三季度，浦发银行上海分行",
      "confidence": 0.98
    },
    {
      "text": "浦发银行",
      "type": "ORG",
      "type_name": "机构名",
      "start_offset": 10,
      "end_offset": 14,
      "frequency": 1,
      "context": "季度，浦发银行上海分行的张经理",
      "confidence": 0.99
    },
    {
      "text": "上海分行",
      "type": "ORG",
      "type_name": "机构名",
      "start_offset": 14,
      "end_offset": 18,
      "frequency": 1,
      "context": "浦发银行上海分行的张经理负责",
      "confidence": 0.97
    },
    {
      "text": "张经理",
      "type": "PER",
      "type_name": "人名",
      "start_offset": 19,
      "end_offset": 22,
      "frequency": 1,
      "context": "上海分行的张经理负责处理了",
      "confidence": 0.95
    },
    {
      "text": "500万元",
      "type": "MONEY",
      "type_name": "金额",
      "start_offset": 28,
      "end_offset": 33,
      "frequency": 1,
      "context": "处理了一笔500万元的企业贷款",
      "confidence": 0.99
    },
    {
      "text": "固定资产",
      "type": "ASSET",
      "type_name": "资产类型",
      "start_offset": 42,
      "end_offset": 46,
      "frequency": 1,
      "context": "贷款申请，涉及固定资产抵押。该笔",
      "confidence": 0.96
    },
    {
      "text": "2024年10月15日",
      "type": "TIME",
      "type_name": "时间",
      "start_offset": 55,
      "end_offset": 66,
      "frequency": 1,
      "context": "该笔贷款已于2024年10月15日完成审批。",
      "confidence": 0.99
    }
  ],
  "entity_summary": {
    "TIME": 2,
    "ORG": 2,
    "PER": 1,
    "MONEY": 1,
    "ASSET": 1
  }
}
```

**使用场景：**

1. **检索增强**：提取实体作为检索关键词，提升召回精度
2. **问题拆解**：识别多个实体后分别处理，支持复杂问题分解
3. **Function Call 参数来源**：将识别的实体作为下游 API 调用的参数

#### 3.3.3 文本分析算子

**算子名称：** `text_analyzer`

**功能说明：** 对文本进行深层语言学与语义分析，为检索和生成提供基础信号。支持分词、词性标注、关键词提取、主题识别、意图识别，可选情感/风险倾向分析。输出结果可作为意图识别、问题改写的辅助输入。

**输入参数：**

| 参数名           | 类型   | 是否必填 | 默认值 | 取值范围                                                   | 说明                         | 来源<br> |
| ---------------- | ------ | -------- | ------ | ---------------------------------------------------------- | ---------------------------- | -------- |
| `text`           | string | 是       | 无     | -                                                          | 待分析的文本内容             | 上游传入 |
| `analysis_types` | array  | 是       | 无     | tokenization/pos_tagging/keywords/topic/intent/sentiment/risk | 分析类型列表                 | 本轮配置 |
| `top_k_keywords` | int    | 否       | 10     | 1-50                                                       | 关键词提取数量               | 本轮配置 |
| `topic_options`  | array  | 否       | []     | -                                                          | 主题候选列表（为空则自动识别） | 本轮配置 |
| `intent_options` | array  | 否       | []     | -                                                          | 意图候选列表（为空则自动识别） | 本轮配置 |
| `llm_service`    | json   | 是       | 无     | -                                                          | LLM服务连接信息              | 本轮配置 |

**analysis_types 可选值说明：**

| 类型标识       | 类型名称   | 说明                             | 是否需要LLM |
| -------------- | ---------- | -------------------------------- | ----------- |
| `tokenization` | 分词       | 将文本切分为词语序列             | 否          |
| `pos_tagging`  | 词性标注   | 为每个词标注词性（名词、动词等） | 否          |
| `keywords`     | 关键词提取 | 提取文本关键词及权重             | 是          |
| `topic`        | 主题识别   | 识别文本所属主题类别             | 是          |
| `intent`       | 意图识别   | 识别用户意图                     | 是          |
| `sentiment`    | 情感分析   | 分析文本情感倾向（正面/负面/中性） | 是          |
| `risk`         | 风险分析   | 识别文本中的风险信号             | 是          |

**topic_options 示例：**

```json
[
  {"option": "贷款业务"}, 
  {"option": "理财产品"}, 
  {"option": "账户管理"}, 
  {"option": "风险控制"}, 
  {"option": "合规监管"}, 
  {"option": "其他"}
]
```

**intent_options 示例：**

```json
[
  {"option": "查询信息"}, 
  {"option": "办理业务"}, 
  {"option": "投诉建议"}, 
  {"option": "咨询问题"}, 
  {"option": "其他"}
]
```

**输入示例：**

```json
{
  "text": "我想了解一下你们银行的信用卡分期手续费是怎么计算的，最近有什么优惠活动吗？",
  "analysis_types": ["tokenization", "pos_tagging", "keywords", "topic", "intent", "sentiment"],
  "top_k_keywords": 5,
  "topic_options": [
    {"option": "信用卡业务"}, 
    {"option": "贷款业务"}, 
    {"option": "理财产品"}, 
    {"option": "账户管理"}, 
    {"option": "其他"}
  ],
  "intent_options": [
    {"option": "查询信息"}, 
    {"option": "办理业务"}, 
    {"option": "投诉建议"}, 
    {"option": "咨询问题"}, 
    {"option": "其他"}
  ],
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  }
}
```

**输出参数：**

| 参数名      | 类型   | 说明                                         |
| ----------- | ------ | -------------------------------------------- |
| `tokens`    | array  | 分词结果（analysis_types含tokenization时）   |
| `pos_tags`  | array  | 词性标注结果（analysis_types含pos_tagging时） |
| `keywords`  | array  | 关键词及权重（analysis_types含keywords时）   |
| `topic`     | object | 主题识别结果（analysis_types含topic时）      |
| `intent`    | object | 意图识别结果（analysis_types含intent时）     |
| `sentiment` | object | 情感分析结果（analysis_types含sentiment时）  |
| `risk`      | object | 风险分析结果（analysis_types含risk时）       |

**tokens 数组元素结构：**

| 字段名  | 类型   | 说明     |
| ------- | ------ | -------- |
| `token` | string | 分词结果 |

**pos_tags 数组元素结构：**

| 字段名  | 类型   | 说明                                 |
| ------- | ------ | ------------------------------------ |
| `token` | string | 词语                                 |
| `pos`   | string | 词性标签（n名词/v动词/a形容词等）    |
| `pos_name` | string | 词性名称                          |

**keywords 数组元素结构：**

| 字段名    | 类型   | 说明              |
| --------- | ------ | ----------------- |
| `keyword` | string | 关键词            |
| `weight`  | float  | 权重（0-1）       |
| `pos`     | string | 关键词词性（可选）|

**topic 结构：**

| 字段名       | 类型   | 说明                 |
| ------------ | ------ | -------------------- |
| `label`      | string | 主题标签             |
| `confidence` | float  | 置信度（0-1）        |
| `candidates` | array  | 候选主题及置信度列表 |

**intent 结构：**

| 字段名       | 类型   | 说明                 |
| ------------ | ------ | -------------------- |
| `label`      | string | 意图标签             |
| `confidence` | float  | 置信度（0-1）        |
| `candidates` | array  | 候选意图及置信度列表 |

**sentiment 结构：**

| 字段名       | 类型   | 说明                              |
| ------------ | ------ | --------------------------------- |
| `label`      | string | 情感标签（positive/negative/neutral） |
| `confidence` | float  | 置信度（0-1）                     |
| `score`      | float  | 情感得分（-1到1，负数为负面）     |

**risk 结构：**

| 字段名       | 类型   | 说明                           |
| ------------ | ------ | ------------------------------ |
| `has_risk`   | boolean| 是否存在风险信号               |
| `risk_labels`| array  | 风险标签列表（如：涉政、敏感词等） |
| `confidence` | float  | 置信度（0-1）                  |

**输出示例：**

```json
{
  "tokens": [
    {"token": "我"},
    {"token": "想"},
    {"token": "了解"},
    {"token": "一下"},
    {"token": "你们"},
    {"token": "银行"},
    {"token": "的"},
    {"token": "信用卡"},
    {"token": "分期"},
    {"token": "手续费"},
    {"token": "是"},
    {"token": "怎么"},
    {"token": "计算"},
    {"token": "的"},
    {"token": "，"},
    {"token": "最近"},
    {"token": "有"},
    {"token": "什么"},
    {"token": "优惠"},
    {"token": "活动"},
    {"token": "吗"},
    {"token": "？"}
  ],
  "pos_tags": [
    {"token": "我", "pos": "r", "pos_name": "代词"},
    {"token": "想", "pos": "v", "pos_name": "动词"},
    {"token": "了解", "pos": "v", "pos_name": "动词"},
    {"token": "一下", "pos": "m", "pos_name": "数量词"},
    {"token": "你们", "pos": "r", "pos_name": "代词"},
    {"token": "银行", "pos": "n", "pos_name": "名词"},
    {"token": "的", "pos": "u", "pos_name": "助词"},
    {"token": "信用卡", "pos": "n", "pos_name": "名词"},
    {"token": "分期", "pos": "v", "pos_name": "动词"},
    {"token": "手续费", "pos": "n", "pos_name": "名词"},
    {"token": "是", "pos": "v", "pos_name": "动词"},
    {"token": "怎么", "pos": "r", "pos_name": "代词"},
    {"token": "计算", "pos": "v", "pos_name": "动词"},
    {"token": "的", "pos": "u", "pos_name": "助词"},
    {"token": "最近", "pos": "t", "pos_name": "时间词"},
    {"token": "有", "pos": "v", "pos_name": "动词"},
    {"token": "什么", "pos": "r", "pos_name": "代词"},
    {"token": "优惠", "pos": "a", "pos_name": "形容词"},
    {"token": "活动", "pos": "n", "pos_name": "名词"}
  ],
  "keywords": [
    {"keyword": "信用卡", "weight": 0.95, "pos": "n"},
    {"keyword": "分期", "weight": 0.88, "pos": "v"},
    {"keyword": "手续费", "weight": 0.85, "pos": "n"},
    {"keyword": "优惠活动", "weight": 0.72, "pos": "n"},
    {"keyword": "计算", "weight": 0.65, "pos": "v"}
  ],
  "topic": {
    "label": "信用卡业务",
    "confidence": 0.94,
    "candidates": [
      {"label": "信用卡业务", "confidence": 0.94},
      {"label": "其他", "confidence": 0.06}
    ]
  },
  "intent": {
    "label": "咨询问题",
    "confidence": 0.89,
    "candidates": [
      {"label": "咨询问题", "confidence": 0.89},
      {"label": "查询信息", "confidence": 0.11}
    ]
  },
  "sentiment": {
    "label": "neutral",
    "confidence": 0.85,
    "score": 0.1
  }
}
```

**使用场景：**

1. **辅助问题改写**：基于关键词和主题信息进行问题改写和扩展
2. **辅助意图识别**：提供文本特征作为意图判断的辅助输入
3. **检索优化**：利用分词和关键词提取结果优化检索策略
4. **内容审核**：通过情感分析和风险分析识别异常内容

#### 3.3.4 文档元信息查询算子

**算子名称：** `doc_meta_searcher`

**功能说明：** 通过 Function Call 查询知识库文档的元信息，解决文档列举、资产统计等类别问题。支持按多维度条件（知识专栏、所属部门、时间范围、文档类型、分类标签）查询文档数量、文档列表和统计信息，为知识盘点和资产治理提供数据支持。

**输入参数：**

| 参数名            | 类型   | 是否必填 | 默认值 | 取值范围                                          | 说明                                                 | 来源<br> |
| ----------------- | ------ | -------- | ------ | ------------------------------------------------- | ---------------------------------------------------- | -------- |
| `messages`        | array  | 否       | []     | -                                                 | 历史对话消息（用于上下文理解）                       | 上游传入 |
| `fn_name`         | string | 是       | 无     | get_knowledge_stats<br>list_knowledge_by_category | 调用的函数名称                                       | 本轮配置 |
| `state_args`      | object | 是       | 无     | -                                                 | 查询条件参数                                         | 本轮配置 |
| `category_args`   | object | 否       | {}     | -                                                 | 分类查询参数（仅list_knowledge_by_category函数需要） | 本轮配置 |
| `goldendb_config` | object | 是       | 无     | -                                                 | GoldenDB数据库连接配置                               | 本轮配置 |
| `llm_service`     | json   | 否       | 无     | -                                                 | LLM服务连接信息（用于智能参数解析，可选）            | 本轮配置 |

**state_args 结构说明：**

| 字段名               | 类型   | 是否必填 | 默认值 | 说明                   |
| -------------------- | ------ | -------- | ------ | ---------------------- |
| `brand_prefix`       | string | 否       | 无     | 知识专栏名称           |
| `department`         | string | 否       | 无     | 所属部门               |
| `start_time`         | string | 否       | 无     | 起始时间（yyyy-MM-dd） |
| `end_time`           | string | 否       | 无     | 结束时间（yyyy-MM-dd） |
| `file_type`          | string | 否       | 无     | 文件类型（如.docx）    |
| `knowledge_base_id`  | string | 是       | 无     | 知识库ID               |

**category_args 结构说明：**

| 字段名     | 类型   | 是否必填 | 默认值 | 说明                                         |
| ---------- | ------ | -------- | ------ | -------------------------------------------- |
| `category` | string | 是       | 无     | 分类标签（制度/行业/案例/产品/流程）         |
| `limit`    | int    | 否       | 10     | 返回结果数量限制                             |

**goldendb_config 结构说明：**

| 字段名               | 类型    | 是否必填 | 默认值 | 说明                               |
| -------------------- | ------- | -------- | ------ | ---------------------------------- |
| `host`               | string  | 是       | 无     | 数据库主机地址                     |
| `port`               | int     | 是       | 无     | 数据库端口                         |
| `database`           | string  | 是       | 无     | 数据库名称                         |
| `user`               | string  | 是       | 无     | 数据库用户名                       |
| `password`           | string  | 是       | 无     | 数据库密码                         |
| `password_is_base64` | boolean | 否       | false  | 密码是否为Base64编码               |

**输入示例（知识列举）：**

```json
{
  "messages": [
    {
      "role": "user",
      "content": "帮我查一下数智普惠专栏在2025年有哪些行业类的文档？"
    }
  ],
  "fn_name": "list_knowledge_by_category",
  "state_args": {
    "brand_prefix": "数智普惠",
    "department": "总行普惠金融部",
    "start_time": "2025-01-01",
    "end_time": "2025-12-31",
    "file_type": ".docx",
    "knowledge_base_id": "66da7a5d-8151-4938-951a-683989135606"
  },
  "category_args": {
    "category": "行业",
    "limit": 3
  },
  "goldendb_config": {
    "host": "21.36.14.105",
    "port": 8888,
    "database": "applet_backend",
    "user": "kep",
    "password": "a2VwQDEyMzQ1Ng==",
    "password_is_base64": true
  }
}
```

**输入示例（知识统计）：**

```json
{
  "messages": [
    {
      "role": "user",
      "content": "统计一下数智普惠专栏2025年的文档数量分布情况"
    }
  ],
  "fn_name": "get_knowledge_stats",
  "state_args": {
    "brand_prefix": "数智普惠",
    "department": "总行普惠金融部",
    "start_time": "2025-01-01",
    "end_time": "2025-12-31",
    "file_type": ".docx",
    "knowledge_base_id": "66da7a5d-8151-4938-951a-683989135606"
  },
  "category_args": {},
  "goldendb_config": {
    "host": "21.36.14.105",
    "port": 8888,
    "database": "applet_backend",
    "user": "kep",
    "password": "a2VwQDEyMzQ1Ng==",
    "password_is_base64": true
  }
}
```

**输出参数：**

| 参数名   | 类型   | 说明                   |
| -------- | ------ | ---------------------- |
| `code`   | int    | 响应状态码（200为成功）|
| `msg`    | string | 响应消息               |
| `data`   | object | 查询结果数据           |

**data 对象结构：**

| 字段名            | 类型    | 说明                                     |
| ----------------- | ------- | ---------------------------------------- |
| `success`         | boolean | 查询是否成功                             |
| `called_function` | string  | 实际调用的函数名称                       |
| `reasoning`       | string  | 查询推理类型（list_content/stats_data）  |
| `retrieved_items` | array   | 检索到的文档列表（list函数返回）         |
| `stats_summary`   | object  | 统计摘要信息（stats函数返回）            |

**retrieved_items 数组元素结构（list_knowledge_by_category 函数）：**

| 字段名      | 类型   | 说明                     |
| ----------- | ------ | ------------------------ |
| `doc_id`    | string | 文档ID                   |
| `doc_name`  | string | 文档名称                 |
| `meta_data` | string | 文档元数据（JSON字符串） |

**stats_summary 对象结构（get_knowledge_stats 函数）：**

| 字段名             | 类型   | 说明                         |
| ------------------ | ------ | ---------------------------- |
| `total_docs`       | int    | 文档总数                     |
| `by_category`      | object | 按分类统计（分类:数量）      |
| `by_file_type`     | object | 按文件类型统计（类型:数量）  |
| `by_department`    | object | 按部门统计（部门:数量）      |
| `time_range`       | object | 时间范围统计                 |

**输出示例（知识列举）：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "success": true,
    "called_function": "list_knowledge_by_category",
    "reasoning": "list_content",
    "stats_summary": [], 
    "retrieved_items": [
      {
        "doc_id": "66da7a5d-8151-4938-951a-683989135606",
        "doc_name": "制造业行业分析报告2025",
        "meta_data": "{\"category\": \"行业\", \"department\": \"总行普惠金融部\", \"create_time\": \"2025-03-15\", \"file_type\": \".docx\", \"file_size\": \"2.5MB\", \"author\": \"张三\"}"
      },
      {
        "doc_id": "77ea8b6e-9262-5a49-a62b-794a89246717",
        "doc_name": "零售业市场调研报告",
        "meta_data": "{\"category\": \"行业\", \"department\": \"总行普惠金融部\", \"create_time\": \"2025-05-20\", \"file_type\": \".docx\", \"file_size\": \"1.8MB\", \"author\": \"李四\"}"
      },
      {
        "doc_id": "88fb9c7f-a373-6b5a-b73c-8a5b9a357828",
        "doc_name": "农业行业发展趋势分析",
        "meta_data": "{\"category\": \"行业\", \"department\": \"总行普惠金融部\", \"create_time\": \"2025-08-10\", \"file_type\": \".docx\", \"file_size\": \"3.2MB\", \"author\": \"王五\"}"
      }
    ]
  }
}
```

**输出示例（知识统计）：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "success": true,
    "called_function": "get_knowledge_stats",
    "reasoning": "stats_data",
    "stats_summary": [
      {
        "knowledge_type": "total",
        "type_count": 493
      },
      {
        "knowledge_type": "行业",
        "type_count": 493
      },
      {
        "knowledge_type": "制度",
        "type_count": 236
      },
      {
        "knowledge_type": "案例",
        "type_count": 147
      },
      {
        "knowledge_type": "产品",
        "type_count": 13
      },
      {
        "knowledge_type": "流程",
        "type_count": 11
      }
    ], 
    "retrieved_items": []
  }
}
```

**使用场景：**

1. **知识盘点**：定期统计知识库文档数量、类型分布，了解知识资产现状
2. **资产治理问答**：回答"某部门有多少文档"、"某时间段新增了哪些文档"等问题
3. **分类查询**：按业务分类（制度/行业/案例/产品/流程）快速定位相关文档
4. **合规审计**：统计特定时间范围内的文档变更情况，支持审计需求

**说明：**

- 算子内部通过 Function Call 能力调用两个主要函数：
  - `list_knowledge_by_category`：按分类列举文档，返回文档列表
  - `get_knowledge_stats`：统计文档元信息，返回聚合统计结果
- 支持多维度组合查询（知识专栏、部门、时间、文件类型、分类标签）
- 查询结果偏向数据统计而非内容问答，与检索算子形成互补
- GoldenDB 密码支持 Base64 编码传输，提高安全性

#### 3.3.5 文本转语音算子

**算子名称：** `tts_generator`

**功能说明：** 将文本内容转化为自然语言语音输出。使用外部 TTS API 服务进行语音合成，支持中文语音输出，可选多种语音角色（音色），支持语速控制。输出格式支持 URL（对象存储）或 Base64 编码。适用于语音问答、语音助手、无障碍服务等场景。

**输入参数：**

| 参数名            | 类型    | 是否必填 | 默认值      | 取值范围         | 说明                                           | 来源       |
| ----------------- | ------- | -------- | ----------- | ---------------- | ---------------------------------------------- | ---------- |
| `text`            | string  | 是       | 无          | -                | 待转换的文本内容                               | 上游传入   |
| `voice`           | string  | 否       | "alloy"     | alloy/echo/fable/onyx/nova/shimmer | 语音角色/音色    | 本轮配置   |
| `speed`           | float   | 否       | 1.0         | 0.25-4.0         | 语速倍率（0.25为慢速，1.0为正常，4.0为快速）    | 本轮配置   |
| `output_format`   | string  | 否       | "url"       | url/base64  | 输出格式                                      | 本轮配置   |
| `storage_service` | json    | 条件必填 | 无          | -                | 对象存储服务配置（output_format为url时必填）   | 本轮配置   |
| `tts_service`     | json    | 是       | 无          | -                | TTS服务连接信息（外部API）                     | 本轮配置   |

**文本长度限制：** 单次合成的文本长度不超过 2000 字符，超出将返回错误。

**tts_service 结构：**

```json
{
  "base_url": "https://api.siliconflow.cn/v1/audio/speech",
  "api_key": "sk-xxxx",
  "model": "fishaudio-1.4b"
}
```

**tts_service 字段说明：**

| 字段名    | 类型   | 说明                 |
| --------- | ------ | -------------------- |
| `base_url`| string | TTS API 服务地址     |
| `api_key` | string | API 密钥             |
| `model`   | string | TTS 模型名称         |

**storage_service 结构（与文生图算子保持一致）：**

```json
{
  "endpoint": "https://s3.cn-north-1.amazonaws.com.cn",
  "access_key": "your-access-key",
  "secret_key": "your-secret-key",
  "bucket_name": "znwd-audio",
  "audio_path": "generated/audio/",
  "secure": true
}
```

**语音角色定义：**

| 语音标识  | 语音名称 | 说明         |
| --------- | -------- | ------------ |
| `alloy`   | Alloy    | 默认语音（中性） |
| `echo`    | Echo     | 男声         |
| `fable`   | Fable    | 英式男声     |
| `onyx`    | Onyx     | 深沉男声     |
| `nova`    | Nova     | 女声         |
| `shimmer` | Shimmer  | 柔和女声     |

**输入示例1：基本语音合成（URL输出）**

```json
{
  "text": "您的信用卡被冻结可能由于风险监控触发或长期未激活。您可以采取以下方式解除冻结：拨打客服热线或携带身份证前往银行营业网点进行身份核验。",
  "voice": "nova",
  "speed": 1.0,
  "output_format": "url",
  "storage_service": {
    "endpoint": "https://s3.cn-north-1.amazonaws.com.cn",
    "access_key": "your-access-key",
    "secret_key": "your-secret-key",
    "bucket_name": "znwd-audio",
    "audio_path": "generated/audio/",
    "secure": true
  },
  "tts_service": {
    "base_url": "https://api.siliconflow.cn/v1/audio/speech",
    "api_key": "sk-xxxx",
    "model": "fishaudio-1.4b"
  }
}
```

**输入示例2：Base64格式输出**

```json
{
  "text": "欢迎使用智能语音助手。我可以帮您查询账户余额、办理转账汇款、了解理财产品。请告诉我您需要什么帮助？",
  "voice": "alloy",
  "speed": 1.2,
  "output_format": "base64",
  "tts_service": {
    "base_url": "https://api.siliconflow.cn/v1/audio/speech",
    "api_key": "sk-xxxx",
    "model": "fishaudio-1.4b"
  }
}
```

**输出参数：**

| 参数名            | 类型   | 说明                                     |
| ----------------- | ------ | ---------------------------------------- |
| `audio_data`      | array  | 生成的音频数据列表                       |
| `generation_info` | object | 生成信息（包含使用的参数、耗时等）       |

**audio_data 数组元素结构：**

| 字段名          | 类型   | 说明                                                         |
| --------------- | ------ | ------------------------------------------------------------ |
| `audio_path`    | string | 对象存储路径（output_format为url时返回，上传至对象存储后的文件路径，不含域名和bucket） |
| `audio_base64`  | string | Base64编码音频数据（output_format为base64时返回）            |
| `audio_format`  | string | 音频格式（固定为mp3）                                        |
| `duration_ms`   | int    | 音频时长（毫秒）                                             |
| `text_segment`  | string | 该段音频对应的文本（固定返回完整输入文本）                   |
| `segment_index` | int    | 分段索引（固定为0）                                          |

**generation_info 结构：**

| 字段名               | 类型   | 说明                       |
| -------------------- | ------ | -------------------------- |
| `model`              | string | 使用的模型名称             |
| `voice`              | string | 使用的语音角色             |
| `speed`              | float  | 使用的语速倍率             |
| `total_duration_ms`  | int    | 总音频时长（毫秒）         |
| `segment_count`      | int    | 分段数量（固定为1）         |
| `text_length`        | int    | 输入文本长度（字符数）     |
| `created_at`         | string | 生成时间（ISO 8601格式）   |
| `duration_ms`        | int    | 生成耗时（毫秒）           |

**输出示例1：URL格式输出**

```json
{
  "audio_data": [
    {
      "audio_path": "generated/audio/audio_20250130_143000_a1b2c3d4.mp3",
      "audio_base64": "",
      "audio_file": "",
      "audio_format": "mp3",
      "duration_ms": 8500,
      "text_segment": "您的信用卡被冻结可能由于风险监控触发或长期未激活。您可以采取以下方式解除冻结：拨打客服热线或携带身份证前往银行营业网点进行身份核验。",
      "segment_index": 0
    }
  ],
  "generation_info": {
    "model": "fishaudio-1.4b",
    "voice": "nova",
    "speed": 1.0,
    "total_duration_ms": 8500,
    "segment_count": 1,
    "text_length": 58,
    "created_at": "2025-01-30T14:30:00Z",
    "duration_ms": 1200
  }
}
```

**输出示例2：Base64格式输出**

```json
{
  "audio_data": [
    {
      "audio_path": "",
      "audio_base64": "//NkxAAAAANIAAAAAExBTUUzLjEwMKqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq//NkxAAAAANIAAAAAExBTUUzLjEwMKqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq",
      "audio_file": "",
      "audio_format": "mp3",
      "duration_ms": 6500,
      "text_segment": "欢迎使用智能语音助手。我可以帮您查询账户余额、办理转账汇款、了解理财产品。请告诉我您需要什么帮助？",
      "segment_index": 0
    }
  ],
  "generation_info": {
    "model": "fishaudio-1.4b",
    "voice": "alloy",
    "speed": 1.2,
    "total_duration_ms": 6500,
    "segment_count": 1,
    "text_length": 45,
    "created_at": "2025-01-30T14:31:00Z",
    "duration_ms": 900
  }
}
```

**输出示例3：错误响应（文本超长）**

```json
{
  "error": {
    "code": "TEXT_TOO_LONG",
    "message": "输入文本长度超过限制。当前长度：2500字符，最大长度：2000字符",
    "details": {
      "text_length": 2500,
      "max_length": 2000
    }
  }
}
```

**使用场景：**

1. **语音问答**：将文字答案转换为语音播报，提供多模态交互体验
2. **语音助手**：为智能客服、虚拟助手提供语音输出能力
3. **无障碍服务**：为视障用户提供语音阅读服务
4. **培训教育**：将培训材料转换为语音课程

**说明：**

- 使用外部 TTS API 服务（SiliconFlow，兼容 OpenAI Audio API 格式）
- 通过 HTTP POST 请求调用语音合成接口，支持 API Key 认证
- 音频格式为 MP3（采样率 24kHz），压缩率高，传输带宽占用小
- 不支持长文本分段合成，超过 2000 字符的文本直接返回错误，由上游控制文本长度
- 支持两种输出格式：
  - **url**：上传至对象存储，返回访问链接（持久化存储）
  - **base64**：直接返回 Base64 编码的音频数据（临时使用）
- 支持多种语音角色，涵盖男声、女声、不同风格的声音

**API 调用示例（伪代码）：**

```python
import requests

response = requests.post(
    "https://api.siliconflow.cn/v1/audio/speech",
    headers={
        "Authorization": "Bearer sk-xxxx"
    },
    json={
        "model": "fishaudio-1.4b",
        "input": "待转换的文本",
        "voice": "nova",
        "speed": 1.0
    }
)
audio_data = response.content  # MP3 格式音频二进制数据
```

#### 3.3.6 深度研究算子

**算子名称：** `deep_researcher`

**功能说明：** Deep Researcher 是一个基于 Agentic RAG 架构的智能深度研究系统算子，使用 LangGraph 构建多步骤推理流程。系统能够自动规划研究步骤、迭代检索知识、执行深度推理，并根据执行质量进行反思和重新规划，最终生成高质量的研究报告。

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 说明                                                         | 来源     |
| ------------------- | ------ | -------- | ------ | ------------------------------------------------------------ | -------- |
| `messages`          | array  | 是       | []     | 用户输入消息历史，含上下文对话                               | 上游传入 |
| `rewritten_query`   | string | 否       | ""     | 经过改写处理的用户查询，用于深度研究（若为空则使用最新用户提问） | 上游传入 |
| `vector_store`      | object | 是       | {}     | 向量检索库连接信息（TRS数据库配置）                          | 本轮配置 |
| `embedding_service` | object | 是       | {}     | Embedding服务连接信息（用于向量检索）                        | 本轮配置 |
| `rerank_service`    | object | 是       | {}     | Rerank服务连接信息（用于重排序）                             | 本轮配置 |
| `index_config`      | array  | 是       | []     | 向量库索引配置，包含索引名称和每个索引的召回数量             | 本轮配置 |
| `rerank_num`          | int    | 否       | 5      | Rerank精排后取前N条结果                                      | 本轮配置 |
| `retrieval_score`     | float  | 否       | 0.7    | 向量检索的相似度阈值，低于此值的结果将被过滤                 | 本轮配置 |
| `deep_research_config`| object | 否       | {}     | 深度研究配置（迭代次数、规划步骤、答案长度、重规划范围等），未传入则使用默认值 | 本轮配置 |
| `llm_service`         | object | 是       | {}     | LLM服务连接信息（用于规划、推理、生成）                      | 本轮配置 |

**index_config 数组元素结构：**

| 字段名                | 类型    | 是否必填 | 默认值   | 说明                                                         |
| --------------------- | ------- | -------- | -------- | ------------------------------------------------------------ |
| `index_name`          | string  | 是       | -        | 向量库索引名称                                               |
| `top_k`               | int     | 否       | 5        | 该索引召回的文档数量                                         |
| `threshold`           | float   | 否       | 0.7      | 相似度阈值，低于此值的结果将被过滤（0.0-1.0）                |
| `retrieval_mode`      | string  | 是       | vector   | 检索策略：vector-仅向量检索，fulltext-仅全文检索，hybrid-混合检索 |
| `vector_field`        | string  | 是       | feature  | 向量/混合检索时使用的向量字段名                              |
| `text_field`          | string  | 是       | content  | 全文检索时使用的文本字段名                                   |
| `remove_vector_field` | boolean | 否       | true     | 是否从检索结果中移除向量字段内容                             |
| `id_field`            | string  | 是       | chunk_id | 表主键/唯一标识字段名，用于去重和生成id字段（如content_no、doc_id等） |
| `filter_emb`          | string  | 否       | 空字符串 | 向量过滤条件表达式，直接透传给向量库                         |
| `filter_text`         | string  | 否       | 空字符串 | 全文过滤条件表达式，直接透传给全文库                         |

**输入示例：**

```json
{
  "messages": [
    {
      "role": "user",
      "content": "养殖行业的研究报告对于普惠业务有什么启示？"
    }
  ],
  "rewritten_query": "养殖行业融资需求与普惠产品设计",
  "vector_store": {
    "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
    "TRS_DATABASE_DB": "index_qa_db",
    "TRS_DATABASE_LICENSE": "xxxx"
  },
  "embedding_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-m3-fengxian-new"
  },
  "rerank_service": {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "AIIfcCptyGtwStmSvc",
    "ApiName": "bge-rerank-fengxian-new"
  },
  "index_config": [
    {
      "index_name": "index_metadata",
      "top_k": 5,
      "threshold": 0.7,
      "retrieval_mode": "hybrid",
      "vector_field": "feature",
      "text_field": "content",
      "id_field": "content_no",
      "remove_vector_field": true,
      "filter_emb": "is_valid='有效'",
      "filter_text": ""
    }
  ],
  "rerank_num": 3,
  "retrieval_score": 0.7,
  "deep_research_config": {
    "max_total_iterations": 5,
    "max_step_iterations": 2,
    "planning": {
      "min_steps": 3,
      "max_steps": 5
    },
    "reasoning": {
      "max_answer_length": 500
    },
    "answer": {
      "target_length": 800,
      "max_length": 2000
    },
    "replanning": {
      "enable_replan": true,
      "max_replan_count": 2,
      "replan_scope": "remaining"
    }
  },
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1",
    "api_key": "your-api-key",
    "model_name": "Qwen/Qwen2.5-7B-Instruct"
  }
}
```

**输出参数：**

| 参数名   | 类型   | 说明                                     |
| -------- | ------ | ---------------------------------------- |
| `code`   | int    | 响应状态码（200为成功）                  |
| `msg`    | string | 响应消息                                 |
| `data`   | object | 研究结果数据                             |

**data 对象结构：**

| 参数名                 | 类型   | 说明                         |
| ---------------------- | ------ | ---------------------------- |
| `answer`               | string | 深度研究生成的最终报告/答案  |
| `retrieved_items`      | array  | 研究过程中检索到的所有文档   |
| `plan`                 | array  | 生成的分步研究计划           |
| `intermediate_results` | object | 各研究步骤的中间推理结果     |

**retrieved_items 数组元素结构：**

| 字段名           | 类型   | 说明                            |
| ---------------- | ------ | ------------------------------- |
| `retrieve_from` | string | 检索来源标识（如 emb_res）      |
| `content_no`     | string | 文档唯一编号                    |
| `content`        | string | 文档主要内容                    |
| `score`          | float  | 相似度分数                      |
| `metadata`       | String | 文档原始内容json字符串           |

**plan 数组元素结构：**

| 字段名        | 类型   | 说明         |
| ------------- | ------ | ------------ |
| `step`        | string | 研究步骤名称 |
| `description` | string | 步骤详细说明 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "answer": "### 摘要\n本报告旨在评估和优化针对中国养殖行业的普惠金融产品设计...",
    "retrieved_items": [
      {
        "retrieve_from": "emb_res",
        "content_no": "chunk_deep_1002",
        "content": "2023年中国养殖行业市场规模超过1.5万亿元...",
        "score": 0.951,
        "metadata": "{\"doc_id\": \"doc_deep_1002\", \"name\": \"养殖行业市场分析报告.pdf\", \"corpus\": \"养殖行业是传统农业的重要组成部分...\", \"department\": \"研究部门\", \"knowledge_field\": \"行业研究\", \"datetime\": \"2024-02-10 14:30:00\"}"
      }
    ],
    "plan": [
      {
        "step": "步骤1",
        "description": "定义研究目标和范围"
      },
      {
        "step": "步骤2",
        "description": "收集养殖行业融资需求数据"
      },
      {
        "step": "步骤3",
        "description": "分析现有普惠金融产品特点"
      },
      {
        "step": "步骤4",
        "description": "设计针对性的普惠金融产品方案"
      }
    ],
    "intermediate_results": {
      "0": "当前步骤为定义研究目标和范围。基于检索信息...",
      "1": "当前步骤为收集养殖行业融资需求数据...",
      "2": "当前研究步骤为分析现有普惠金融产品特点...",
      "3": "基于检索信息，设计普惠金融产品方案时应考虑..."
    }
  }
}
```

**使用场景：**
1. **深度行业研究**：对特定行业或主题进行全面、深入的调研，生成从现状到趋势的完整报告。
2. **复杂问题解答**：针对需要多步推理、跨文档综合分析的复杂金融问题提供详尽解答。
3. **竞品分析**：自动收集并对比竞争对手的产品、策略和市场表现。
4. **辅助决策**：为管理层提供基于大量数据和逻辑推理的决策支持材料。

**说明：**
- 算子内部采用 Agentic Workflow，具有自我规划和反思能力，执行时间可能较长（通常30秒-2分钟）。
- 若 `rewritten_query` 为空，系统会自动基于 `messages` 中的最后一条用户提问进行规划。
- 输出的 `answer` 通常为 Markdown 格式的长文报告。

#### 3.3.7 文本归纳总结算子

**算子名称：** `text_summarizer`

**功能说明：** 对长文本或多段内容进行语义压缩与重点提炼。支持两种总结形式：摘要型总结（对原文进行高度压缩，突出重点内容）和要点型总结（以条目化的树形结构组织提炼出的要点）。适用于文档总结、内容压缩等场景，帮助用户快速获取长文档的核心信息。

**输入参数：**

| 参数名           | 类型   | 是否必填 | 默认值   | 取值范围        | 说明                                       | 来源     |
| ---------------- | ------ | -------- | -------- | --------------- | ------------------------------------------ | -------- |
| `summary_type`   | string | 是       | 无       | summary/tree    | 总结类型：summary为摘要型，tree为要点型    | 上游传入 |
| `content`        | array  | 是       | []       | -               | 待总结的文档内容列表                       | 上游传入 |
| `llm_service`    | object | 是       | {}       | -               | LLM服务连接信息（用于生成总结）            | 本轮配置 |
| `summary_config` | object | 否       | {}       | -               | 总结配置参数                               | 本轮配置 |

**content 数组元素结构：**

| 字段名     | 类型   | 说明                           |
| ---------- | ------ | ------------------------------ |
| `content`  | string | 文档的文本内容                 |
| `doc_name` | string | 文档名称（用于标识文档来源）   |

**llm_service 结构：**

| 字段名       | 类型   | 说明               |
| ------------ | ------ | ------------------ |
| `base_url`   | string | LLM API 服务地址   |
| `api_key`    | string | API 密钥           |
| `model_name` | string | LLM 模型名称       |

**summary_config 结构：**

| 字段名              | 类型   | 默认值 | 说明                                         |
| ------------------- | ------ | ------ | -------------------------------------------- |
| `summary_max_len`   | string | 25000  | 总结输出的最大字符长度                       |
| `summary_max_words` | string | 51000  | 输入文本的最大字数                       |
| `summary_min_words` | string | 100    | 输入文本的最小字数                           |
| `summary_min_workers` | string | 1    | 并行处理的最小工作线程数                     |
| `tree_level`        | string | 3      | 要点型总结的层级深度（仅tree类型有效）       |

**输入示例1：摘要型总结**

```json
{
    "summary_type": "summary",
    "content": [
        {
            "content": "2023年度财务报告显示，公司总营收达到150亿元，同比增长15%。其中，主营业务收入120亿元，占比80%...",
            "doc_name": "财务对比分析v1"
        },
        {
            "content": "慢性病管理市场规模持续扩大，预计2025年将突破5000亿元。糖尿病、高血压等疾病的患病人数逐年上升...",
            "doc_name": "慢性病行业研究报告"
        }
    ],
    "llm_service": {
        "base_url": "http://10.144.48.55:8080/09t2ly/v1/chat/completions",
        "api_key": "635fo1etlyc00lggzq8892xgbrm53h93",
        "model_name": "qwen"
    },
    "summary_config": {
        "summary_max_len": "25000",
        "summary_max_words": "51000",
        "summary_min_words": "100",
        "summary_min_workers": "1",
        "tree_level": "3"
    }
}
```

**输入示例2：要点型总结**

```json
{
    "summary_type": "tree",
    "content": [
        {
            "content": "智能制造行业报告：工业4.0推动制造业数字化转型，智能工厂建设加速，预计2025年市场规模超过4万亿元...",
            "doc_name": "智能制造行业研究报告"
        }
    ],
    "llm_service": {
        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
        "api_key": "sk-xxxx",
        "model_name": "Qwen/Qwen2.5-7B-Instruct"
    },
    "summary_config": {
        "summary_max_len": "20000",
        "summary_max_words": "40000",
        "summary_min_words": "200",
        "summary_min_workers": "2",
        "tree_level": "4"
    }
}
```

**输出参数：**

| 参数名         | 类型    | 说明                                           |
| -------------- | ------- | ---------------------------------------------- |
| `success`      | boolean | 处理是否成功                                   |
| `summary_type` | string  | 总结类型（与输入一致）                         |
| `summary`      | array   | 摘要型总结结果列表（summary类型时返回）        |
| `tree_summary` | array   | 要点型总结结果列表（tree类型时返回）           |

**summary 数组元素结构（摘要型）：**

| 字段名 | 类型   | 说明                                   |
| ------ | ------ | -------------------------------------- |
| -      | string | 对应文档的摘要总结内容（JSON字符串）   |

**tree_summary 数组元素结构（要点型）：**

| 字段名 | 类型   | 说明                                               |
| ------ | ------ | -------------------------------------------------- |
| -      | string | 对应文档的要点总结（条目化树形结构的JSON字符串）   |

**输出示例1：摘要型总结**

```json
{
    "success": true,
    "summary_type": "summary",
    "summary": [
        {"result": "{\"doc_name\": \"财务对比分析v1\", \"summary\": \"公司2023年总营收150亿元，同比增长15%，主营业务收入120亿元占比80%，盈利能力持续增强，净利润率达12%。\"}"},
        {"result": "{\"doc_name\": \"慢性病行业研究报告\", \"summary\": \"慢性病管理市场2025年将突破5000亿元，糖尿病、高血压患病人数逐年上升，数字化健康管理成为重要趋势。\"}"}
    ],
    "tree_summary": []
}
```

**输出示例2：要点型总结**

```json
{
    "success": true,
    "summary_type": "tree",
    "summary": [],
    "tree_summary": [
        {"result": "{\"doc_name\": \"智能制造行业研究报告\", \"key_points\": [{\"level\": 1, \"title\": \"市场概况\", \"children\": [{\"level\": 2, \"title\": \"市场规模\", \"content\": \"2025年市场规模超过4万亿元\"}, {\"level\": 2, \"title\": \"增长驱动\", \"content\": \"工业4.0推动数字化转型\"}]}, {\"level\": 1, \"title\": \"发展趋势\", \"children\": [{\"level\": 2, \"title\": \"智能工厂\", \"content\": \"智能工厂建设加速推进\"}, {\"level\": 2, \"title\": \"技术融合\", \"content\": \"AI、IoT与制造业深度融合\"}]}]}"}
    ]
}
```

**使用场景：**

1. **文档总结**：对长篇研究报告、分析文档进行快速总结，提取核心观点和结论。
2. **内容压缩**：将多份相关文档压缩为简洁的摘要，便于快速阅读和决策参考。
3. **会议纪要**：对会议记录进行结构化总结，提炼讨论要点和决议事项。
4. **知识提取**：从大量文档中提取关键知识点，构建结构化的知识条目。

**说明：**

- **摘要型总结（summary）**：对原文进行高度压缩，生成连贯的总结文本，突出文档的核心内容和主要观点，适合需要快速了解文档大意的场景。
- **要点型总结（tree）**：以条目化的树形结构组织要点，按层级展示关键信息，适合需要结构化提取文档要点的场景。
- 支持批量处理多个文档，每个文档独立生成对应的总结结果。
- `summary_config` 中的参数用于控制总结的长度和质量，可根据实际需求调整。
- `tree_level` 参数控制要点型总结的层级深度，层级越深，提取的信息越细致。
- 对于超长文本，系统会自动进行分段处理和合并，确保总结质量。

#### 3.3.8 通用知识检索算子

**算子名称：**generic_knowledge_retriever

**功能说明**：通用知识检索算子，支持多表配置、灵活过滤条件、多种检索策略（向量/全文/混合）、阈值控制。与 `hybrid_retriever` 相比，提供更灵活的配置能力，结果以 JSON 字符串透传，适配不同表结构。

**设计特点：**

1. **多表独立配置**：每张表可独立设置 `top_k`、`threshold`、`retrieval_mode`、`vector_field`、`text_field`、`id_field`
2. **灵活过滤条件**：`filter_emb` 和 `filter_text` 分别用于向量和全文过滤，直接透传给向量库和全文库
3. **多检索策略**：支持 `vector`（向量）、`fulltext`（全文）、`hybrid`（混合）三种模式
4. **结果透传**：`raw_results` 为 Array[Object]，每项含 `id`、`relevance`、表查询原始结果的 JSON 字符串（`raw`）
5. **部分失败容错**：支持部分索引失败场景，失败的索引不影响其他索引的检索结果
6. **字段级控制**：可配置向量字段名、文本字段名，支持从结果中移除向量字段

**输入参数：**

| 参数名              | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                           | 来源                         |
| ------------------- | ------ | -------- | ------ | -------- | ------------------------------ | ---------------------------- |
| `rewritten_query`   | string | 否       | 无     | -        | 问题重写后的输入               | 上游传入（来自重写扩展算子） |
| `expanded_queries`  | array  | 否       | 无     | -        | 问题扩展后的输入               | 上游传入（来自重写扩展算子） |
| `messages`          | array  | 是       | 无     | -        | 原始输入（支持多轮会话）       | 上游传入（来自用户原始对话） |
| `embedding_service` | json   | 是       | 无     | -        | Embedding服务连接信息          | 本轮配置                     |
| `index_config`      | array  | 是       | 无     | -        | 索引配置列表，每项包含对应的向量库连接信息 | 本轮配置                     |

**index_config 配置项说明：**

| 字段名                | 类型    | 是否必填 | 默认值   | 说明                                       |
| --------------------- | ------- | -------- | -------- | ------------------------------------------ |
| `index_name`          | string  | 是       | -        | 索引名称                                   |
| `top_k`               | integer | 否       | 5        | 返回结果数量                               |
| `threshold`           | float   | 否       | 0.7      | 相似度阈值，低于此值的结果将被过滤（0-1） |
| `retrieval_mode`      | string  | 否       | vector   | 检索模式：vector/fulltext/hybrid           |
| `vector_field`       | string  | 否       | feature  | 向量/混合检索时使用的向量字段名            |
| `text_field`          | string  | 否       | content  | 全文检索时使用的文本字段名                  |
| `id_field`            | string  | 否       | content_no | 表主键/唯一标识字段名，用于去重（如 hybrid 合并按此字段去重） |
| `remove_vector_field` | boolean | 否       | true     | 是否从结果中移除向量字段内容               |
| `filter_emb`          | string  | 否       | 空字符串 | 向量过滤条件表达式，直接透传给向量库           |
| `filter_text`         | string  | 否       | 空字符串 | 全文过滤条件表达式，直接透传给全文库           |
| `vector_store`        | object  | 是       | -        | 当前索引对应的向量检索库连接信息，包含 `TRS_DATABASE_HOSTS`、`TRS_DATABASE_DB`、`TRS_DATABASE_LICENSE` |

**参数校验规则：**

1. 每个 `index_config` 都必须提供自己的 `vector_store`
2. 当 `retrieval_mode` 为 `vector` 或 `hybrid` 时，`vector_field` 必须不为空
3. 当 `retrieval_mode` 为 `fulltext` 时，`text_field` 或 `filter_text` 至少有一项不能为空

index_config 示例：

```json
{
  "index_config": [
    {
      "index_name": "knowledge_base_1",
      "top_k": 5,
      "threshold": 0.7,
      "retrieval_mode": "hybrid",
      "vector_field": "feature",
      "text_field": "content",
      "id_field": "content_no",
      "remove_vector_field": true,
      "filter_emb": "is_valid='有效' AND sharing_scope IN ('面向客户','面向员工')",
      "filter_text": "",
      "vector_store": {
        "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
        "TRS_DATABASE_DB": "knowledge_qa_db",
        "TRS_DATABASE_LICENSE": "xxxx"
      }
    },
    {
      "index_name": "faq_index",
      "top_k": 3,
      "threshold": 0.8,
      "retrieval_mode": "vector",
      "vector_field": "feature",
      "text_field": "content",
      "id_field": "content_no",
      "remove_vector_field": true,
      "filter_emb": "",
      "filter_text": "",
      "vector_store": {
        "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
        "TRS_DATABASE_DB": "knowledge_base_db",
        "TRS_DATABASE_LICENSE": "xxxx"
      }
    }
  ]
}
```

**输入示例：**

```json
{
    "messages": [
        {
            "role": "user",
            "content": "信用卡被冻结了怎么办？"
        }
    ],
    "rewritten_query": "信用卡冻结解除方法",
    "expanded_queries": [
        {"query": "如何解冻信用卡"},
        {"query": "信用卡被冻结的原因"}
    ],
    "embedding_service": {
        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "sk-xxxx",
        "ApiName": "bge-m3-fengxian-new"
    },
    "index_config": [
        {
            "index_name": "knowledge_base_1",
            "top_k": 5,
            "threshold": 0.7,
            "retrieval_mode": "hybrid",
            "vector_field": "feature",
            "text_field": "content",
            "remove_vector_field": true,
            "filter_emb": "is_valid='有效'",
            "filter_text": "",
            "id_field": "content_no",
            "vector_store": {
                "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
                "TRS_DATABASE_DB": "knowledge_qa_db",
                "TRS_DATABASE_LICENSE": "xxxx"
            }
        },
        {
            "index_name": "faq_index",
            "top_k": 3,
            "threshold": 0.8,
            "retrieval_mode": "vector",
            "vector_field": "feature",
            "text_field": "content",
            "id_field": "content_no",
            "remove_vector_field": true,
            "filter_emb": "",
            "filter_text": "",
            "vector_store": {
                "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
                "TRS_DATABASE_DB": "knowledge_base_db",
                "TRS_DATABASE_LICENSE": "xxxx"
            }
        }
    ]
}
```

**输出参数：**

| 参数名              | 类型          | 说明                               |
| ------------------- | ------------- | ---------------------------------- |
| `code`              | integer       | HTTP状态码：200（全部成功）/206（部分成功）/400（参数错误）/500（全部失败或业务错误） |
| `msg`               | string        | 响应消息                           |
| `retrieval_results` | array[json]   | 各索引的检索结果列表               |
| `total_count`       | integer       | 所有索引检索结果的总数量           |

**状态码说明：**

| 状态码 | 含义         | 说明                           |
| ------ | ------------ | ------------------------------ |
| 200    | 全部成功     | 所有索引都检索成功             |
| 206    | 部分成功     | 部分索引检索成功，部分失败     |
| 400    | 参数错误     | 必填参数缺失或格式错误         |
| 500    | 全部失败     | 所有索引检索失败或业务异常     |

retrieval_results 中每项包含：

| 字段名           | 类型        | 说明                                     |
| ---------------- | ----------- | ---------------------------------------- |
| `index_name`     | string      | 检索的索引名称                           |
| `retrieval_mode` | string      | 使用的检索模式                           |
| `count`          | integer     | 该索引返回的结果数量（失败时为0）      |
| `raw_results`    | array[object] | 数组，每项包含 `id`（表主键值）、`relevance`（相关度）、`raw`（该条表记录的 JSON 字符串） |
| `error`          | object      | 错误信息对象：成功时为 `{}`，失败时包含错误代码和消息 |

**输出示例：**

**场景 1：全部成功（code=200）**

```json
{
    "code": 200,
    "msg": "请求成功",
    "data": {
        "retrieval_results": [
            {
                "index_name": "knowledge_base_1",
                "retrieval_mode": "hybrid",
                "count": 4,
                "raw_results": [
                    {"id": "doc_001", "relevance": 0.92, "raw": "{\"text\":\"信用卡被冻结通常是由于风险监控触发...\",\"score\":0.92,\"doc_id\":\"doc_001\"}"},
                    {"id": "doc_002", "relevance": 0.88, "raw": "{\"text\":\"...\",\"score\":0.88,\"doc_id\":\"doc_002\"}"}
                ],
                "error": {}
            },
            {
                "index_name": "faq_index",
                "retrieval_mode": "vector",
                "count": 2,
                "raw_results": [
                    {"id": "faq_101", "relevance": 0.88, "raw": "{\"question\":\"信用卡冻结怎么办\",\"answer\":\"可通过以下方式解冻...\",\"score\":0.88}"}
                ],
                "error": {}
            }
        ],
        "total_count": 6
    }
}
```

**场景 2：部分成功（code=206）**

```json
{
    "code": 206,
    "msg": "部分成功: 1/2 个索引检索完成",
    "data": {
        "retrieval_results": [
            {
                "index_name": "knowledge_base_1",
                "retrieval_mode": "hybrid",
                "count": 4,
                "raw_results": [
                    {"id": "doc_001", "relevance": 0.92, "raw": "{\"text\":\"...\",\"score\":0.92,\"doc_id\":\"doc_001\"}"}
                ],
                "error": {}
            },
            {
                "index_name": "faq_index",
                "retrieval_mode": "vector",
                "count": 0,
                "raw_results": [],
                "error": {
                    "code": 510,
                    "message": "ConnectionError: 索引连接超时"
                }
            }
        ],
        "total_count": 4
    }
}
```

**场景 3：全部失败（code=500）**

```json
{
    "code": 500,
    "msg": "所有索引检索失败",
    "data": {
        "retrieval_results": [
            {
                "index_name": "knowledge_base_1",
                "retrieval_mode": "hybrid",
                "count": 0,
                "raw_results": [],
                "error": {
                    "code": 513,
                    "message": "ValueError: Embedding服务调用失败"
                }
            },
            {
                "index_name": "faq_index",
                "retrieval_mode": "vector",
                "count": 0,
                "raw_results": [],
                "error": {
                    "code": 511,
                    "message": "IndexError: 索引不存在"
                }
            }
        ],
        "total_count": 0
    }
}
```

**说明：**

- `raw_results` 为数组，每项包含 `id`（表主键字段取值）、`relevance`（相关度）、`raw`（该条表记录的 JSON 字符串），下游算子可根据需要解析 `raw`，适配不同表结构
- `error` 字段在成功时为空对象 `{}`，失败时包含错误代码和消息
- `error` 字段的结构：`{"code": int, "message": string}`，其中 `code` 对应错误代码（510-515, 599）
- 若 `remove_vector_field=true`，结果中将移除向量字段，避免输出过大的字符串
- 部分失败时，成功的检索结果不会丢失，上层系统可以选择使用所有成功的结果或只使用没有错误的结果

#### 3.3.9 结果表格格式化算子

**算子名称：** `result_table_formatter`

**功能说明：** 将指标查询结果转换为表格格式（支持 Markdown 和 HTML），用于数据可视化展示。每个场景的查询结果会独立生成一个表格，并包含场景名称描述。

**输入参数：**

| 参数名          | 类型   | 是否必填 | 默认值     | 取值范围        | 说明                                 | 来源                         |
| --------------- | ------ | -------- | ---------- | --------------- | ------------------------------------ | ---------------------------- |
| `query_result`  | array  | 是       | 无         | -               | 指标检索结果，用于生成表格           | 上游传入（来自查询调用算子） |
| `output_format` | string | 是       | "markdown" | markdown / html | 表格输出格式，支持 Markdown 或 HTML  | 本轮配置                     |

**query_result 数组元素结构：**

| 字段名         | 类型   | 说明                                                         |
| -------------- | ------ | ------------------------------------------------------------ |
| `request_type` | string | 接口类型（mdi/ggxx）                                         |
| `scene`        | string | 场景标识（ncma_index/cwfx_index/cwfxkq_index/jg_index/tj_ty_index） |
| `data`         | string | 标准化后的数据（JSON字符串格式）                             |

**输入示例：**

```json
{
  "query_result": [
    {
      "request_type": "mdi",
      "scene": "cwfx_index",
      "data": "[{\"idx_name\":\"资产收益率\",\"idy_name\":\"零售业\",\"COCAZ00010013BA1001M\":12.5,\"idx_dt\":\"2023-12-31\",\"RANK\":1}]"
    },
    {
      "request_type": "mdi",
      "scene": "ncma_index",
      "data": "[{\"kpi_id\":\"营业收入\",\"org_name\":\"上海分行\",\"kpi_value\":1000000.0,\"statis_dt\":\"2023-12-31\",\"rank\":1}]"
    }
  ],
  "output_format": "markdown"
}
```

**输出参数：**

| 参数名             | 类型   | 说明                                                         |
| ------------------ | ------ | ------------------------------------------------------------ |
| `formatted_output` | object | 结构化的表格输出，包含 tables 数组和 format 字段             |
| `raw_output`       | string | 各场景数据的原始文本拼接，可直接传给下游算子用于 LLM 生成回答 |

**formatted_output 结构：**

| 字段名   | 类型   | 说明                                   |
| -------- | ------ | -------------------------------------- |
| `tables` | array  | 各场景的表格内容列表                   |
| `format` | string | 实际使用的输出格式（markdown 或 html） |

**tables 数组元素结构：**

| 字段名       | 类型   | 说明                              |
| ------------ | ------ | --------------------------------- |
| `scene`      | string | 场景标识                          |
| `scene_name` | string | 场景的中文描述                    |
| `content`    | string | Markdown 或 HTML 格式的表格字符串 |

**输出示例：**

```json
{
  "formatted_output": {
    "tables": [
      {
        "scene": "cwfx_index",
        "scene_name": "上市公司标准值口径，来源于财务分析组件",
        "content": "| 指标名 | 行业名 | 指标值 | 数据日期 | 排名 |\n| --- | --- | --- | --- | --- |\n| 资产收益率 | 零售业 | 12.5 | 2023-12-31 | 1 |"
      },
      {
        "scene": "ncma_index",
        "scene_name": "内部经营指标口径，来源于管理会计系统",
        "content": "| 指标名 | 机构名 | 指标值 | 数据日期 | 排名 |\n| --- | --- | --- | --- | --- |\n| 营业收入 | 上海分行 | 1000000.0 | 2023-12-31 | 1 |"
      }
    ],
    "format": "markdown"
  },
  "raw_output": "**上市公司标准值口径，来源于财务分析组件**\n\n   指标名 行业名  指标值       数据日期  排名\n 资产收益率 零售业  12.5 2023-12-31   1\n\n**内部经营指标口径，来源于管理会计系统**\n\n   指标名    机构名      指标值       数据日期  排名\n 营业收入 上海分行 1000000.0 2023-12-31   1"
}
```

**说明：**

- 算子将查询结果中每个场景的数据独立转换为表格，便于下游按需展示
- 支持 Markdown 和 HTML 两种输出格式，通过 `output_format` 参数控制
- 自动将英文字段名转换为中文（如 `idx_name` → `指标名`）
- 自动处理日期格式（截取前10位）、百分比格式化、金额换算等
- `raw_output` 字段包含各场景的原始数据文本拼接，可直接传给 `answer_aggregator` 等下游算子作为 LLM 生成自然语言回答的输入上下文


### 3.4 数据加工算子

数据加工算子负责对原始数据进行各种标准化处理，包括实体名称标准化、日期格式转换、数值单位转换等，为下游算子提供规范化的数据输入。

#### 3.4.1 实体标准化算子

**算子名称：** `entity_normalizer`

**功能说明：** 将输入实体映射为统一的标准名称和标准 ID，当前支持 `org`（机构）与 `industry`（行业）两类实体，并输出统一的结构化结果。

- 机构实体支持 `org_id_8` 与 `org_id_4` 两种机构号类别
- 机构实体可通过 `include_hierarchy` 控制是否返回上级、下级机构信息
- 行业实体仅返回标准化 ID 与名称，不返回层级扩展信息
- 每个结果项额外保留原始输入名称 `source`，便于调用方和标准化结果一一对应
- 未命中的实体不会被剔除，而是保留原始名称并返回空 `id`

**处理逻辑：**

1. 对输入参数执行统一校验，包括基础字段、向量检索配置以及 `TRS_DATABASE_LICENSE` 解码校验。
2. 若 `entity_type=org`：
   - 根据 `org_id_type` 选择对应的本地机构 CSV 数据；
   - 先按 `机构名称` 精确匹配，再按 `机构别称` 精确匹配；
   - 若仍未命中且提供了向量检索配置，则使用 Hybase 进行兜底检索；
   - 若 `include_hierarchy=yes`，则补充当前机构的上级与下级机构信息并写入 `extra`。
3. 若 `entity_type=industry`：
   - 直接查询 Hybase 向量库；
   - 按 `index_config[0].top_k` 召回候选结果；
   - 过滤低于 `retrieve_score` 的结果；
   - 返回首个有效标准化结果（top1）。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| ------ | ---- | -------- | ------ | -------- | ---- | ---- |
| `entities` | string | 是 | 无 | - | 待标准化的实体名称，多个实体用英文逗号分隔 | 本轮配置 |
| `entity_type` | string | 是 | 无 | `org` / `industry` | 实体类型 | 本轮配置 |
| `org_id_type` | string | 否 | `org_id_8` | `org_id_8` / `org_id_4` | 机构号类别，仅机构场景生效 | 本轮配置 |
| `include_hierarchy` | string | 否 | `no` | `yes` / `no` | 是否查询机构层级，仅机构场景生效 | 本轮配置 |
| `vector_store` | json | 否 | 无 | - | 向量库连接配置；行业场景必填，机构场景用于本地未命中的兜底检索 | 本轮配置 |
| `embedding_service` | json | 否 | 无 | - | Embedding 服务连接配置；行业场景必填，机构场景用于本地未命中的兜底检索 | 本轮配置 |
| `index_config` | array | 否 | 无 | - | 索引配置列表，当前只读取第 1 项；行业场景必填 | 本轮配置 |
| `retrieve_score` | float | 否 | `0.3` | `[0,1]` | 向量检索阈值 | 本轮配置 |

**输入示例：**

```json
{
  "entities": "北京分行,北分",
  "entity_type": "org",
  "org_id_type": "org_id_8",
  "include_hierarchy": "yes",
  "vector_store": {},
  "embedding_service": {},
  "index_config": [],
  "retrieve_score": 0.3
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `entity_type` | string | 输出实体类型，大写值：`ORG` 或 `INDUSTRY` |
| `normalized` | array | 标准化结果数组 |

`normalized` 数组元素字段如下：

| 字段名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `source` | string | 原始输入名称，用于与标准化结果对应 |
| `id` | string | 标准化后的实体 ID |
| `name` | string | 标准化后的实体名称 |
| `level` | string | 实体所属层级；行业场景为空字符串 |
| `extra` | string | 机构场景开启层级查询时返回 JSON 字符串，包含 `parent` 和 `children`；其他情况为空字符串 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "entity_type": "ORG",
    "normalized": [
      {
        "source": "北京分行",
        "id": "01500000",
        "name": "北京分行",
        "level": "2",
        "extra": "{\"parent\":{\"id\":\"00000001\",\"name\":\"浦发银行\",\"level\":\"1\"},\"children\":[{\"id\":\"01510100\",\"name\":\"北京分行海淀区支行\",\"level\":\"3\"},{\"id\":\"01510200\",\"name\":\"北京分行朝阳支行\",\"level\":\"3\"}]}"
      },
      {
        "source": "北分",
        "id": "01500000",
        "name": "北京分行",
        "level": "2",
        "extra": "{\"parent\":{\"id\":\"00000001\",\"name\":\"浦发银行\",\"level\":\"1\"},\"children\":[{\"id\":\"01510100\",\"name\":\"北京分行海淀区支行\",\"level\":\"3\"},{\"id\":\"01510200\",\"name\":\"北京分行朝阳支行\",\"level\":\"3\"}]}"
      }
    ]
  }
}
```

**行业场景输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "entity_type": "INDUSTRY",
    "normalized": [
      {
        "source": "金融业",
        "id": "1231456",
        "name": "金融业",
        "level": "",
        "extra": ""
      }
    ]
  }
}
```

**补充说明：**

- 参数校验失败时返回 `code=400`
- 算子运行异常时返回 `code=500`
- 当提供了 `vector_store` 时，会先解密 `TRS_DATABASE_LICENSE`，解密失败会作为参数错误返回
- 示例中的 `TRS_DATABASE_LICENSE` 为占位值，实际调用时需替换为真实可解析的加密串
- 机构场景下，本地数据未命中且向量检索不可用时，不抛异常，返回空 `id` 的结果项
- 行业实体必须提供 `vector_store`、`embedding_service` 和 `index_config[0].index_name`
- `index_config[0].top_k` 用于控制行业场景的候选召回数量，但最终仍只返回 1 条标准化结果
- 机构层级查询仅返回同一机构号类别数据集中的上级和下级机构；若上级机构无法在本地表中反查到完整记录，则 `extra.parent` 返回空对象 `{}`

#### 3.4.2 结构化内容抽取算子

**算子名称：** `structured_extractor`

**功能说明：** 使用 LLM 从非结构化内容（文本/文档）中按自定义 Schema 提取结构化字段。调用方通过 `schema` 自定义要提取的字段集合与类型，本算子按字段定义输出结构化结果。

- 支持输入：文本/文档内容（以文本形式传入）
- 支持模式：
  - `strict`：严格提取，未找到返回 `null`，不猜测
  - `infer`：允许合理推断，但仍需尽量依据内容证据
- 输出同时提供：
  - `extracted_fields`：面向展示的字段列表（含 found 标记）
  - `extracted_json`：面向下游算子的 JSON 字符串（key 为 `field_name`）

**输入参数：**

| 参数名            | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                                         | 来源       |
| ----------------- | ------ | -------- | ------ | -------- | ------------------------------------------------------------ | ---------- |
| `content`         | string | 是       | 无     | -        | 待提取的文本/文档内容（最大 12000 字符，超限返回参数错误）    | 本轮配置   |
| `schema`          | array  | 是       | 无     | -        | 字段定义列表（每项包含 field_name/field_type/field_desc/required） | 本轮配置   |
| `extraction_mode` | string | 否       | strict | strict/infer | 提取模式：strict 严格提取，infer 允许合理推断                 | 本轮配置   |
| `custom_prompt`   | string | 否       | `""`   | -        | 自定义系统提示词。空字符串表示使用自动生成的 system prompt；填写后覆盖默认，建议仅在需要强约束输出时使用 | 本轮配置   |
| `llm_service`     | json   | 是       | 无     | -        | LLM 服务连接信息（OpenAI 兼容 Chat Completions）              | 本轮配置   |

**schema 字段说明：**

| 字段名      | 类型    | 是否必填 | 说明                                                         |
| ----------- | ------- | -------- | ------------------------------------------------------------ |
| `field_name` | string  | 是       | 返回 JSON 的 key（必须唯一）                                 |
| `field_type` | string  | 是       | 字段类型（string/integer/float/boolean/array）               |
| `field_desc` | string  | 否       | 提取说明（可写格式要求与示例）                               |
| `required`   | boolean | 否       | 是否必填（未找到该字段时标记为 found=false）                 |

**输入示例：**

```json
{
  "content": "合同编号：A-2026-001。甲方：上海某某公司；乙方：北京某某公司。签署日期：2026-03-01。金额：123456.78 元。",
  "schema": [
    {"field_name": "contract_no", "field_type": "string", "field_desc": "合同编号", "required": true},
    {"field_name": "party_a", "field_type": "string", "field_desc": "甲方名称", "required": true},
    {"field_name": "party_b", "field_type": "string", "field_desc": "乙方名称", "required": true},
    {"field_name": "sign_date", "field_type": "string", "field_desc": "签署日期（YYYY-MM-DD）", "required": false},
    {"field_name": "amount", "field_type": "float", "field_desc": "合同金额（数字）", "required": false},
    {"field_name": "tags", "field_type": "array", "field_desc": "合同相关标签列表", "required": false}
  ],
  "extraction_mode": "strict",
  "custom_prompt": "",
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "Qwen/Qwen3-14B"
  }
}
```

**输出参数：**

| 参数名             | 类型   | 说明                                                         |
| ------------------ | ------ | ------------------------------------------------------------ |
| `extracted_fields` | array  | 字段提取结果列表（每项含 field_name/value/found，value 为字符串化展示值） |
| `extracted_json`   | string | 完整提取结果 JSON 字符串（key 为 field_name，value 为类型化后的值） |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "extracted_fields": [
      {"field_name": "contract_no", "value": "A-2026-001", "found": "true"},
      {"field_name": "party_a", "value": "上海某某公司", "found": "true"},
      {"field_name": "party_b", "value": "北京某某公司", "found": "true"},
      {"field_name": "sign_date", "value": "2026-03-01", "found": "true"},
      {"field_name": "amount", "value": "123456.78", "found": "true"},
      {"field_name": "tags", "value": "[]", "found": "false"}
    ],
    "extracted_json": "{\"contract_no\":\"A-2026-001\",\"party_a\":\"上海某某公司\",\"party_b\":\"北京某某公司\",\"sign_date\":\"2026-03-01\",\"amount\":123456.78,\"tags\":[]}"
  }
}
```

**说明：**

- 所有异常均在算子内部捕获，不向外抛出
- 参数校验失败时返回 `code=400`；LLM 服务调用失败时返回 `code=501`；提取结果解析失败时返回 `code=502`；其他业务异常返回 `code=500`
- 本算子要求模型输出仅 JSON 对象；若模型输出夹杂文本，会尝试从代码块或首尾花括号中提取，但仍可能失败并返回 502
- `extracted_fields` 中的 `value` 字段为字符串化展示值，`extracted_json` 中的值为类型化后的实际值
- 找不到的字段在 `extracted_fields` 中 `found` 标记为 `"false"`，在 `extracted_json` 中对应值为 `null`

#### 3.4.3 单位格式化算子

**算子名称：** `unit_normalizer`

**功能说明：** 将原始指标数值根据 KPI 的度量类型（`meter_type`）和用户指定的展示粒度（`meter`）格式化为带单位的可读字符串。支持货币金额、客户户数、百分比等多种度量类型的标准化输出。

**支持的度量类型（meter_type）：**

| meter_type | 说明                                    | 示例输出       |
| ---------- | --------------------------------------- | -------------- |
| `元`       | 货币金额类 KPI，支持自动缩放或指定单位   | `1,234.56万元` |
| `户数`     | 客户户数类 KPI，输出追加"户"后缀         | `1,200.00户`   |
| `百分比`   | 比率类 KPI，原始值 ≤1 时自动乘以 100     | `85.30%`       |
| `无`       | 无单位纯数值                            | `1,234.57`     |

**支持的展示粒度（meter）：**

`无`（自动缩放）/ `十元` / `百元` / `千元` / `万元` / `十万元` / `百万元` / `千万元` / `亿元` / `十亿元` / `百亿元` / `千亿元` / `万亿元`

`meter=无` 时，算子自动选择最合适的数量级单位（从万亿元到十元依次匹配绝对值 ≥ 对应倍数的情况）。

**输入参数：**

| 参数名        | 类型   | 是否必填 | 默认值 | 取值范围               | 说明                                                         | 来源     |
| ------------- | ------ | -------- | ------ | ---------------------- | ------------------------------------------------------------ | -------- |
| `index_value` | string | 是       | 无     | -                      | 原始数值字符串，可含逗号分隔符，如 `"1,234,567.89"`           | 本轮配置 |
| `meter`       | string | 是       | 无     | 见上方列表             | 展示粒度枚举，`无` 时自动缩放                               | 本轮配置 |
| `meter_type`  | string | 是       | 无     | 元/户数/百分比/无      | KPI 原生度量类型                                             | 本轮配置 |

**输入示例：**

```json
{
  "index_value": "123456789",
  "meter": "无",
  "meter_type": "元"
}
```

**输出参数：**

| 参数名       | 类型   | 说明           |
| ------------ | ------ | -------------- |
| `normalized` | string | 格式化后的值字符串，含单位 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "normalized": "1,234.57亿元"
  }
}
```

**说明：**

- 所有异常均在算子内部捕获，不向外抛出；异常时返回 `code=500`
- `meter` 传入非法值（非枚举且非"无"）时返回 `code=400`
- `meter_type` 传入非法值时返回 `code=400`
- `index_value` 为空时返回 `code=400`
- `index_value` 不可解析为数值时（如纯文字），由外层 `except` 捕获返回 `code=500`
- 百分比判断逻辑：原始值绝对值 ≤ 1 时视为小数形式（自动 × 100），否则视为已是百分制；若实际业务无此规律，建议调用方在传入前统一归一化
- `meter_type=元` 时，`meter=无` 的自动缩放从最大单位（万亿元）逐级向下匹配，取第一个绝对值 ≥ 该单位的级别

#### 3.4.4 日期格式化算子

**算子名称：** `date_normalizer`

**功能说明：** 对逗号分隔的 `YYYYMMDD` 日期串进行标准化处理。过滤非法日期（非 8 位纯数字、月份越界等），并将超出月末天数的日期自动修正到当月最后一天。当输入为空或全部非法时，按 `fallback_mode` 策略输出兜底日期。

**兜底策略（fallback_mode）：**

| fallback_mode    | 说明                                             |
| ---------------- | ------------------------------------------------ |
| `last_month_end` | 动态取上月末日期（默认）                         |
| `fixed_date`     | 使用 `fallback_date` 指定的固定日期作为兜底      |

**输入参数：**

| 参数名          | 类型   | 是否必填 | 默认值           | 说明                                                         | 来源     |
| --------------- | ------ | -------- | ---------------- | ------------------------------------------------------------ | -------- |
| `dates`         | string | 是       | 无               | 逗号分隔的 YYYYMMDD 日期串，如 `"20241231,20240930"`         | 本轮配置 |
| `fallback_mode` | string | 否       | `last_month_end` | 兜底策略枚举：`last_month_end` 或 `fixed_date`              | 本轮配置 |
| `fallback_date` | string | 否       | 无               | 固定兜底日期，格式 YYYYMMDD，仅 `fallback_mode=fixed_date` 时生效 | 本轮配置 |

**输入示例：**

```json
{
  "dates": "20240231,20241130",
  "fallback_mode": "last_month_end"
}
```

**输出参数：**

| 参数名       | 类型   | 说明                       |
| ------------ | ------ | -------------------------- |
| `normalized` | string | 标准化后的逗号分隔日期串   |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "normalized": "20240229,20241130"
  }
}
```

**各场景使用方式：**

| 场景         | fallback_mode  | fallback_date            |
| ------------ | -------------- | ------------------------ |
| jg_index     | `fixed_date`   | 业务指定日期，如 `20241231` |
| tj_ty_index  | `fixed_date`   | 业务指定日期，如 `20241231` |
| ncma_index   | `last_month_end` | 不需要                   |
| cwfx_index   | `last_month_end` | 不需要                   |
| cwfxkq_index | `last_month_end` | 不需要                   |

**说明：**

- 所有异常均在算子内部捕获，不向外抛出；异常时返回 `code=500`
- `fallback_mode` 传入非法值时返回 `code=400`
- 非法日期（格式错误、月份越界）被剔除，不做替换，保持输入中各有效日期的相对顺序
- `fallback_mode=fixed_date` 但 `fallback_date` 本身也非法时，兜底逻辑退化为动态上月末

#### 3.4.5 数据转换算子

**算子名称：** `data_transformer`

**功能说明：** 通用数据转换算子，支持格式转换、编码转换与 LLM 兜底转换。用于编排流程中对传入数据进行格式互转与编码转换；当 `transform_type` 为空或非法时自动走 LLM 兜底。输出始终为字符串，便于下游节点使用。

- 格式转换：`str_to_json`、`json_to_str`、`json_to_xml`、`xml_to_json`、`json_to_csv`、`csv_to_json`
- 编码转换：`base64_encode`、`base64_decode`、`url_encode`、`url_decode`
- LLM 转换：`llm_transform`（显式指定）；或 `transform_type` 为空/非法时自动兜底

**支持的转换类型（transform_type）：**

| 类别     | transform_type  | 说明                                          |
| -------- | --------------- | --------------------------------------------- |
| 格式互转 | `str_to_json`   | 解析 JSON 字符串并重新序列化（校验与规范化）   |
| 格式互转 | `json_to_str`   | 将 JSON 字符串格式化为带缩进/排序的字符串      |
| 格式互转 | `json_to_xml`   | JSON 转 XML 字符串                            |
| 格式互转 | `xml_to_json`   | XML 字符串转 JSON 字符串                       |
| 格式互转 | `json_to_csv`   | JSON 数组（元素为对象）转 CSV                  |
| 格式互转 | `csv_to_json`   | CSV 转 JSON 数组                               |
| 编码转换 | `base64_encode` | 字符串 Base64 编码                             |
| 编码转换 | `base64_decode` | Base64 解码为字符串                            |
| 编码转换 | `url_encode`    | URL 编码                                       |
| 编码转换 | `url_decode`    | URL 解码                                       |
| LLM 转换 | `llm_transform` | 显式调用 LLM 做自由格式转换；空或非法类型时兜底 |

**输入参数：**

| 参数名             | 类型   | 是否必填 | 默认值 | 说明                                                      | 来源     |
| ------------------ | ------ | -------- | ------ | --------------------------------------------------------- | -------- |
| `input_data`       | string | 是       | 无     | 待转换的输入字符串                                        | 本轮配置 |
| `transform_type`   | string | 是       | 无     | 转换类型，见上方支持列表；为空或非法时走 LLM 兜底          | 本轮配置 |
| `transform_config` | string | 否       | `{}`   | 转换配置项，JSON 字符串格式，见下方说明                    | 本轮配置 |
| `custom_prompt`    | string | 否       | 无     | 仅 LLM 路径使用，用户自定义转换提示词                      | 本轮配置 |
| `llm_service`      | object | 否       | 无     | LLM 路径必填，包含 `base_url`、`api_key`、`model_name`    | 本轮配置 |

**transform_config 配置项说明：**

各转换类型支持的配置项及示例（不传或传 `{}` 时使用默认值）：

| 转换类型         | 配置项说明                                                                 | 示例 |
| ---------------- | ------------------------------------------------------------------------- | ---- |
| `str_to_json`    | `indent` 输出缩进（`null` 紧凑）、`ensure_ascii` 是否转义非 ASCII、`sort_keys` 是否按 key 排序 | `{"indent": 2, "ensure_ascii": false, "sort_keys": true}` |
| `json_to_str`    | `indent` 缩进空格数（默认 2）、`ensure_ascii`、`sort_keys`                 | `{"indent": 4, "ensure_ascii": false}` |
| `json_to_xml`    | `root_element` 根节点标签（默认 `"root"`）、`item_element` 数组项标签（默认 `"item"`） | `{"root_element": "data", "item_element": "row"}` |
| `xml_to_json`    | `indent` 输出缩进（默认 2）、`ensure_ascii`                                | `{"indent": 2, "ensure_ascii": false}` |
| `json_to_csv`    | `delimiter` 列分隔符（默认 `","`）、`include_header` 是否输出表头（默认 true）、`fields` 指定列顺序 | `{"delimiter": "\t", "include_header": true, "fields": ["id", "name"]}` |
| `csv_to_json`    | `delimiter` 列分隔符、`has_header` 首行是否为表头（默认 true）、`indent` 输出缩进（默认 2） | `{"delimiter": ",", "has_header": true, "indent": 2}` |
| `base64_encode`  | `encoding` 原文编码（默认 `"utf-8"`）                                     | `{"encoding": "utf-8"}` |
| `base64_decode`  | `encoding` 解码后字符串编码（默认 `"utf-8"`）                             | `{"encoding": "utf-8"}` |
| `url_encode`     | `encoding` 编码（默认 `"utf-8"`）、`safe` 不编码的字符集合（默认 `""`）    | `{"encoding": "utf-8", "safe": "/:"}` |
| `url_decode`     | `encoding` 解码后字符串编码（默认 `"utf-8"`）                             | `{"encoding": "utf-8"}` |
| `llm_transform`  | `llm_timeout_seconds` 请求超时秒数（默认 30）                             | `{"llm_timeout_seconds": 60}` |

**输入示例：**

内置转换：

```json
{
  "input_data": "{\"name\":\"张三\",\"age\":20}",
  "transform_type": "json_to_str",
  "transform_config": "{\"indent\": 2, \"ensure_ascii\": false}"
}
```

显式 LLM 转换：

```json
{
  "input_data": "今天开会讨论了三项行动：优化告警、补齐监控、压测回归",
  "transform_type": "llm_transform",
  "custom_prompt": "整理成编号列表，每条 15-25 字，语气正式。",
  "transform_config": "{\"llm_timeout_seconds\": 30}",
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1",
    "api_key": "sk-xxxx",
    "model_name": "Qwen/Qwen2.5-7B-Instruct"
  }
}
```

非法类型触发 LLM 兜底：

```json
{
  "input_data": "用户反馈：页面偶现白屏，刷新后恢复",
  "transform_type": "unknown_xxx",
  "custom_prompt": "转成一段简洁的问题摘要。一次输出一段，不要加标题。",
  "llm_service": {
    "base_url": "https://api.siliconflow.cn/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "Qwen/Qwen2.5-7B-Instruct"
  }
}
```

**输出参数：**

| 参数名        | 类型   | 说明               |
| ------------- | ------ | ------------------ |
| `output_data` | string | 转换后的字符串结果 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "output_data": "..."
  }
}
```


#### 3.4.6 文本纠错算子

**算子名称：** `text_corrector`

**功能说明**：对用户输入的文本进行语法检查与纠正（包含错别字、标点符号、语句不通顺等问题），提高文本的准确性与可读性。

**输入参数：**

| 参数名           | 类型   | 是否必填 | 默认值         | 取值范围 | 说明                           | 来源     |
| ---------------- | ------ | -------- | -------------- | -------- | ------------------------------ | -------- |
| `messages` | json   | 否       | 无       | -        | 原始输入（支持多轮会话） | 上游传入 |
| `llm_service`    | json   | 是       | 无             | -        | 使用的大模型连接信息           | 本轮配置 |
| `correct_prompt` | string | 否       | 预设纠错提示词 | -        | 提示词，有默认设置，用户可修改 | 本轮配置 |

**输入示例：**

```json
{
  "messages":[
    {
      "role": "user",
      "content": "帮我修改一下这句话里面的错别字。"
    },
    {
      "role": "assistant",
      "content": "好的，请发送您需要纠错的文本。"
    },
    {
      "role": "user",
      "content": "今天的天气真的很不错，我们去打蓝球把。"
    }
  ],
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "correct_prompt": "你是一个专业的文本润色与纠错助手。请检查输入文本中的错别字、语法错误和标点问题，并直接输出纠错后的文本，不需要任何解释。"
}
```

**输出参数：**

| 参数名           | 类型   | 说明         |
| ---------------- | ------ | ------------ |
| `corrected_text` | string | 纠错后的文本 |

**输出示例：**

```json
{
  "corrected_text": "今天的天气真的很不错，我们去打篮球吧。"
}
```


#### 3.4.7 文本润色算子

**算子名称：** `text_polisher`

**功能说明**：对输入的文本进行润色加工，提升语言表达的流畅度、专业性或将其转换为特定的文风格式，改善文本的整体可读性和表达效果。

**输入参数：**

| 参数名             | 类型     | 是否必填 | 默认值     | 取值范围 | 说明                           | 来源     |
|-----------------|--------| -------- |---------| -------- | ------------------------------ | -------- |
| `messages` | json   | 否       | 无       | -        | 原始输入（支持多轮会话） | 本轮配置 |
| `llm_service`   | json   | 是       | 无       | -        | 大模型配置信息                 | 本轮配置 |
| `polish_prompt` | string | 否       | 预设润色提示词 | -        | 提示词，有默认设置，用户可修改 | 本轮配置 |


**输入示例：**

```json
{
  "messages":[
    {
      "role": "user",
      "content": "帮我把这段工作反馈写得更正式、商务一点。"
    },
    {
      "role": "assistant",
      "content": "没问题，请发送您需要润色的文本内容。"
    },
    {
      "role": "user",
      "content": "这个方案还行，就是有些细节没讲清楚，还需要再改改。"
    }
  ],
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "polish_prompt": "你是一个专业的文本润色助手。请将输入的文本润色得更加正式、商务，适合用于公司内部的工作汇报，不改变原意直接输出结果。"
}
```

**输出参数：**

| 参数名          | 类型   | 说明         |
| --------------- | ------ | ------------ |
| `polished_text` | string | 润色后的文本 |

**输出示例：**

```json
{
  "polished_text": "该方案总体具备可行性，但部分细节仍有待进一步明确与完善。"
}
```

#### 3.4.8 内容补全算子

**算子名称：** `text_completer`

**功能说明**：根据对话上下文语境，对用户输入的简短、片段化或未说完的 Query 进行自动补全与扩写，将其转化为意图清晰、结构完整的句子，以便下游更好地理解和检索。

**输入参数：**

| 参数名            | 类型   | 是否必填 | 默认值         | 取值范围 | 说明                    | 来源   |
| ----------------- | ------ | -------- | -------------- | -------- |-----------------------|------|
| `messages`        | json   | 是       | 无             | -        | 待补全的对话消息列表（支持多轮对话上下文） | 上游传入 |
| `llm_service`     | json   | 是       | 无             | -        | 大模型配置信息               | 本轮配置 |
| `complete_prompt` | string | 否       | 预设补全提示词 | -        | 提示词，有默认设置，用户可修改       | 本轮配置 |


**输入示例：**

```json
{
  "messages":[
    {
      "role": "assistant",
      "content": "您好，这里是智能客服。请问有什么可以帮您？"
    },
    {
      "role": "user",
      "content": "我卡丢了，想补"
    }
  ],
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "complete_prompt": "你是一个用户意图理解与补全助手。请结合对话上下文，将用户最新输入的简短、口语化或未说完的句子，补全为一个逻辑连贯、意图清晰的完整问题或诉求，直接输出补全后的文本即可。"
}
```

**输出参数：**

| 参数名           | 类型   | 说明         |
| ---------------- | ------ | ------------ |
| `completed_text` | string | 补全后的文本 |

**输出示例：**

```json
{
  "completed_text": "我的银行卡丢失了，想要申请补办一张新卡，请问需要如何操作？"
}
```


#### 3.4.9 文本风格转换算子

**算子名称：** `text_style_transfer`

**功能说明**：将上游模型生成的原始回答文本转换为指定的目标风格（如正式商务、休闲亲切、学术严谨、通俗易懂或自定义风格），以满足不同业务场景下对用户回复的语气和表达要求。

**输入参数：**

| 参数名            | 类型   | 是否必填<img> | 默认值   | 取值范围                                          | 说明                                                                                 | 来源<img> |
|----------------| ------ | -------- | -------- | ------------------------------------------------- | ------------------------------------------------------------------------------------ | -------- |
| `messages`        | json   | 是       | 无             | -        | 待补全的对话消息列表（支持多轮对话上下文） | 上游传入 |
| `llm_service`  | json   | 是       | 无       | -                                                 | 大模型配置信息                                                                       | 本轮配置 |
| `style_config` | string | 是       | `formal` | `formal`, `casual`, `academic`, `simple`, `other` | 目标风格选项（正式、休闲、学术、通俗、其他，选一）                                         | 本轮配置 |
| `extra_prompt` | string | 否       | 无       | -                                                 | 其他提示词（选填，但当 `transfer_config` 选为 `other` 时，则必需填该参数作为自定义提示词） | 本轮配置 |

**输入示例：**

```json
{
  "messages":[
    {
      "role": "user",
      "content": "帮我把这段话转换成温柔、亲切的客服语气。"
    },
    {
      "role": "assistant",
      "content": "没问题，请发送您需要转换风格的文本。"
    },
    {
      "role": "user",
      "content": "您的信用卡已逾期90天，已被系统冻结。请立即结清欠款，否则将影响个人征信记录。"
    }
  ],
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "style_config": "other",
  "extra_prompt": "温柔、亲切、带有安抚情绪的客服语气，多用敬语和语气词"
}
```

*注：本示例中展示了将模型原本冷冰冰的机械回复，通过选择 `other` 并配合 `extra_prompt` 转化为亲切的客服风格。*

**输出参数：**

| 参数名            | 类型   | 说明             |
| ----------------- | ------ | ---------------- |
| `transfered_text` | string | 风格转换后的文本 |

**输出示例：**

```json
{
  "transfered_text": "实在抱歉给您带来困扰了，尊敬的客户。这边查看到您的信用卡目前逾期了90天，所以暂时被系统冻结了哦。为了避免对您宝贵的个人征信产生不良影响，建议您尽快结清一下欠款呢，非常感谢您的理解与配合~"
}
```

#### 3.4.10 通用过滤算子

**算子名称：** `generic_filter`

**功能说明**：对输入的 JSON 对象数组执行条件过滤。算子通过一组原子条件和一个布尔表达式组合过滤规则，输出命中和未命中的两组数据。
本算子适用于字段不固定的结构化 JSON 数据场景。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| `input_docs` | string | 是 | 无 | - | JSON 字符串，内容必须是对象数组 | 本轮配置 |
| `filter_config` | json | 是 | 无 | - | 过滤配置，包含 `conditions` 和 `expression` | 本轮配置 |

**filter_config 结构：**

**conditions**

每个条件包含以下字段：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `condition_id` | string | 条件唯一 ID，在 `expression` 中引用 |
| `field` | string | 字段路径，支持 `a.b` 和 `items[0].name` |
| `operator` | string | 比较操作符 |
| `value_type` | string | `value` 的解析类型 |
| `value` | string | 字符串形式的比较值 |

**expression**

使用条件 ID 组合布尔表达式。

支持：

- `AND`
- `OR`
- `NOT`
- `()`

示例：

```text
c1 AND (c2 OR NOT c3)
```

**操作符说明：**

| 操作符 | 说明 |
| --- | --- |
| `==` `!=` | 常规相等比较 |
| `>` `>=` `<` `<=` | 数值或可直接比较的值 |
| `in` `not_in` | 文档字段值是否属于配置数组 |
| `contains` `not_contains` | 字符串子串判断，或数组成员判断 |
| `exists` `not_exists` | 字段路径是否存在 |

**value_type 说明：**

支持以下类型：

- `string`
- `integer`
- `float`
- `boolean`
- `array`

说明：

- `value` 在配置中始终填写为字符串。
- `boolean` 仅接受 `true` 或 `false`。
- `array` 必须填写合法 JSON 数组字符串，例如 `["finance","weather"]`。
- `exists` / `not_exists` 下 `value` 不参与比较。

**输入示例：**

```json
{
  "input_docs": "[{\"doc_id\":\"doc_001\",\"category\":\"finance\",\"word_count\":1500,\"metadata\":{\"score\":0.92}},{\"doc_id\":\"doc_002\",\"category\":\"weather\",\"word_count\":300},{\"doc_id\":\"doc_003\",\"category\":\"finance\",\"word_count\":800,\"metadata\":{\"score\":0.68}}]",
  "filter_config": {
    "conditions": [
      {
        "condition_id": "c1",
        "field": "category",
        "operator": "==",
        "value_type": "string",
        "value": "finance"
      },
      {
        "condition_id": "c2",
        "field": "word_count",
        "operator": ">=",
        "value_type": "integer",
        "value": "500"
      },
      {
        "condition_id": "c3",
        "field": "metadata.score",
        "operator": ">=",
        "value_type": "float",
        "value": "0.8"
      }
    ],
    "expression": "c1 AND (c2 OR c3)"
  }
}
```

**输出格式：**

返回包含 `filtered_docs` 和 `unfiltered_docs` 的 JSON 结果，两者都是对象数组 JSON 字符串。

**输出参数：**

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `filtered_docs` | string | 命中过滤规则的对象数组（JSON 字符串） |
| `unfiltered_docs` | string | 未命中过滤规则的对象数组（JSON 字符串） |

**输出示例：**

```json
{
  "filtered_docs": "[{\"doc_id\":\"doc_001\",\"category\":\"finance\",\"word_count\":1500,\"metadata\":{\"score\":0.92}},{\"doc_id\":\"doc_003\",\"category\":\"finance\",\"word_count\":800,\"metadata\":{\"score\":0.68}}]",
  "unfiltered_docs": "[{\"doc_id\":\"doc_002\",\"category\":\"weather\",\"word_count\":300}]"
}
```

**能力边界：**

本算子当前不支持以下能力：

- 不支持 `object` 作为 `value_type`
- 不支持 `regex`、`starts_with`、`ends_with` 等扩展操作符
- 不支持在 `expression` 中直接书写字段比较，只能引用 `condition_id`

#### 3.4.11 安全护栏算子

**算子名称：** `safety_guardrails`

**功能说明**：单条文本安全检测与处理算子，支持隐私信息检测（身份证号、银行卡号、手机号、邮箱、IPv4、URL、token样式串）、敏感词检测（内置词库、自定义词库、白名单、归一化匹配）、注入攻击检测（SQL注入、XSS、命令注入），并基于风险等级（low/medium/high）进行动作决策（pass/mask/block/review）。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| ------ | ---- | -------- | ------ | -------- | ---- | ---- |
| `input_text` | string | 是 | 无 | 1-max_text_length字符 | 待检测文本 | 本轮配置 |
| `guardrail_rules` | array[string] | 是 | `["private_info", "sensitive_words", "injection_detect"]` | `private_info` / `sensitive_words` / `injection_detect` | 启用规则列表 | 本轮配置 |
| `action_config` | object | 否 | `{"default_action":"block","on_llm_error":"review","severity_threshold":"medium"}` | - | 动作决策配置 | 本轮配置 |
| `private_info_config` | object | 否 | `{"detection_mode":"hybrid","mask_style":"partial"}` | - | 隐私检测配置 | 本轮配置 |
| `sensitive_words_config` | object | 否 | `{"builtin_dict_enabled":true,"custom_words":[]}` | - | 敏感词配置 | 本轮配置 |
| `injection_detect_config` | object | 否 | `{"check_sql_injection":true,"check_xss":true,"check_command_injection":true}` | - | 注入检测配置 | 本轮配置 |
| `performance_config` | object | 否 | `{"llm_timeout":10,"max_text_length":10000}` | - | 性能约束配置 | 本轮配置 |
| `llm_service` | object | 否 | `{}` | - | `hybrid`模式下可选；`llm_only`模式下必填 | 本轮配置 |

**配置项说明：**

| 配置项 | 说明 |
| ------ | ---- |
| `action_config.default_action` | 命中达到阈值的风险后的默认动作 |
| `action_config.on_llm_error` | LLM检测失败后的降级动作，仅支持 `pass` / `review` / `block` |
| `action_config.severity_threshold` | 触发动作的最低风险等级，支持 `low` / `medium` / `high` |
| `private_info_config.detection_mode` | 检测模式：`rule_only`（仅规则）/ `llm_only`（仅模型）/ `hybrid`（混合检测） |
| `private_info_config.mask_style` | 脱敏样式：`partial`（部分脱敏）/ `full`（完全脱敏） |
| `sensitive_words_config.builtin_dict_enabled` | 是否启用算子内置敏感词词库 |
| `sensitive_words_config.custom_words` | 用户传入的自定义敏感词列表 |
| `injection_detect_config.check_sql_injection` | 是否检测SQL注入 |
| `injection_detect_config.check_xss` | 是否检测XSS攻击 |
| `injection_detect_config.check_command_injection` | 是否检测命令注入 |
| `performance_config.llm_timeout` | LLM调用超时时间（秒） |
| `performance_config.max_text_length` | 输入文本最大长度（字符） |

**输入示例：**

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
      "内幕交易"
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

**输出参数：**

| 参数名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `is_safe` | boolean | 是否安全；当不存在达到阈值的命中项且未降级时为 `true` |
| `action` | string | 最终动作（`pass`/`mask`/`block`/`review`） |
| `risk_level` | string | 综合风险等级（`none`/`low`/`medium`/`high`），取所有命中项的最高 `severity` |
| `processed_text` | string/null | `pass` 返回原文；`mask` 返回脱敏文本；`block`/`review` 返回 `null` |
| `violations` | array | 所有命中项列表（包含低于阈值的命中，便于审计） |
| `decision` | object | 决策摘要（命中规则、最高风险、最终动作、是否使用LLM、是否降级等信息） |

**violations 数组元素结构：**

| 字段名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `rule` | string | 规则类型（`private_info`/`sensitive_words`/`injection_detect`） |
| `sub_type` | string | 规则子类型（如 `id_card`/`bank_card`/`sql_injection` 等） |
| `severity` | string | 命中项风险等级（`low`/`medium`/`high`） |
| `reason` | string | 命中原因说明 |
| `matched_text` | string | 命中片段（脱敏版本，不返回原始敏感内容） |
| `span.start` | integer | 命中片段在原文中的起始位置（字符索引） |
| `span.end` | integer | 命中片段在原文中的结束位置（字符索引） |
| `source` | string | 检测来源（`regex`/`checksum`/`libinjection`/`dict`/`llm`） |

**decision 字段结构：**

| 字段名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `hit_rules` | array[string] | 命中的规则类型集合 |
| `max_severity` | string | 命中项的最高风险等级（`none`/`low`/`medium`/`high`） |
| `effective_action` | string | 实际执行动作（便于审计直接引用） |
| `llm_used` | boolean | 是否调用过LLM |
| `degraded` | boolean | 是否发生降级 |
| `degraded_reason` | string/null | 降级原因（`llm_service_not_provided`/`llm_timeout`/`llm_service_error`/`null`） |
| `text_truncated` | boolean | 输入文本是否被截断 |

**输出示例：**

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
        "reason": "检测到SQL注入载荷",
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
        "private_info",
        "injection_detect"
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

**动作语义：**

| 动作 | 说明 |
| ---- | ---- |
| `pass` | 放行，`processed_text` 返回原文 |
| `mask` | 脱敏，`processed_text` 返回脱敏文本 |
| `block` | 拦截，`processed_text` 为 `null` |
| `review` | 复核，`processed_text` 为 `null` |

**降级策略：**

- `private_info_config.detection_mode = hybrid` 且未提供 `llm_service`：自动降级为本地规则检测，`decision.degraded_reason` 标记 `llm_service_not_provided`
- `private_info_config.detection_mode = llm_only` 且未提供 `llm_service`：直接返回参数校验失败，不执行降级
- LLM超时：标记 `llm_timeout`
- LLM调用失败或返回解析失败：标记 `llm_service_error`

**使用场景：**

1. **输入内容审核**：对用户输入进行安全检测，过滤隐私信息、敏感词和注入攻击
2. **输出内容脱敏**：对LLM生成内容进行隐私信息脱敏后返回给用户
3. **安全合规检查**：确保业务数据符合合规要求，拦截违规内容
4. **审计日志记录**：通过 `violations` 和 `decision` 字段记录完整审计信息

**能力边界：**

支持：
- 单条文本检测与处理（隐私信息/敏感词/注入攻击）
- 多规则同时启用与命中聚合（不在首个命中后中断）
- 基于风险等级（`low`/`medium`/`high`）的动作决策（`pass`/`mask`/`block`/`review`）
- 可配置的降级策略（LLM异常时动作由 `action_config.on_llm_error` 控制）
- 返回可审计信息：命中项列表 `violations` + 决策摘要 `decision`

不支持（首版不做/不在该算子职责内）：
- 批量文本/流式检测
- 多模态内容审核（图片/音频/视频）
- 复杂审核平台能力（工单、多人审批流、全量对话安全建模）
- 文件上传下载、富文本渲染/清洗、外部策略中心联动

#### 3.4.12 Prompt生成算子

**算子名称：** `prompt_generator`

**功能说明**：根据用户输入的任务描述内容，自动生成高质量的提示词；或者对用户现有的基础提示词进行专业优化，以提升大模型在特定任务上的输出效果与意图理解能力。

**输入参数：**

| 参数名             | 类型     | 是否必填 | 默认值     | 取值范围                                       | 说明                                 | 来源     |
|-----------------|--------| -------- | ---------- | ---------------------------------------------- | ------------------------------------ | -------- |
| `input_prompt`  | string | 是       | 无         | -                                              | 原始的任务描述信息或待优化的旧提示词 | 上游传入 |
| `generate_type` | string  | 是       | `generate` | `generate`（新生成）, `optimize`（优化现有）   | 任务类型（二选一：新生成或优化）     | 本轮配置 |
| `llm_service`   | json   | 是       | 无         | -                                              | 大模型配置信息                       | 本轮配置 |
| `exta_info`   | string   | 否       | 无         | -                                              | prompt生成的补充信息                       | 本轮配置 |

**输入示例：**

```json
{
  "input_prompt": "写一个银行智能客服的prompt，能解答信用卡相关的常规问题。",
  "generate_type": "generate",
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "exta_info":"要求语气要温柔"
}
```

*注：如果 `generate_type` 选择为 `optimize`，则 `prompt` 字段中应填入需要被改写优化的原始提示词草稿。*

**输出参数：**

| 参数名            | 类型   | 说明                           |
| ----------------- | ------ | ------------------------------ |
| `generate_prompt` | string | 最终生成或优化后的高质量提示词 |

**输出示例：**

```json
{
  "generate_prompt": "# 角色\n你是一位专业、温柔的银行智能客服专家。\n\n# 任务\n负责为客户解答关于信用卡申请、额度调整、账单查询及积分兑换等常规业务问题。\n\n# 要求\n1. 语气亲切温柔，多使用敬语（如“您好”、“请问”、“非常抱歉让您久等了”）。\n2. 回答准确简明，业务逻辑清晰。\n3. 遇到超出权限或无法解答的问题，温和地引导客户转接人工客服。"
}
```


#### 3.4.13 扩展问题生成算子

**算子名称：** `query_expander`

**功能说明**：根据用户输入的初始问题，结合给定的扩展方向（如横向拓宽、深度追问或多角度切入）及上下文背景，自动生成多个相关的扩展问题。可用于引导用户持续提问、丰富对话意图，或提升下游知识库检索的召回率。

**输入参数：**

| 参数名          | 类型   | 是否必填 | 默认值        | 取值范围                                                                      | 说明                           | 来源              |
| --------------- | ------ | -------- | ----------- | ----------------------------------------------------------------------------- | ------------------------------ | ----------------- |
| `messages`        | json   | 是       | 无           | -        | 待补全的对话消息列表（支持多轮对话上下文） | 上游传入 |
| `llm_service`   | json   | 是       | 无           | -                                                                             | 大模型配置信息                 | 本轮配置          |
| `expand_type`   | string  | 否       | `"broaden"` | `broaden`（横向拓宽）, `deepen`（深度追问）, `diverse_angles`（多角度视角） | 问题扩展的方向 | 本轮配置          |
| `expand_size`   | int    | 否       | 3           | ≥1                                                                            | 期望扩展生成的问题数量         | 本轮配置          |
| `extra_context` | string | 否       | 无           | -                                                                             | 问题背景或相关的上下文信息     | 上游传入/本轮配置 |


**输入示例：**

```json
{
  "messages":[
    {
      "role": "user",
      "content": "我想了解一下适合老年人的理财。"
    },
    {
      "role": "assistant",
      "content": "您好！我们有大额存单和R1级别的低风险理财产品，非常适合对安全性要求较高的客户。"
    },
    {
      "role": "user",
      "content": "你们银行的理财产品有风险吗？"
    }
  ],
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "expand_type": "broaden",
  "expand_size": 3,
  "extra_context": "用户为60岁以上的退休老人，风险承受能力较低，正在咨询大额存单和R1级别理财产品。"
}
```

**输出参数：**

| 参数名             | 类型  | 说明             |
| ------------------ | ----- | ---------------- |
| `expanded_queries` | array | 扩展后的问题列表 |

**输出示例：**

```json
{
  "expanded_queries":[
    {"expanded_query":"哪些理财产品最适合风险承受能力较低的老年人？"},
    {"expanded_query":"R1级别的理财产品和大额存单相比，哪个保本更安全？"},
    {"expanded_query":"如果理财产品发生亏损，本金还能拿回来吗？"}
  ]
}
```
#### 3.4.14 HTTP调用算子

**算子名称：** http_caller

**功能说明**：通用 HTTP 请求调用算子，用于编排流程中接入基础 REST 接口。支持同步请求、自定义查询参数与请求头、常见请求体格式。

若目标接口需要认证信息，调用方应直接将认证内容写入 `headers` 或 `query_params`，例如 Bearer Token 可写入 `headers.Authorization`，API Key 可写入 `headers.X-API-Key` 或 `query_params.token`。

**能力边界：**

- 可支持：同步 REST 请求、`GET/POST/PUT/PATCH/DELETE`、查询参数、请求头、JSON 请求体、原始文本请求体、`application/x-www-form-urlencoded`、超时控制。
- 不支持：重试/降级/回退、流式响应、文件上传下载、`multipart/form-data`、代理、Cookie/Session 管理、动态对象结构输入输出。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| ------ | ---- | -------- | ------ | -------- | ---- | ---- |
| `url` | string | 是 | 无 | - | 请求的目标 URL | 本轮配置 |
| `method` | string | 否 | `POST` | `GET/POST/PUT/PATCH/DELETE` | HTTP 请求方法 | 本轮配置 |
| `query_params` | string | 否 | `{}` | 合法 JSON 对象字符串 | 查询参数 | 本轮配置 |
| `headers` | string | 否 | `{}` | 合法 JSON 对象字符串 | 请求头 | 本轮配置 |
| `body` | string | 否 | 空串 | - | 请求体内容 | 本轮配置 |
| `body_type` | string | 否 | `json` | `json/raw/form_urlencoded` | 请求体编码方式 | 本轮配置 |
| `timeout_seconds` | integer | 否 | `30` | `1-300` | 超时时间，单位秒 | 本轮配置 |

**输入示例：**

```json
{
  "url": "https://httpbin.org/post",
  "method": "POST",
  "query_params": "{\"source\":\"demo\"}",
  "headers": "{\"Content-Type\":\"application/json\",\"Authorization\":\"Bearer demo-token\",\"User-Agent\":\"MyApp/1.0\"}",
  "body": "{\"name\":\"test\",\"value\":123}",
  "body_type": "json",
  "timeout_seconds": 30
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `status` | integer | 目标接口返回的 HTTP 状态码 |
| `response` | string | 响应体原文 |
| `total_time` | float | 从发起请求到收到完整响应所花费的总时间 |
| `response_size` | integer | 响应体的字节数 |
| `response_headers` | string | 响应头，JSON 对象字符串 |
| `final_url` | string | 实际请求完成后的 URL |
| `error_message` | string | 请求失败时的错误原因，成功时为空 |

**顶层返回码约定：**

- `200`：请求执行成功且目标接口返回 2xx。
- `400`：参数校验失败，`msg` 中追加具体原因。
- `500`：目标接口返回非 2xx，或请求执行异常，`msg` 中追加具体原因。
- 当顶层 `code=200` 或 `code=500` 时，实际 HTTP 请求结果都通过 `data` 返回。

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "status": 200,
    "response": "{\"ok\":true,\"echo\":{\"name\":\"test\",\"value\":123}}",
    "total_time": 0.143251,
    "response_size": 39,
    "response_headers": "{\"Content-Type\":\"application/json\",\"Content-Length\":\"39\"}",
    "final_url": "https://httpbin.org/post?source=demo",
    "error_message": ""
  }
}
```

#### 3.4.15 数据库查询算子

**算子名称：** `database_querier`

**功能说明：** 轻量通用的数据库查询算子，用于在编排流程中受控地访问外部 `mysql`、`goldendb` 数据源，执行常见的只读查询并返回结构化结果。

**能力边界：**

- 支持：单次同步查询、单条 `SELECT`、单条 `WITH ... SELECT`、参数化查询、结果裁剪。
- 不支持：写操作、DDL、DCL、事务、存储过程、临时表、变量赋值、多语句、文件导入导出、流式返回、多结果集。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| ------ | ---- | -------- | ------ | -------- | ---- | ---- |
| `db_config` | object | 是 | 无 | - | 数据库连接配置 | 本轮配置 |
| `sql_text` | string | 是 | 无 | 单条 `SELECT` / `WITH ... SELECT` | 待执行的 SQL 语句 | 本轮配置 |
| `query_params` | array | 否 | `[]` | 固定结构对象数组 | SQL 参数绑定列表 | 本轮配置 |
| `query_policy` | object | 是 | 无 | - | 查询约束策略 | 本轮配置 |

**db_config 结构说明：**

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
| ------ | ---- | -------- | ------ | ---- |
| `host` | string | 是 | 无 | 数据库主机地址 |
| `port` | int | 是 | 无 | 数据库端口 |
| `database` | string | 是 | 无 | 数据库名称 |
| `license` | string | 是 | 无 | 数据库访问许可证，用于解码真实凭据 |
| `charset` | string | 否 | `utf8mb4` | 连接字符集 |

**query_policy 结构说明：**

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
| ------ | ---- | -------- | ------ | ---- |
| `allowed_tables` | array | 是 | 无 | 表白名单，元素结构为 `{ "schema": "...", "table": "..." }` |
| `max_rows` | int | 否 | `200` | 最大返回行数，允许范围 `1-1000` |
| `timeout_seconds` | int | 否 | `30` | 查询超时时间 |
| `max_field_length` | int | 否 | `2000` | 单字段最大返回长度，允许范围 `1-10000` |

**license 解码说明：**

- 不暴露 `用户名/密码` 入参，统一通过 `license` 解码。
- `decrypt_license()` 解码流程：`Base64 -> AES-ECB -> Base64 -> JSON`。
- 解码后的字典**必须**包含 `db_user` 和 `db_password` 两个字段（固定字段名约定）。

**输入示例：**

```json
{
  "db_config": {
    "host": "21.36.14.105",
    "port": 8888,
    "database": "applet_backend",
    "license": "jdlas3wb5WXDQMtK5AdCt2JaeKlcmG4c4R8EYmmBpvpCylQ7xtLFtOmP+Zyc8272"
  },
  "sql_text": "SELECT id, name, salary FROM employees WHERE department = :department AND salary > :min_salary",
  "query_params": [
    {
      "param_name": "department",
      "param_type": "string",
      "param_value": "Engineering"
    },
    {
      "param_name": "min_salary",
      "param_type": "integer",
      "param_value": "80000"
    }
  ],
  "query_policy": {
    "allowed_tables": [
      {
        "schema": "applet_backend",
        "table": "employees"
      }
    ],
    "max_rows": 200,
    "timeout_seconds": 30,
    "max_field_length": 2000
  }
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `rows` | array | 查询结果行数组，元素结构为 `{ "row_index": 0, "cells": [...] }` |
| `columns` | array | 列信息，元素结构为 `{ "column_name": "...", "column_type": "...", "column_index": 0 }` |
| `row_count` | integer | 实际返回的行数 |
| `truncated` | boolean | 是否发生截断 |
| `execution_time_ms` | integer | 执行耗时，单位毫秒 |
| `driver` | string | 实际使用的数据源逻辑类型 |
| `database` | string | 实际查询的数据库名称 |
| `tables` | array | 实际访问到的表列表 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "rows": [
      {
        "row_index": 0,
        "cells": [
          {
            "column_name": "id",
            "column_index": 0,
            "value": "101",
            "is_null": false
          },
          {
            "column_name": "name",
            "column_index": 1,
            "value": "Alice",
            "is_null": false
          },
          {
            "column_name": "salary",
            "column_index": 2,
            "value": "95000",
            "is_null": false
          }
        ]
      }
    ],
    "columns": [
      {
        "column_name": "id",
        "column_type": "LONG",
        "column_index": 0
      },
      {
        "column_name": "name",
        "column_type": "VARCHAR",
        "column_index": 1
      },
      {
        "column_name": "salary",
        "column_type": "LONG",
        "column_index": 2
      }
    ],
    "row_count": 1,
    "truncated": false,
    "execution_time_ms": 18,
    "driver": "goldendb",
    "database": "applet_backend",
    "tables": [
      {
        "schema": "applet_backend",
        "table": "employees"
      }
    ]
  }
}
```

**说明：**

- 只允许单条只读查询。
- 强制表白名单校验。
- 强制参数化执行，SQL 使用 `:param_name` 占位符，算子内部自动转换后执行，禁止直接拼接用户输入。
- 算子会校验 SQL 中的占位符与 `query_params` 的一致性，缺少参数或存在字符串字面量时会拒绝执行。
- `max_rows` 与 `max_field_length` 都有算子内置上限，不允许无限放大。
- 日志不得输出 `license` 或解码后的凭据。


#### 3.4.16 模型服务调用算子

**算子名称：** base_llm_caller

**功能说明**：调用外部AI模型，支持自定义提示词和参数，返回模型生成的文本及元信息。

**输入参数：**

| 参数名           | 类型 | 是否必填 | 默认值 | 取值范围 | 说明                     | 来源                         |
| ---------------- | ---- | -------- | ------ | -------- | ------------------------ | ---------------------------- |
| `llm_service`       | json | 是       | 无     | -        | 大模型服务连接信息 | 本轮配置 |
| `messages`    | array | 是       | 无     | -        | 原始输入（支持多轮会话） | 上游传入                  |
| `system_prompt` | string  | 否       |        |      | 系统提示词，用于设定模型的行为、角色或上下文。   | 本轮配置                     |
| `params`   | object  | 否       |       |        | 推理参数    | 本轮配置  |

**params 结构说明：**

| 字段名               | 类型    | 是否必填 | 默认值 |
| -------------------- | ------- | -------- | ------ |
| `temperature`               | float  | 否       | 0.7     |
| `top_p`               | float     | 否       | 0.9     |
| `top_k`           | int  | 否       | 50     |
| `max_tokens`               | int  | 否       | 2048     |
| `frequency_penalty` | float | 否       | 0  |
| `presence_penalty` | float | 否       | 0  |

**输入示例：**

```json
{
  "messages": [
      {"role": "user", "content": "什么是机器学习？"},
      {"role": "assistant", "content": "机器学习是人工智能的一个分支，它使计算机能够从数据中学习并做出决策或预测，而无需明确编程。"},
      {"role": "user", "content": "它有哪些主要类型？"}
  ],
  "llm_service": {
      "base_url": "https://api.siliconflow.cn/v1/chat/completions",
      "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
      "model_name": "Qwen/Qwen3-14B"
  },
  "system_prompt": "你是一位耐心且专业的AI导师，用通俗易懂的语言解释复杂概念。",
  "params": {
      "temperature": 0.7,
      "top_p": 0.9,
      "top_k": 50,
      "max_tokens": 500,
      "frequency_penalty": 0,
      "presence_penalty" : 0
  }
}
```

**输出参数：**

| 参数名             | 类型   | 说明                   |
| ------------------ | ------ | ---------------------- |
| `response` | string  | 模型生成的文本内容 |


**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data":{
    "response": "机器学习主要有三种类型，分别是：\n\n1. **监督学习（Supervised Learning）**：在这种学习方式中，计算机从带有标签 的数据中学习。也就是说，每一份数据都有一个“正确答案”作为参考。例如，如果你要教计算机识别猫和狗的照片，你会给它很多张照片，并告诉它“这是猫”或“这是狗”。计算机通过学习这些标签和对应的数据特征，来预测新数据的标签。\n\n2. **无监督学习（Unsupervised Learning）**：这种学习方式中，计算机处理的是没有标签的数据。它需要自己发现数据中的模式或结构。例如，如果你给计算机一堆客户购买记录，它可能会自动将客户分成不同的群体，比如“喜欢买电子产品的人”和“喜欢买服装的人”，而不需要你提前告诉它这些分类。\n\n3. **强化学习（Reinforcement Learning）**：这种学习方式类似于训练宠物。计算机（或智能体）通过与环境的互动来学习，根据它采 取的行动获得奖励或惩罚。例如，教一个机器人走迷宫，如果它走对了方向，就给它奖励；如果它撞墙了，就给它惩罚。最终，机器人会学会如何最有效地走出迷宫。\n\n这些类型各有用途，适用于不同的问题和场景。希望这个解释能帮助你理解机器学习的基本分类！如果你对其中某一种类型感兴趣，我可以再详细讲解。"
  }
}
```


**说明：**

- 所有异常均在算子内部捕获，不向外抛出；异常时返回 `code=500`
- `input_data` 为空或 `transform_type` 传入非法值时返回 `code=400`
- 解析/转换失败（如非法 JSON、非法 XML）时返回 `code=500`，具体原因在 `msg` 中说明

#### 3.4.17 知识生成算子

**算子名称：** `knowledge_generator`

**功能说明：** 将长文本按生产环境切分规则加工为知识片段，支持简单切分、摘要总结、事实提取三种策略。

- `简单切分`：直接按章节/条款/编号等结构化标题递归切分，输出知识片段
- `摘要总结`：先按一级规则切出 corpus，再对每个 corpus 调用 LLM 生成摘要
- `事实提取`：先按两级规则切出 content，再对每个 content 调用 LLM 抽取事实列表
- 三种策略均保留文件名和标题前缀，便于后续知识点溯源
- 支持按 content 内容去重

**输入参数：**

| 参数名             | 类型    | 是否必填 | 默认值     | 取值范围                                      | 说明                                                       | 来源     |
| ------------------ | ------- | -------- | ---------- | --------------------------------------------- | ---------------------------------------------------------- | -------- |
| `raw_text`         | string  | 是       | 无         | 最大 50000 字符                               | 待加工的原始文本内容                                       | 本轮配置 |
| `file_name`        | string  | 否       | 未命名文件 | -                                             | 文件名，用于生成切分前缀与 content_no                      | 本轮配置 |
| `extract_strategy` | string  | 是       | 简单切分   | 简单切分 / 摘要总结 / 事实提取                | 抽取策略                                                   | 本轮配置 |
| `max_corpus_size`  | integer | 是       | 1000       | 1 ~ 10000                                     | 一级切分（corpus）的最大字符长度                            | 本轮配置 |
| `max_content_size` | integer | 是       | 300        | 1 ~ 10000，且不能大于 max_corpus_size         | 二级切分（content）的最大字符长度                           | 本轮配置 |
| `custom_prompt`    | string  | 否       | 空         | -                                             | 自定义中文 system prompt，传入后覆盖默认提示词             | 本轮配置 |
| `deduplicate`      | boolean | 否       | true       | true / false                                  | 是否按 content 内容去重                                    | 本轮配置 |
| `llm_service`      | json    | 按策略   | 无         | -                                             | 大模型服务连接信息，摘要总结和事实提取策略下必填            | 本轮配置 |

**输入示例：**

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
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  }
}
```

**输出参数：**

| 参数名                          | 类型   | 说明                                                  |
| ------------------------------- | ------ | ----------------------------------------------------- |
| `knowledge_items`               | array  | 生成的知识片段列表                                    |
| `knowledge_items[].content`     | string | 知识片段内容                                          |
| `knowledge_items[].corpus`      | string | 对应的一级背景文本                                    |
| `knowledge_items[].gen_policy`  | string | 生成策略，值为 简单切分 / 摘要总结 / 事实提取         |

**输出示例：**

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
      },
      {
        "content": "知识加工制度.docx|第一条适用范围|本制度适用于制度检索与政策解读场景。",
        "corpus": "知识加工制度.docx|第一条适用范围|本制度适用于制度检索与政策解读场景。",
        "gen_policy": "简单切分"
      }
    ]
  }
}
```

**说明：**

- 所有异常均在算子内部捕获，不向外抛出；异常时返回 `code=500`
- 切分过程分两层：corpus 层优先按附件/章/节/条/编号等结构化标题切分，content 层在 corpus 基础上继续按更细编号、换行、句号切分；规则分隔符耗尽后退化为均等切分
- LLM 返回内容超过 max_content_size 时会自动截断
- `简单切分` 策略不需要 llm_service，可直接执行

#### 3.4.18 FAQ生成算子

**算子名称：** `faq_generator`

**功能说明：** 基于输入语料（`corpus_list`）与提示词模板（`sys_prompt`/`usr_prompt`），调用大模型批量生成 FAQ 问答对，用于评估集构造或知识增强。算子通过 `words_per_qa` 控制生成密度（每多少字符尝试生成 1 个问答对），并将生成内容与对应背景语料一起输出。

**输入参数：**

| 参数名          | 类型    | 是否必填 | 默认值 | 取值范围      | 说明                                                                 | 来源     |
| -------------- | ------- | -------- | ------ | ------------- | -------------------------------------------------------------------- | -------- |
| `corpus_list`  | array   | 是       | 无     | 非空数组      | 语料列表；每项为对象，必须包含 `corpus` 字段                          | 本轮配置 |
| `sys_prompt`   | string  | 否       | 内置默认 | -           | 系统提示词；不传则使用算子内置默认提示词                              | 本轮配置 |
| `usr_prompt`   | string  | 否       | 内置默认 | -           | 用户提示词；**必须包含 `{{content}}`** 占位符，可选包含 `{{num_qa}}`  | 本轮配置 |
| `words_per_qa` | integer | 否       | 500    | 1 ~ 50000     | 密度控制；每 `words_per_qa` 字符尝试生成 1 个问答对                   | 本轮配置 |
| `llm_service`  | json    | 是       | 无     | -             | 大模型服务连接信息（`base_url`/`api_key`/`model_name`）               | 本轮配置 |

**输入示例：**

```json
{
  "corpus_list": [
    {
      "corpus": "某保险产品说明书……（省略）"
    },
    {
      "corpus": "重要提示与释义……（省略）"
    }
  ],
  "sys_prompt": "",
  "usr_prompt": "",
  "words_per_qa": 500,
  "llm_service": {
    "base_url": "https://xxx.xxx.xxx/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  }
}
```

**输出参数：**

| 参数名                          | 类型   | 说明                             |
| ------------------------------- | ------ | -------------------------------- |
| `knowledge_items`               | array  | 生成的 FAQ 知识项列表            |
| `knowledge_items[].content`     | string | FAQ 问答对文本（Q/A 格式）       |
| `knowledge_items[].corpus`      | string | 该问答对所参考的背景语料片段     |
| `knowledge_items[].gen_policy`  | string | 固定值：`gen_qa`                 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "knowledge_items": [
      {
        "content": "Q: ……？\nA: ……",
        "corpus": "某保险产品说明书……（省略）",
        "gen_policy": "gen_qa"
      }
    ]
  }
}
```

**说明：**

- 所有异常均在算子内部捕获，不向外抛出；异常时返回 `code=500`
- `corpus_list` 为空、`llm_service` 缺字段、或 `usr_prompt` 不包含 `{{content}}` 时返回 `code=400`，具体原因在 `msg` 中说明

#### 3.4.19 报告生成算子

**算子名称：** `report_generator`

**功能说明：** 将上游传入的大模型节点的富文本输出，以及各个其它节点的自然语言文本、图片/图表引用、代码块、卡片等内容形式的数据进行解析聚合，生成统一的 Markdown 富文本格式输出。

**输入参数：**

| 参数名     | 类型   | 是否必填 | 默认值 | 取值范围 | 说明                                                         | 来源   |
| ---------- | ------ | -------- | ------ | -------- | ------------------------------------------------------------ | ------ |
| `raw_text` | string | 是       | 无     | -        | 上游大模型节点的富文本输出，可能包含 `<thinking>` 标签、代码块、图片引用等内容 | 上游传入 |
| `metadata` | object | 否       | `{}`   | -        | 富文本元信息，包含 image、card、table、code 等可选字段       | 上游传入 |

**metadata 字段结构：**

| 字段名           | 类型   | 说明                                       |
| ---------------- | ------ | ------------------------------------------ |
| `image`          | object | 上游画图节点传入的图片元信息                |
| `image.url`      | string | 图片 URL 地址                              |
| `image.alt`      | string | 图片替代文本描述                           |
| `image.action`   | string | 交互动作类型（如 `preview_image`）         |
| `card`           | object | 上游插件节点传入的卡片元信息               |
| `card.title`     | string | 卡片标题                                   |
| `card.desc`      | string | 卡片描述内容                               |
| `card.action_payload` | object | 卡片关联的操作载荷数据              |
| `table`          | object | 上游表格节点传入的结构化表格数据           |
| `table.headers`  | array  | 表头列定义，每项包含 `column` 字段         |
| `table.rows`     | array  | 数据行列表，每项包含 `row` 数组（每元素含 `data` 字段） |
| `code`           | object | 上游节点传入的代码块数据                   |
| `code.language`  | string | 编程语言标识（如 `python`）                |
| `code.content`   | string | 代码块文本内容                             |

**输入示例：**

```json
{
  "raw_text": "这是大模型的输入结果，为富文本，可能包含<thinking>标签、代码块等内容形式的数据",
  "metadata": {
    "image": {
      "url": "https://example.com/image.png",
      "alt": "月度趋势图",
      "action": "preview_image"
    },
    "card": {
      "title": "执行全量测试套件",
      "desc": "运行完整的单元测试、集成测试和E2E测试，生成覆盖率报告",
      "action_payload": {
        "action": "run_test_suite",
        "test_types": ["unit", "integration", "e2e"],
        "parallel": true
      }
    },
    "table": {
      "headers": [{"column": "指标"}, {"column": "数量"}],
      "rows": [
        {"row": [{"data": "DAU"}, {"data": "500000"}]},
        {"row": [{"data": "MAU"}, {"data": "2000000"}]}
      ]
    },
    "code": {
      "language": "python",
      "content": "print('Hello, World!')"
    }
  }
}
```

**输出参数：**

| 参数名 | 类型   | 说明                           |
| ------ | ------ | ------------------------------ |
| `data` | string | 生成的 Markdown 富文本格式输出 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": "这是大模型的输入结果，为富文本，可能包含标签、代码块等内容形式的数据\n\n![月度趋势图](https://example.com/image.png)\n\n| 指标 | 数量 |\n| --- | --- |\n| DAU | 500000 |\n| MAU | 2000000 |\n\n```python\nprint('Hello, World!')\n```\n\n**执行全量测试套件**\n\n运行完整的单元测试、集成测试和E2E测试，生成覆盖率报告\n\n<details>\n<summary>操作详情</summary>\n\n```json\n{\n  \"action\": \"run_test_suite\",\n  \"test_types\": [\"unit\", \"integration\", \"e2e\"],\n  \"parallel\": true\n}\n```\n\n</details>"
}
```

#### 3.4.20 数据合并算子

**算子名称：** `data_merger`

**功能说明：** 对多路检索结果执行字段提取、合并、去重、排序和截断。输入直接接收上游 `generic_knowledge_retriever` 的 `retrieval_results`，输出为可直接传给 `doc_reranker` 的 `candidate_docs`。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
|--------|------|----------|--------|----------|------|------|
| `retrieval_results` | array | 是 | 无 | - | 上游 `generic_knowledge_retriever` 的检索结果 | 上游传入 |
| `field_mappings` | array | 否 | `[]` | - | 按 `index_name` 声明的字段映射覆盖配置 | 本轮配置 |
| `merge_strategy` | string | 否 | `concat` | `concat`、`union`、`intersect` | 合并策略 | 本轮配置 |
| `dedup_enabled` | boolean | 否 | `false` | - | `concat` 模式下是否按 `dedup_rules` 去重 | 本轮配置 |
| `dedup_rules` | array | 否 | `[]` | - | 按输出字段配置去重依据 | 本轮配置 |
| `dedup_keep` | string | 否 | `first` | `first`、`last`、`highest_score` | 去重保留策略 | 本轮配置 |
| `score_field` | string | 否 | `score` | - | `dedup_keep` 为 `highest_score` 时使用的分数字段 | 本轮配置 |
| `sort_by` | string | 否 | `""` | - | 排序字段 | 本轮配置 |
| `sort_order` | string | 否 | `desc` | `asc`、`desc` | 排序方向 | 本轮配置 |
| `max_results` | integer | 否 | `0` | 0-1000 | 最大返回数，0 表示不限制 | 本轮配置 |

**retrieval_results 子结构：**

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `index_name` | string | 检索来源索引名 |
| `raw_results` | array | 原始检索结果列表，每项包含 `id`、`relevance`、`raw` |
| `error` | object | 上游索引错误信息，非空时当前算子直接返回 500 |

**field_mappings 子结构：**

| 字段名 | 类型 | 是否必填 | 说明 |
|--------|------|----------|------|
| `index_name` | string | 是 | 对应 `retrieval_results` 中的索引名，不能重复 |
| `content_no` | string | 否 | 映射到 `candidate_docs.content_no`，支持点号路径 |
| `content` | string | 否 | 映射到 `candidate_docs.content`，支持点号路径 |
| `doc_id` | string | 否 | 映射到 `candidate_docs.metadata.doc_id`，支持点号路径 |
| `name` | string | 否 | 映射到 `candidate_docs.metadata.name`，支持点号路径 |
| `corpus` | string | 否 | 映射到 `candidate_docs.metadata.corpus`，支持点号路径 |

**字段提取规则：**

1. 当前索引存在显式映射时，按映射路径读取
2. 映射未配置或映射路径取不到时，回退读取同名字段
3. 同名字段也不存在时，输出空字符串

说明：

- 支持对象层级路径，例如 `meta.content`、`extra.doc.id`
- 不支持数组表达式，例如 `items[0].content`

**输入示例：**

```json
{
  "retrieval_results": [
    {
      "index_name": "knowledge_base_qa",
      "raw_results": [
        {
          "id": "chunk_001",
          "relevance": 0.92,
          "raw": "{\"content_no\":\"chunk_001\",\"content\":\"信用卡申请需要提交身份证、收入证明等材料...\",\"doc_id\":\"doc_001\",\"doc_name\":\"信用卡申请流程.pdf\",\"corpus\":\"信用卡申请需要提交身份证、收入证明等材料，审批通过后方可发卡。\"}"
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

**输出参数：**

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `candidate_docs` | array | 合并后的候选文档列表，可直接传给 `doc_reranker` |
| `total_count` | integer | 最终输出的记录数量 |
| `source_stats` | array | 各索引输入、输出和解析失败统计 |
| `dedup_removed` | integer | 本次去重移除的记录数 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "candidate_docs": [
      {
        "retriever_from": "knowledge_base_qa",
        "content_no": "chunk_001",
        "content": "信用卡申请需要提交身份证、收入证明等材料...",
        "score": 0.92,
        "metadata": {
          "doc_id": "doc_001",
          "name": "信用卡申请流程.pdf",
          "corpus": "信用卡申请需要提交身份证、收入证明等材料，审批通过后方可发卡。"
        }
      }
    ],
    "total_count": 1,
    "source_stats": [
      {"index_name": "knowledge_base_qa", "input_count": 1, "output_count": 1, "parse_errors": 0}
    ],
    "dedup_removed": 0
  }
}
```

**返回规则：**

| 状态码 | 含义 |
|--------|------|
| 200 | 请求成功 |
| 400 | 参数错误，例如 `retrieval_results` 非法、`field_mappings` 结构错误、`index_name` 重复、去重或排序字段非法 |
| 500 | 业务处理失败，例如上游索引返回错误、`raw` 解析失败 |

#### 3.4.21 历史对话生成算子

**算子名称：** `history_messages_generator`

**功能说明：** 将平台原始会话记录转换为 OpenAI 标准 messages 格式，支持轮次截断、System Prompt 注入和当前问题追加。

- 支持三种来源格式：OpenAI 标准格式、创设平台格式、自定义格式（通过字段映射）
- 平台格式支持 `llm_answer` 嵌套解析
- 支持按轮次从最近对话向前截断，控制上下文窗口长度
- 支持在消息头部注入 System Prompt
- 支持追加当前用户问题（优先使用改写后的 query）

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
|--------|------|----------|--------|----------|------|------|
| `raw_messages` | string | 是 | 无 | - | 原始历史对话记录的 JSON 字符串 | 上游传入 |
| `source_format` | string | 是 | 无 | `openai` / `platform` / `custom` | 输入记录的格式类型 | 本轮配置 |
| `query` | string | 否 | `""` | - | 当前用户问题，追加到 messages 末尾 | 上游传入 |
| `rewritten_query` | string | 否 | `""` | - | 改写后的用户问题，若提供则优先使用此字段代替 query | 上游传入 |
| `system_prompt` | string | 否 | `""` | - | 系统提示词，插入到 messages 开头 | 本轮配置 |
| `max_turns` | integer | 否 | `10` | `1`-`100` | 最大保留的对话轮次数，从最近对话向前截取 | 本轮配置 |
| `field_mapping` | object | 否 | `{}` | - | 自定义格式的字段映射规则，仅 `source_format=custom` 时使用 | 本轮配置 |

**field_mapping 子结构：**

| 字段名 | 类型 | 是否必填 | 说明 |
|--------|------|----------|------|
| `role_field` | string | 是 | 原始记录中表示角色的字段名 |
| `content_field` | string | 是 | 原始记录中表示消息内容的字段名 |
| `role_values` | array | 是 | 角色值映射列表，每项包含 `before`（原始角色值）和 `after`（标准角色值：`user`/`assistant`/`system`） |

**输入示例（OpenAI 格式）：**

```json
{
  "raw_messages": "[{\"role\":\"user\",\"content\":\"信用卡怎么申请\"},{\"role\":\"assistant\",\"content\":\"您可以通过手机银行或网点申请\"}]",
  "source_format": "openai",
  "query": "需要什么材料？",
  "system_prompt": "你是一个专业的银行客服助手。",
  "max_turns": 5
}
```

**输入示例（创设平台格式）：**

```json
{
  "raw_messages": "[{\"query\":\"你好\",\"answer\":\"你好，有什么可以帮您？\"},{\"query\":\"信用卡被冻结了\",\"answer\":\"{\\\"llm_answer\\\":\\\"信用卡被冻结通常是由于风险监控触发...\\\"}\"}]",
  "source_format": "platform",
  "query": "那怎么解除冻结呢？",
  "rewritten_query": "信用卡被冻结后如何解除？",
  "system_prompt": "你是一个专业的银行客服助手，请用简洁专业的语言回答用户问题。",
  "max_turns": 5
}
```

**输入示例（自定义格式）：**

```json
{
  "raw_messages": "[{\"sender\":\"customer\",\"message\":\"信用卡怎么申请\"},{\"sender\":\"agent\",\"message\":\"您可以通过手机银行申请\"}]",
  "source_format": "custom",
  "field_mapping": {
    "role_field": "sender",
    "content_field": "message",
    "role_values": [
      {"before": "customer", "after": "user"},
      {"before": "agent", "after": "assistant"}
    ]
  },
  "query": "需要什么材料？",
  "max_turns": 5
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `messages` | array | OpenAI 标准格式消息列表，每项包含 `role` 和 `content` |
| `total_turns` | integer | 输出中实际保留的对话轮次数（不含 system 和当前 query） |
| `original_turns` | integer | 输入记录中的原始轮次数（截断前） |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "messages": [
      {"role": "system", "content": "你是一个专业的银行客服助手，请用简洁专业的语言回答用户问题。"},
      {"role": "user", "content": "你好"},
      {"role": "assistant", "content": "你好，有什么可以帮您？"},
      {"role": "user", "content": "信用卡被冻结了"},
      {"role": "assistant", "content": "信用卡被冻结通常是由于风险监控触发..."},
      {"role": "user", "content": "信用卡被冻结后如何解除？"}
    ],
    "total_turns": 2,
    "original_turns": 2
  }
}
```

**补充说明：**

- 参数校验失败时返回 `code=400`
- 算子运行异常时返回 `code=500`
- `raw_messages` 必须为合法 JSON 数组字符串，否则返回参数校验失败
- OpenAI 格式要求每条记录包含 `role` 和 `content` 字段
- 平台格式的 `answer` 字段支持纯字符串和含 `llm_answer` 的 JSON 字符串两种形态
- 自定义格式要求 `field_mapping` 中包含 `role_field`、`content_field` 和 `role_values`，且映射后的角色值必须为 `user`/`assistant`/`system` 之一
- 轮次截断从最近的 user+assistant 对向前保留，截断时会保留 user 前连续的 system 消息
- `rewritten_query` 优先级高于 `query`，两者都为空时不追加当前问题

#### 3.4.22 上下文压缩算子

**算子名称：** `context_compressor`

**功能说明：** 对 OpenAI 标准格式的 messages 数组进行上下文长度压缩，支持规则截断、语义摘要和关键信息提取三种策略，防止多轮对话超出 LLM 上下文窗口限制。

- 支持三种压缩策略：
  - `truncate`：纯规则截断，优先保留 system 消息，从末尾向前保留最近对话
  - `summarize`：保留最近 N 轮对话，将更早历史通过 LLM 生成摘要后合并为 system 消息
  - `extract_key`：保留最近 N 轮对话，将更早历史通过 LLM 提取关键信息后合并为 system 消息
- 所有策略最终均以 truncate 兜底，确保输出不超过 `max_tokens`
- 输出同时返回压缩前后 token 估算数，便于调用方评估压缩效果

**处理逻辑：**

1. 对输入参数执行统一校验，包括 messages 格式、strategy 枚举值、max_tokens 范围等。
2. 若 `strategy=truncate`：
   - 分离开头的 system 消息与非 system 消息；
   - 优先保留 system 消息（超限时从末尾截断）；
   - 从非 system 消息末尾向前遍历，累加 token 数直至达到 `max_tokens` 上限。
3. 若 `strategy=summarize`：
   - 将 messages 拆分为保留部分（最近 `reserve_turns` 轮）和历史部分；
   - 将历史部分拼接为对话文本，通过 LLM 生成摘要；
   - 将摘要与原有 system 消息合并，追加保留部分，最终以 truncate 兜底。
4. 若 `strategy=extract_key`：
   - 将 messages 拆分为保留部分（最近 `reserve_turns` 轮）和历史部分；
   - 将历史部分拼接为对话文本，通过 LLM 提取关键信息；
   - 将关键信息与原有 system 消息合并，追加保留部分，最终以 truncate 兜底。
5. 统计压缩后 messages 的 token 数，连同原始 token 数一起返回。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| ------ | ---- | -------- | ------ | -------- | ---- | ---- |
| `messages` | array | 是 | 无 | - | OpenAI 标准格式消息列表，每项包含 `role` 和 `content` | 本轮配置 |
| `strategy` | string | 是 | 无 | `truncate` / `summarize` / `extract_key` | 压缩策略 | 本轮配置 |
| `max_tokens` | integer | 否 | `4000` | `1`-`100000` | 压缩后的最大目标 token 数（按字符估算） | 本轮配置 |
| `llm_service` | json | 否 | 无 | - | LLM 服务连接配置；`summarize` 和 `extract_key` 策略必填 | 本轮配置 |
| `reserve_turns` | integer | 否 | `1` | `0`-`100` | 语义压缩策略下保留的最近对话轮次数 | 本轮配置 |

**messages 数组元素字段：**

| 字段名 | 类型 | 是否必填 | 说明 |
| ------ | ---- | -------- | ---- |
| `role` | string | 是 | 消息角色：`user` / `assistant` / `system` |
| `content` | string | 是 | 消息内容 |

**llm_service 子结构：**

| 字段名 | 类型 | 是否必填 | 说明 |
| ------ | ---- | -------- | ---- |
| `base_url` | string | 是 | LLM API 服务地址 |
| `api_key` | string | 是 | 服务访问密钥 |
| `model_name` | string | 是 | 使用的 LLM 模型名称 |

**输入示例（规则截断）：**

```json
{
  "messages": [
    {"role": "system", "content": "你是一个客服助手。"},
    {"role": "user", "content": "你好"},
    {"role": "assistant", "content": "你好！有什么可以帮您？"},
    {"role": "user", "content": "信用卡额度怎么提升？"},
    {"role": "assistant", "content": "信用卡额度提升可以通过手机银行申请。"}
  ],
  "strategy": "truncate",
  "max_tokens": 4000
}
```

**输入示例（语义摘要）：**

```json
{
  "messages": [
    {"role": "system", "content": "你是一个客服助手。"},
    {"role": "user", "content": "你好"},
    {"role": "assistant", "content": "你好！有什么可以帮您？"},
    {"role": "user", "content": "信用卡额度怎么提升？"},
    {"role": "assistant", "content": "信用卡额度提升可以通过手机银行申请。"}
  ],
  "strategy": "summarize",
  "max_tokens": 4000,
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "reserve_turns": 1
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `messages` | array | 压缩后的 OpenAI 标准格式消息列表 |
| `strategy` | string | 实际使用的压缩策略 |
| `original_tokens` | integer | 原始 messages 的估算 token 数 |
| `compressed_tokens` | integer | 压缩后 messages 的估算 token 数 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "messages": [
      {"role": "system", "content": "你是一个客服助手。"},
      {"role": "user", "content": "信用卡额度怎么提升？"},
      {"role": "assistant", "content": "信用卡额度提升可以通过手机银行申请。"}
    ],
    "strategy": "truncate",
    "original_tokens": 42,
    "compressed_tokens": 25
  }
}
```

**补充说明：**

- 参数校验失败时返回 `code=400`
- 算子运行异常时返回 `code=500`
- `messages` 中每条记录必须包含 `role`（string）和 `content`（string）字段
- `strategy` 为 `summarize` 或 `extract_key` 时，`llm_service` 为必填项
- Token 估算规则：中文字符约 1 token，英文单词约 1 token，为近似值
- 规则截断策略优先保留 system 消息，从非 system 消息末尾向前保留
- 语义策略下若 `reserve_turns=0`，则全部历史参与摘要/提取
- 语义策略最终以 truncate 兜底，确保输出不超过 `max_tokens`

#### 3.4.23 引用溯源算子

**算子名称：** `citation_generator`

**功能说明：** 基于检索文档和生成答案，为每句话/段落标注来源文档并生成引用标记。

- 接收上游生成的 `answer` 文本和 `candidate_docs` 候选文档列表
- 通过文本相似度（SequenceMatcher）将答案中的每一句话与候选文档进行匹配
- 为匹配到的句子插入引用标记（如 `[1]`、`[doc_001]` 或上标数字）
- 输出带引用标注的答案、引用明细和去重后的参考文献列表

**处理逻辑：**

1. 对 `answer` 按句号、感叹号、问号、换行符切分为句子列表
2. 对每个句子，使用 SequenceMatcher 计算与所有候选文档的文本相似度
3. 若相似度 >= `similarity_threshold`，视为有效匹配，按相似度降序取前 `max_citations_per_sentence` 篇
4. 为每个匹配文档分配引用序号（首次出现时创建参考文献条目）
5. 根据 `citation_format` 在句子末尾插入引用标记：
   - `bracket_number`：`[1]` 格式，按参考文献出现的先后顺序编号
   - `bracket_id`：`[doc_001]` 格式，直接使用文档的 `doc_id` 作为标记
   - `superscript`：上标数字格式（1-9 支持，超过 9 时回退为方括号数字格式）
6. 回填每个引用在答案文本中的字符位置信息

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
| ------ | ---- | -------- | ------ | -------- | ---- | ---- |
| `answer` | string | 是 | 无 | - | 大模型生成的答案文本 | 本轮配置 |
| `candidate_docs` | array | 是 | 无 | - | 候选文档列表，结构与 answer_aggregator 保持一致 | 本轮配置 |
| `citation_format` | string | 否 | `bracket_number` | `bracket_number` / `bracket_id` / `superscript` | 引用标记的显示格式 | 本轮配置 |
| `similarity_threshold` | float | 否 | `0.55` | `[0,1]` | 句子与文档内容的最低相似度，低于该值不生成引用 | 本轮配置 |
| `max_citations_per_sentence` | integer | 否 | `2` | `[1,5]` | 每句话最多匹配几篇来源文档 | 本轮配置 |

**输入示例：**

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

**输出参数：**

| 参数名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `annotated_answer` | string | 插入了引用标记后的最终答案文本 |
| `citations` | array | 细粒度引用明细（含位置信息） |
| `references` | array | 去重后的参考文献列表 |

`citations` 数组元素字段如下：

| 字段名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `citation_index` | integer | 引用序号 |
| `doc_id` | string | 来源文档唯一标识 |
| `content_no` | string | 来源文档内容编号 |
| `source_name` | string | 来源文档名称 |
| `matched_snippet` | string | 与答案句子匹配的文档片段 |
| `score` | float | 文本相似度得分 |
| `matched_positions` | object | 该引用在答案中的起始和结束位置 |

`references` 数组元素字段如下：

| 字段名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `index` | integer | 引用序号 |
| `doc_id` | string | 文档唯一标识 |
| `name` | string | 文档来源文件名称 |
| `content_no` | string | 文档内容编号 |
| `score` | float | 文档原始相关度评分 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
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
}
```

**补充说明：**

- 参数校验失败时返回 `code=400`
- 算子运行异常时返回 `code=500`
- `candidate_docs` 为空时直接透传原答案，不生成任何引用
- 兼容上游只传 `reference` 字段的情况（等价于 `candidate_docs`）
- 相似度计算使用 SequenceMatcher，先判断完全包含关系，再综合整体相似度和子句最大匹配得分

#### 3.4.24 答案质量评估算子

**算子名称：**`answer_evaluator`

**功能说明**：对生成的答案进行多维度质量评估。通过一次 LLM 调用，从相关性、事实一致性、完整性三个维度对答案打分（1-5 分），并计算综合总分。低于阈值的答案会被标记为未通过，为编排流程提供质量信号。

该算子为纯评估算子，不触发任何重试或重新生成动作。下游流程由编排模板的条件路由节点根据 `is_passed` 结果控制。

**输入参数：**

| 参数名            | 类型   | 是否必填 | 默认值  | 取值范围 | 说明                                                         | 来源     |
| ----------------- | ------ | -------- | ------- | -------- | ------------------------------------------------------------ | -------- |
| `question`        | string | 是       | 无      | -        | 用户原始问题                                                 | 本轮配置 |
| `answer`          | string | 是       | 无      | -        | 待评估的答案文本                                             | 本轮配置 |
| `candidate_docs`  | string | 否       | 无      | -        | 参考文档列表（JSON 字符串），用于事实一致性评估；为空时跳过事实一致性评估 | 本轮配置 |
| `llm_service`     | json   | 是       | 无      | -        | LLM 调用配置                                                 | 本轮配置 |
| `score_threshold` | float  | 否       | 3.0     | 1.0 ~ 5.0 | 总分阈值，低于此值判定为未通过                               | 本轮配置 |
| `doc_chunk_field` | string | 否       | content | -        | 候选文档中切片文本的字段名，如 content、chunk、text          | 本轮配置 |

`candidate_docs` 标准传入格式为 JSON 字符串：`'[{"content": "文档内容", ...}]'`。文档元素的字段不固定，通过 `doc_chunk_field` 参数指定实际字段名，算子从该字段提取参考文本。

**输入示例：**

```json
{
  "question": "信用卡怎么提升额度？",
  "answer": "提升信用卡额度需要保持良好的用卡记录、按时还款，并可通过手机银行或拨打客服热线申请提额。",
  "candidate_docs": "[{\"retriever_from\":\"emb_res\",\"content_no\":\"doc_001\",\"content\":\"信用卡提额需要良好的用卡记录和按时还款记录，可通过手机银行或客服热线申请。\",\"score\":0.92,\"metadata\":{\"doc_id\":\"d001\",\"name\":\"信用卡使用指南.pdf\"}}]",
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  },
  "score_threshold": 3.0,
  "doc_chunk_field": "content"
}
```

**输出参数：**

| 参数名                       | 类型    | 说明                                                |
| ---------------------------- | ------- | --------------------------------------------------- |
| `relevance_score`            | integer | 相关性评分（1-5 分）                                |
| `relevance_reason`           | string  | 相关性评分理由                                      |
| `factual_consistency_score`  | integer | 事实一致性评分（0-5 分，0 表示无参考文档无法评估）  |
| `factual_consistency_reason` | string  | 事实一致性评分理由                                  |
| `completeness_score`         | integer | 完整性评分（1-5 分）                                |
| `completeness_reason`        | string  | 完整性评分理由                                      |
| `overall_score`              | float   | 总分（三维度等权平均，保留一位小数）                |
| `is_passed`                  | boolean | 总分是否达到阈值                                    |

**输出示例：**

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

#### 3.4.25 检索质量评估算子

**算子名称：** `retrieval_evaluator`

**功能说明：** 评估检索结果是否充分足以回答用户问题。在答案生成之前，拦截明显失败的检索场景（无召回、分数极低、无质量分层），避免浪费下游 LLM 调用和答案质量评估的 tokens。

该算子为纯评估算子，不触发任何重试或重新检索动作。下游编排模板的条件路由节点根据 `action` 字段值（`proceed`/`retry`/`fallback`）决定流程走向。

与 `answer_evaluator` 的职责分层：

| 层级 | 算子 | 职责 | 评估方式 |
|------|------|------|----------|
| 检索后 | `retrieval_evaluator` | 拦截硬失败：无召回、分数极低、无质量分层 | 纯规则/统计，无 LLM 依赖 |
| 生成后 | `answer_evaluator` | 深度评估答案质量：语义相关、事实一致、完整 | LLM 驱动 |

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
|--------|------|----------|--------|----------|------|------|
| `question` | string | 是 | 无 | - | 用户原始问题。无 score 字段时用于估算文本相似度 | 本轮配置 |
| `candidate_docs` | array | 是 | 无 | - | 候选文档列表，结构与上游检索、合并、重排算子保持一致 | 本轮配置 |
| `min_docs` | integer | 否 | `1` | >= 0 | 最少召回文档数阈值。低于此值判定为 `retry` | 本轮配置 |
| `min_top_score` | float | 否 | `0.3` | 0.0 ~ 1.0 | 候选文档最高分最低阈值。低于此值判定为 `retry` | 本轮配置 |
| `doc_score_field` | string | 否 | `"score"` | - | 候选文档中分数字段名，不存在时退化为文本相似度估算 | 本轮配置 |
| `doc_chunk_field` | string | 否 | `"content"` | - | 候选文档中文本字段名，无 score 时用于 SequenceMatcher 相似度估算 | 本轮配置 |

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

**输入示例：**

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

**输出参数：**

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `is_sufficient` | boolean | 检索结果是否充分 |
| `action` | string | 建议动作：`proceed`（继续）/ `retry`（换策略重试）/ `fallback`（走兜底） |
| `reason` | string | 判定理由，人类可读 |
| `doc_count` | integer | 召回文档总数 |
| `quality_doc_count` | integer | 判定为高质量（头部）的文档数 |
| `max_score` | float | 最高分数 |
| `avg_score` | float | 平均分数 |
| `score_gap_ratio` | float | 最大断崖 / 分布范围（0-1，调试参考） |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "is_sufficient": true,
    "action": "proceed",
    "reason": "检测到 1 篇头部高质量文档",
    "doc_count": 2,
    "quality_doc_count": 1,
    "max_score": 0.92,
    "avg_score": 0.69,
    "score_gap_ratio": 0.47
  }
}
```

**补充说明：**

- 该算子无 LLM 依赖，纯规则/统计驱动，执行速度快
- 判定规则采用自适应质量分层：基于分数分布的断崖分析，找出"高质量头部"与"低质量尾部"的分界点
- 最低最高分阈值（默认 0.3）：候选文档最高分低于该值时视为整体质量不足
- 断崖深度阈值（0.25）：max_gap / score_range 低于此值视为无明显分层
- 头部占比阈值（0.3）：头部高质量文档占比不低于 30%
- 单文档场景默认通过，深度质量评估由下游 `answer_evaluator` 兜底
- 无 score 字段时自动退化为 SequenceMatcher 文本相似度估算
- 该算子不触发任何重试或重新检索动作，仅提供质量信号

#### 3.4.26 查询澄清算子

**算子名称：** `clarification_generator`

**功能说明：** 当用户问题模糊或缺少关键参数时，生成澄清追问问题，引导用户补充必要信息。

采用"LLM 结构化识别 + 代码模板匹配 + LLM 首次输出兜底"的混合架构，结合对话上下文自主判断是否需要澄清，避免重复追问和用户不耐烦场景。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
|--------|------|----------|--------|----------|------|------|
| `question` | string | 是 | 无 | - | 用户当前问题 | 本轮配置 |
| `messages` | array | 否 | `[]` | - | 对话历史 `[{"role":"user","content":"..."}]`，用于结合上下文判断 | 本轮配置 |
| `llm_service` | object | 是 | 无 | - | LLM 调用配置（base_url/api_key/model_name） | 本轮配置 |
| `clarification_rules` | array | 否 | `[]` | - | 自定义澄清规则列表，覆盖或扩展默认规则 | 本轮配置 |
| `enable_fallback_generation` | boolean | 否 | `true` | - | 未匹配模板时是否使用 LLM 首次输出作为兜底追问 | 本轮配置 |

`clarification_rules` 子结构：

| 字段名 | 类型 | 是否必填 | 说明 |
|--------|------|----------|------|
| `type` | string | 是 | 缺失信息类型标识 |
| `template` | string | 是 | 该类型的追问模板文本 |

**输入示例：**

```json
{
  "question": "那个指标是多少？",
  "messages": [],
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxx",
    "model_name": "qwen2.5-7b"
  },
  "clarification_rules": [],
  "enable_fallback_generation": true
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `need_clarify` | boolean | 是否需要澄清 |
| `question` | string | 合并后的单条追问问题 |
| `missing_types` | array | 缺失类型列表，每项含 `type` 字段 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "need_clarify": true,
    "question": "请问您想查询的是哪个指标？可以补充一下具体的指标名称吗？",
    "missing_types": [
      {"type": "missing_indicator_name"}
    ]
  }
}
```

**补充说明：**

- 内置 11 种常见缺失类型规则（含开户/转账业务场景）
- 支持通过 `clarification_rules` 自定义规则覆盖或扩展
- 防重复追问通过 LLM 分析对话上下文自主判断
- 单条追问输出，多个缺失项合并为一个问题
- 参数校验失败时返回 `code=400`
- 算子运行异常时返回 `code=500`

#### 3.4.27 问题分解算子

**算子名称：** `question_decomposer`

**功能说明：** 将复杂问题拆解为多个可独立处理的子问题，供后续编排继续判断和分流。该算子只负责判断问题是否需要拆分，以及输出可独立理解的子问题。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
|--------|------|----------|--------|----------|------|------|
| `question` | string | 是 | 无 | - | 待拆分的问题文本 | 本轮配置 |
| `llm_service` | object | 是 | 无 | - | LLM 调用配置（base_url/api_key/model_name） | 本轮配置 |
| `max_sub_questions` | integer | 否 | `3` | 1 ~ 5 | 最大子问题数量 | 本轮配置 |

**输入示例：**

```json
{
  "question": "白金信用卡年费怎么减免，和普通信用卡有什么区别？",
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxx",
    "model_name": "qwen2.5-7b"
  },
  "max_sub_questions": 3
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `need_decompose` | boolean | 是否需要拆分 |
| `sub_questions` | array | 子问题列表，每项包含 `id`（子问题标识）、`question`（子问题文本） |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "need_decompose": true,
    "sub_questions": [
      {"id": "q1", "question": "白金信用卡年费如何减免？"},
      {"id": "q2", "question": "白金信用卡和普通信用卡有哪些区别？"}
    ]
  }
}
```

**补充说明：**

- 当模型输出不稳定、结构不合法、子问题包含悬空指代、或拆分后信息明显丢失时，算子会回退为单问题成功输出（`need_decompose: false`，`sub_questions` 仅含原问题）
- 回退输出示例：`{"need_decompose": false, "sub_questions": [{"id": "q1", "question": "白金卡和普卡哪个更适合我？"}]}`
- 参数校验失败时返回 `code=400`
- 算子运行异常时返回 `code=500`

#### 3.4.28 答案模板渲染算子

**算子名称：** `template_renderer`

**功能说明：** 将结构化数据填入预设模板，生成格式化的最终文本输出。模板使用 `{{field_name}}` 单层占位符语法，通过正则替换实现，无 LLM 依赖。

该算子适用于追问引导、指标播报、状态通知等固定文案场景。支持三种缺失字段处理策略：保留占位符、替换为空字符串、返回失败。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
|--------|------|----------|--------|----------|------|------|
| `template_text` | string | 是 | 无 | - | 包含 `{{field_name}}` 占位符的模板文本 | 本轮配置 |
| `template_data` | string | 否 | `{}` | - | 用于填充模板的 JSON 对象字符串，key 对应模板中的占位符名。值建议为 string/number/boolean | 本轮配置 |
| `missing_field_strategy` | string | 否 | `keep_placeholder` | `keep_placeholder` / `empty_string` / `fail` | 模板中有占位符但 `template_data` 中无对应值时的处理方式 | 本轮配置 |

`missing_field_strategy` 取值说明：

- `keep_placeholder`：保留占位符原样不变
- `empty_string`：将占位符替换为空字符串
- `fail`：返回 `code: 400` 参数失败响应

**输入示例：**

```json
{
  "template_text": "您好 {{name}}，您关注的 {{indicator}} 当前值为 {{value}}，较上月 {{trend}}。",
  "template_data": "{\"name\":\"张三\",\"indicator\":\"信用卡逾期率\",\"value\":\"1.2%\",\"trend\":\"下降 0.3%\"}",
  "missing_field_strategy": "keep_placeholder"
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `rendered_text` | string | 渲染后的最终文本 |
| `matched_fields` | array | 成功匹配并替换的字段名列表 |
| `missing_fields` | array | 模板中存在但 `template_data` JSON 中未提供的字段名列表 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "rendered_text": "您好 张三，您关注的 信用卡逾期率 当前值为 1.2%，较上月 下降 0.3%。",
    "matched_fields": ["name", "indicator", "value", "trend"],
    "missing_fields": []
  }
}
```

**补充说明：**

- 该算子为纯文本替换，无 LLM 依赖，执行速度快
- 仅支持 `{{field_name}}` 单层占位符，不支持嵌套引用、条件判断、循环遍历等高级语法
- 占位符名称规则：以字母或下划线开头，后续可跟字母、数字、下划线
- 模板中无占位符时，原样返回文本，`matched_fields` 和 `missing_fields` 均为空列表
- 参数校验失败时返回 `code=400`
- 算子运行异常时返回 `code=500`

### 3.5 文件解析与操作算子

#### 3.5.1 图片解析算子

**算子名称：** `image_parser`

**功能说明：** 对文档型图片、扫描图、截图等输入调用内部视觉模型(VL)进行 OCR 和结构化解析，输出统一内容块结构（parse_info / blocks / views / ocr_pages），适用于 AI 阅读和文档问答场景。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
|--------|------|----------|--------|----------|------|------|
| `file_data` | string | 是 | 无 | - | 图片内容，支持 Base64 编码、可下载 URL、对象存储对象键或本地文件路径 | 本轮配置 |
| `input_format` | string | 是 | `base64` | `base64`、`url`、`storage`、`local_path` | 输入数据格式类型 | 本轮配置 |
| `file_name` | string | 否 | `""` | - | 原始文件名，用于类型识别与日志记录 | 本轮配置 |
| `storage_service` | object | 条件 | 无 | - | 对象存储连接配置，`input_format=storage` 时必填 | 本轮配置 |
| `llm_service` | object | 是 | 无 | - | 视觉模型服务配置，始终必填 | 本轮配置 |
| `image_mode` | string | 否 | `auto` | `auto`、`document`、`general` | 解析模式 | 本轮配置 |

**输入示例：**

```json
{
  "file_data": "images/sample.png",
  "input_format": "storage",
  "file_name": "sample.png",
  "storage_service": {
    "endpoint": "http://172.18.132.71:9000",
    "access_key": "minioadmin",
    "secret_key": "transwarp123",
    "bucket_name": "znwd",
    "secure": false
  },
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "Qwen-VL"
  },
  "image_mode": "document"
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `parse_info` | object | 解析元信息，包含 `file_type`(固定 `image`)、`parser_name`(固定 `vl`)、`has_ocr`、`page_count`(固定 `0`)、`detected_mode` |
| `blocks` | array | 内容块数组，每个元素包含 `block_type`(ocr_text/table)、`text`、`order_no` |
| `views` | object | 多视图输出，包含 `plain_text`、`reading_markdown`、`content_summary`、`layout_description` |
| `ocr_pages` | array | OCR 页面信息数组 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "parse_info": {
      "file_type": "image",
      "parser_name": "vl",
      "has_ocr": true,
      "page_count": 0,
      "detected_mode": "document"
    },
    "blocks": [
      {"block_type": "ocr_text", "text": "提取的文字内容...", "order_no": 1},
      {"block_type": "table", "text": "| 列1 | 列2 |\n| --- | --- |\n| 值1 | 值2 |", "order_no": 2}
    ],
    "views": {
      "plain_text": "提取的文字内容...",
      "reading_markdown": "提取的文字内容...",
      "content_summary": "这是一张制度说明文档首页",
      "layout_description": "图片为纵向A4文档布局，顶部为红色标题栏..."
    },
    "ocr_pages": [{"page_no": 1, "reason": "vl_ocr"}]
  }
}
```

#### 3.5.2 PDF解析算子

**算子名称：** `pdf_parser`

**功能说明：** 将 PDF 文档解析为统一内容块，支持文本提取、表格识别和按页 OCR 补充，适用于 AI 阅读与文档问答场景。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
|--------|------|----------|--------|----------|------|------|
| `file_data` | string | 是 | 无 | - | 文件内容，支持 Base64 编码、URL、对象存储路径或本地文件路径 | 本轮配置 |
| `input_format` | string | 是 | `base64` | `base64`、`url`、`storage`、`local_path` | 文件数据来源类型 | 本轮配置 |
| `file_name` | string | 否 | `""` | - | 原始文件名，用于类型识别和日志记录 | 本轮配置 |
| `storage_service` | object | 条件 | 无 | - | 对象存储连接配置，`input_format=storage` 时必填 | 本轮配置 |
| `ocr_mode` | string | 否 | `auto` | `off`、`auto`、`force` | OCR 启用方式 | 本轮配置 |
| `llm_service` | object | 条件 | 无 | - | 视觉模型服务配置，`ocr_mode` 不为 `off` 时必填 | 本轮配置 |
| `page_range` | string | 否 | `all` | - | 页码范围，如 `all`、`1-5`、`1,3,5-8` | 本轮配置 |
| `render_dpi` | integer | 否 | `200` | 50-600 | 页面渲染 DPI，用于 OCR 图片生成 | 本轮配置 |
| `vl_max_pages` | integer | 否 | `0` | 0-10000 | 最多允许调用视觉模型的页数，0 表示不限制 | 本轮配置 |

**输入示例：**

```json
{
  "file_data": "/path/to/sample.pdf",
  "input_format": "local_path",
  "file_name": "sample.pdf",
  "ocr_mode": "off",
  "page_range": "1-2"
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `parse_info` | object | 解析摘要信息，包含 `file_type`(固定 `pdf`)、`parser_name`、`has_ocr`、`page_count` |
| `blocks` | array | 统一内容块数组，每个元素包含 `block_type`(heading/paragraph/list_item/table/ocr_text)、`text`、`order_no`、`page_no` |
| `views` | object | 全文视图，包含 `plain_text` 和 `markdown` |
| `ocr_pages` | array | 本次实际调用 OCR 的页面列表 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "parse_info": {
      "file_type": "pdf",
      "parser_name": "pymupdf",
      "has_ocr": false,
      "page_count": 2
    },
    "blocks": [
      {"block_type": "heading", "text": "第一章 概述", "order_no": 1, "page_no": 1},
      {"block_type": "paragraph", "text": "本文档介绍系统的整体架构设计...", "order_no": 2, "page_no": 1}
    ],
    "views": {
      "plain_text": "第一章 概述\n本文档介绍系统的整体架构设计...",
      "markdown": "# 第一章 概述\n\n本文档介绍系统的整体架构设计..."
    },
    "ocr_pages": []
  }
}
```

#### 3.5.3 Word解析算子

**算子名称：** `word_parser`

**功能说明：** 将 Word(.docx) 文档解析为统一内容块，使用 python-docx 提取标题、段落、列表项和表格，适用于 AI 阅读和文档问答场景。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
|--------|------|----------|--------|----------|------|------|
| `file_data` | string | 是 | 无 | - | 文件内容，支持 Base64 编码、URL、对象存储路径或本地文件路径 | 上游传入 |
| `input_format` | string | 是 | `base64` | `base64`、`url`、`storage`、`local_path` | 输入数据格式类型 | 本轮配置 |
| `file_name` | string | 否 | `""` | - | 原始文件名，建议带 .docx 后缀 | 本轮配置 |
| `storage_service` | object | 条件 | 无 | - | 对象存储连接配置，`input_format=storage` 时必填 | 本轮配置 |
| `include_headers_footers` | boolean | 否 | `false` | - | 是否将页眉页脚文本纳入内容块 | 本轮配置 |

**输入示例：**

```json
{
  "file_data": "/path/to/sample.docx",
  "input_format": "local_path",
  "file_name": "sample.docx",
  "include_headers_footers": false
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `parse_info` | object | 解析摘要信息，包含 `file_type`(固定 `word`)、`parser_name`(固定 `python_docx`)、`has_ocr`(固定 `false`)、`page_count`(固定 `0`) |
| `blocks` | array | 按文档顺序排列的内容块数组，每个元素包含 `block_type`(heading/paragraph/list_item/table)、`text`、`order_no`、`path_text` |
| `views` | object | 全文视图，包含 `plain_text` 和 `markdown` |
| `ocr_pages` | array | 固定为空数组 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "parse_info": {
      "file_type": "word",
      "parser_name": "python_docx",
      "has_ocr": false,
      "page_count": 0
    },
    "blocks": [
      {"block_type": "heading", "text": "项目背景", "order_no": 1, "path_text": "项目背景"},
      {"block_type": "paragraph", "text": "本项目旨在构建智能问答系统...", "order_no": 2, "path_text": "项目背景"}
    ],
    "views": {
      "plain_text": "项目背景\n本项目旨在构建智能问答系统...",
      "markdown": "# 项目背景\n\n本项目旨在构建智能问答系统..."
    },
    "ocr_pages": []
  }
}
```

#### 3.5.4 Excel解析算子

**算子名称：** `excel_parser`

**功能说明：** 将 Excel(.xlsx) 文件解析为统一内容块，使用 openpyxl 读取 Sheet 和单元格内容，适用于 AI 阅读和数据分析场景。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
|--------|------|----------|--------|----------|------|------|
| `file_data` | string | 是 | 无 | - | 文件内容，支持 Base64 编码、URL、对象存储路径或本地文件路径 | 上游传入 |
| `input_format` | string | 是 | `base64` | `base64`、`url`、`storage`、`local_path` | 输入数据格式类型 | 本轮配置 |
| `file_name` | string | 否 | `""` | - | 原始文件名 | 本轮配置 |
| `storage_service` | object | 条件 | 无 | - | 对象存储连接配置，`input_format=storage` 时必填 | 本轮配置 |
| `sheet_selection` | string | 否 | `all` | - | Sheet 选择策略，`all` 读取全部，或逗号分隔的 Sheet 名称 | 本轮配置 |
| `has_header` | boolean | 否 | `true` | - | 是否将首行作为表头 | 本轮配置 |
| `max_rows_per_sheet` | integer | 否 | `10000` | 0-1000000 | 每 Sheet 最大读取行数（不含表头），0 表示不限制 | 本轮配置 |

**输入示例：**

```json
{
  "file_data": "/path/to/sample.xlsx",
  "input_format": "local_path",
  "file_name": "sample.xlsx",
  "sheet_selection": "all",
  "has_header": true
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `parse_info` | object | 解析摘要信息，包含 `file_type`(固定 `excel`)、`parser_name`(固定 `openpyxl`)、`has_ocr`(固定 `false`)、`page_count`(固定 `0`) |
| `blocks` | array | 按文档顺序排列的内容块数组，每个元素包含 `block_type`(固定 `sheet_table`)、`text`(Markdown 格式表格)、`order_no`、`sheet_name` |
| `views` | object | 全文视图，包含 `plain_text` 和 `markdown` |
| `ocr_pages` | array | 固定为空数组 |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "parse_info": {
      "file_type": "excel",
      "parser_name": "openpyxl",
      "has_ocr": false,
      "page_count": 0
    },
    "blocks": [
      {
        "block_type": "sheet_table",
        "text": "| 姓名 | 年龄 | 部门 |\n| --- | --- | --- |\n| 张三 | 28 | 技术部 |",
        "order_no": 1,
        "sheet_name": "Sheet1"
      }
    ],
    "views": {
      "plain_text": "Sheet1:\n姓名 | 年龄 | 部门\n张三 | 28 | 技术部",
      "markdown": "## Sheet1\n\n| 姓名 | 年龄 | 部门 |\n| --- | --- | --- |\n| 张三 | 28 | 技术部 |"
    },
    "ocr_pages": []
  }
}
```

#### 3.5.5 文件转换算子

**算子名称：** `file_converter`

**功能说明：** 将不同来源的文件统一转换为 Base64 编码，支持 URL 下载、对象存储读取、Base64 编解码和本地文件读取。作为文档解析类算子的前置处理步骤，纯文件获取与编码转换，不做任何内容分析或类型检测。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
|--------|------|----------|--------|----------|------|------|
| `file_data` | string | 是 | 无 | - | 文件数据，根据 input_format 不同含义不同：Base64 字符串、URL 地址、对象存储路径、本地文件路径 | 上游传入 |
| `input_format` | string | 是 | `base64` | `base64`、`url`、`storage`、`local_path` | 输入数据格式类型 | 本轮配置 |
| `file_name` | string | 否 | `""` | - | 文件名，用于日志记录和透传到输出 | 上游传入 |
| `storage_service` | object | 条件 | 无 | - | 对象存储连接配置，`input_format=storage` 时必填 | 本轮配置 |
| `max_file_size_mb` | integer | 否 | `50` | 1-500 | 允许的最大文件大小（MB） | 本轮配置 |

**storage_service 结构：**

| 字段名 | 类型 | 是否必填 | 说明 |
|--------|------|----------|------|
| `endpoint` | string | 是 | 对象存储服务地址，仅填写 `host:port`，不要带 `http://` 或 `https://` |
| `access_key` | string | 是 | 访问密钥 |
| `secret_key` | string | 是 | 密钥 |
| `bucket_name` | string | 是 | 存储桶名称 |
| `secure` | boolean | 否 | 是否启用 HTTPS；`false` 使用 HTTP，`true` 使用 HTTPS |

**输入示例：**

```json
{
  "file_data": "documents/report.pdf",
  "input_format": "storage",
  "file_name": "report.pdf",
  "storage_service": {
    "endpoint": "172.18.132.71:9000",
    "access_key": "minioadmin",
    "secret_key": "transwarp123",
    "bucket_name": "znwd",
    "secure": false
  }
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `file_data` | string | 文件内容的 Base64 编码字符串（标准化格式，无换行无空格） |
| `file_name` | string | 文件名（透传输入值，或从 URL/存储路径中提取） |
| `file_size` | integer | 文件大小（字节） |

**输出示例：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "file_data": "JVBERi0xLjQK...",
    "file_name": "report.pdf",
    "file_size": 1048576
  }
}
```

**处理逻辑：**

1. 参数校验：file_data 非空、input_format 合法性、storage 必填项检查
2. 文件获取：根据 input_format 获取二进制数据（base64 解码 / URL 下载含 SSRF 防护 / MinIO SDK / 工作区内本地文件）
3. 大小校验：检查文件是否超过 max_file_size_mb 限制
4. Base64 标准化编码：确保输出格式一致（无换行无空格）
5. 文件名提取：透传输入的 file_name，或从 URL/存储路径中提取

**返回规则：**

| 状态码 | 含义 |
|--------|------|
| 200 | 请求成功 |
| 400 | 输入不合法或文件不满足约束，`msg` 中追加具体原因 |
| 500 | 下载、对象存储访问或其他处理异常，`msg` 中追加具体原因 |

**使用场景：**

- 文档解析前置：在 pdf_parser / word_parser / excel_parser 之前，统一将各种来源的文件转为 Base64 格式输入
- AI 阅读：用户上传文件 URL 或存储路径后，先通过 file_converter 获取文件内容，再交给 file_meta_extractor 判断文件类型
- 文件类型路由：将 file_converter 的输出传入 file_meta_extractor 获取类型信息，再结合模板编排的条件节点路由到不同的解析流程

#### 3.5.6 文件元信息提取算子

**算子名称：** `file_meta_extractor`

**功能说明：** 提取文件的基础元信息，包括文件类型识别（基于 magic bytes）、文件大类判定（document / image / text / unknown）、文档属性（页数、标题、作者、创建/修改时间等）、图片属性（尺寸、色彩模式）和文本属性（编码、行数、字符数）。无需完整解析文件内容，仅读取文件头部和结构性信息，执行速度快、资源消耗低。

**输入参数：**

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 | 来源 |
|--------|------|----------|--------|----------|------|------|
| `file_data` | string | 是 | 无 | - | 文件的 Base64 编码字符串 | 上游传入 |
| `file_name` | string | 否 | `""` | - | 文件名（含扩展名），用于补充展示和文本类辅助识别 | 上游传入 |

**输入示例：**

```json
{
  "file_data": "JVBERi0xLjQK...",
  "file_name": "policy_2024.pdf"
}
```

**输出参数：**

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `file_name` | string | 文件名 |
| `file_extension` | string | 文件扩展名（小写），如 `pdf`、`docx`、`xlsx` |
| `mime_type` | string | MIME 类型，如 `application/pdf` |
| `file_category` | string | 文件大类：`document` / `image` / `text` / `unknown` |
| `file_size` | integer | 文件大小（字节） |
| `file_size_readable` | string | 可读的文件大小，如 `1.5 MB`、`320 KB` |
| `doc_properties` | object | 文档类型文件特有属性（PDF/Word/Excel），非文档类型为空对象 |
| `image_properties` | object | 图片类型文件特有属性，非图片类型为空对象 |
| `text_properties` | object | 文本类型文件特有属性，非文本类型为空对象 |

**doc_properties 子结构：**

| 字段名 | 类型 | 适用类型 | 说明 |
|--------|------|----------|------|
| `page_count` | integer | PDF | PDF 总页数 |
| `title` | string | PDF/Word | 文档标题 |
| `author` | string | PDF/Word | 文档作者 |
| `creation_date` | string | PDF/Word/Excel | 文档创建时间（ISO 格式，如 `2026-02-05T23:33:22Z`） |
| `modification_date` | string | PDF/Word/Excel | 文档修改时间（ISO 格式，如 `2026-04-11T21:54:02+08:00`） |
| `paragraph_count` | integer | Word | Word 段落数 |
| `table_count` | integer | Word | Word 表格数 |
| `sheet_names` | array[object] | Excel | Excel 的 Sheet 名称对象列表，结构为 `[{ "name": "Sheet1" }]` |
| `sheet_count` | integer | Excel | Excel 的 Sheet 数量 |

**image_properties 子结构：**

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `width` | integer | 图片宽度（像素） |
| `height` | integer | 图片高度（像素） |
| `color_mode` | string | 色彩模式，如 `RGB`、`RGBA`、`L`（灰度） |

**text_properties 子结构：**

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `encoding` | string | 检测到的文本编码，如 `utf-8`、`gbk`、`ascii` |
| `line_count` | integer | 文本行数 |
| `char_count` | integer | 字符数 |

**输出示例（PDF）：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "file_name": "policy_2024.pdf",
    "file_extension": "pdf",
    "mime_type": "application/pdf",
    "file_category": "document",
    "file_size": 1048576,
    "file_size_readable": "1.0 MB",
    "doc_properties": {
      "page_count": 28,
      "title": "2024年度政策汇编",
      "author": "合规部",
      "creation_date": "2026-02-05T23:33:22Z",
      "modification_date": "2026-04-11T21:54:02+08:00"
    },
    "image_properties": {},
    "text_properties": {}
  }
}
```

**输出示例（Excel）：**

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "file_name": "financial_report.xlsx",
    "file_extension": "xlsx",
    "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "file_category": "document",
    "file_size": 256000,
    "file_size_readable": "250.0 KB",
    "doc_properties": {
      "sheet_names": [
        {"name": "Summary"},
        {"name": "Revenue"},
        {"name": "Expenses"}
      ],
      "sheet_count": 3,
      "creation_date": "2026-04-14T10:30:00+00:00",
      "modification_date": "2026-04-14T10:30:00+00:00"
    },
    "image_properties": {},
    "text_properties": {}
  }
}
```

**处理逻辑：**

1. Base64 解码文件数据
2. 读取文件头部 magic bytes（前 32 字节）匹配签名，识别 MIME 类型；不会仅凭文件后缀将未知二进制数据判定为文档类型
3. Office Open XML 格式（docx/xlsx/pptx）本质是 ZIP 包，通过读取内部 `[Content_Types].xml` 区分具体类型
4. 文本文件作为兜底判定（无 NULL 字节的文件视为文本）
5. 判定文件大类：document / image / text / unknown
6. 按类型提取属性：
   - PDF：使用 PyMuPDF 读取页数、文档属性（标题、作者、创建时间、修改时间）
   - Word：使用 python-docx 读取段落数、表格数和文档属性（标题、作者、创建时间、修改时间）
   - Excel：使用 openpyxl 的只读模式获取 Sheet 列表和文档属性（创建时间、修改时间）
   - 图片：使用 Pillow 读取尺寸和色彩模式
   - 文本：使用 chardet 检测编码，统计行数和字符数
7. 组装并返回结果

**类型检测支持列表：**

| magic bytes 签名 | MIME 类型 | 扩展名 | 说明 |
|---|---|---|---|
| `%PDF` | `application/pdf` | pdf | PDF 文档 |
| PK(ZIP) + `[Content_Types].xml` | .../wordprocessingml.document | docx | Word 文档 |
| PK(ZIP) + `[Content_Types].xml` | .../spreadsheetml.sheet | xlsx | Excel 文档 |
| PK(ZIP) + `[Content_Types].xml` | .../presentationml.presentation | pptx | PPT 文档 |
| `\xff\xd8\xff` | `image/jpeg` | jpg | JPEG 图片 |
| `\x89PNG` | `image/png` | png | PNG 图片 |
| `GIF8` | `image/gif` | gif | GIF 图片 |
| `RIFF` + `WEBP` | `image/webp` | webp | WebP 图片 |
| `BM` | `image/bmp` | bmp | BMP 图片 |

**错误返回说明：**

| 错误码 | 含义 |
|--------|------|
| 400 | 参数校验失败，包括 Base64 解码失败、输入类型错误、必填项为空 |
| 500 | 未预期异常或业务处理失败 |

**说明：**

- 文件类型无法识别不是错误场景，返回 `code=200`
- 当文件无法识别时，通过 `file_category=unknown`、`mime_type=application/octet-stream` 表达结果

**使用场景：**

1. **文件路由预判**：在文档解析流程开始前，先通过 file_meta_extractor 识别文件类型，然后在模板编排中用条件节点路由到 pdf_parser / word_parser / excel_parser / image_parser
2. **文件上传校验**：检查用户上传文件的类型和大小是否符合要求，不合规时提前拦截
3. **AI 阅读入口**：展示文件基本信息（类型、页数、Sheet 列表、创建/修改时间等），供用户确认后再进行详细解析

## 4. 附录

### 4.1 术语表

| 术语               | 说明                                                         |
| ------------------ | ------------------------------------------------------------ |
| 指标               | 金融业务指标，如资产收益率、净利润等                         |
| 场景               | 指标查询场景，包括财务分析、财务客群、同业、管会、监管5个口径 |
| 财务分析（cwfx）   | 财务分析场景，查询除银行业之外的各行各业的财务指标           |
| 财务客群（cwfxkq） | 财务客群场景，查询银行内部客群的财务标准值指标               |
| 同业（tj_ty）      | 同业场景，查询银行同业对比指标                               |
| 管会（ncma）       | 管会场景，查询银行内部管理会计指标                           |
| 监管（jg）         | 监管场景，查询银行监管报表指标                               |
| 时讯与晨报（rtbn） | 时讯与晨报场景 |
| MDI接口            | Multi-Dimensional Index，多维指标查询接口                    |
| ESF接口            | Enterprise Service Framework，企业服务框架接口               |
| Function Call      | LLM的函数调用能力，使模型能够调用外部函数                    |
| Rerank             | 重排序，使用专门的模型对检索结果重新打分排序                 |
| 实体               | 从文本中提取的结构化信息，如指标名称、时间、机构等           |
| 向量召回           | 通过向量相似度检索相关文档                                   |
| 文生图（Text-to-Image） | 根据自然语言描述生成图像的AI技术                        |
| NER                | Named Entity Recognition，命名实体识别，从文本中识别人名、地名、机构名等实体 |
| 分词（Tokenization）| 将连续文本切分为词语或子词单元的过程                        |
| 词性标注（POS Tagging）| Part-of-Speech Tagging，为每个词语标注其语法类别（名词、动词等） |
| 关键词提取         | 从文本中自动识别最能代表文本主题的重要词语                   |
| 主题识别           | 自动识别文本所属的主题类别或领域                             |
| 情感分析           | 识别文本中表达的情感倾向（正面、负面、中性）                 |
| 实体位置标注       | 记录实体在原文中的起始和结束位置（字符偏移量）               |
| 多模态             | 涉及多种数据形式（如文本、图像、语音）的AI处理能力           |

### 4.2 场景映射表

| 场景英文名 | 场景中文名         | 数据来源 | 主要用途             |
| ---------- | ------------------ | -------- | -------------------- |
| cwfx       | 上市公司标准值口径 | MDI接口  | 查询各行业财务指标   |
| cwfxkq     | 行内客户标准值口径 | MDI接口  | 查询客群财务指标     |
| tj_ty      | 同业指标口径       | MDI接口  | 查询同业对比指标     |
| ncma       | 内部经营指标口径   | 安鲸接口 | 查询内部管理会计指标 |
| jg         | 监管指标口径       | MDI接口  | 查询监管报表指标     |
