## 1. 基本信息

算子名称：文本分析算子 

算子编号：text_analyzer

## 2. 功能概述

对文本进行深层语言学与语义分析，为检索和生成提供基础信号。支持分词、词性标注、关键词提取、主题识别、意图识别，可选情感/风险倾向分析。输出结果可作为意图识别、问题改写的辅助输入。

## 3. 参数说明

### 3.1 输入参数

<style>
table { width: 100%; }
th:nth-child(1) { width: 15%; }  /* 参数名 */
th:nth-child(2) { width: 8%; }   /* 类型 */
th:nth-child(3) { width: 8%; }   /* 是否必填 */
th:nth-child(4) { width: 12%; }  /* 默认值 */
th:nth-child(5) { width: 20%; }  /* 取值范围 */
th:nth-child(6) { width: 37%; }  /* 说明 */
</style>

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
|--------|------|----------|--------|----------|------|
| `text` | string | 是 | 无 | - | 待分析的文本内容 |
| `analysis_types` | array | 是 | 无 | tokenization / pos_tagging / keywords / topic / intent / sentiment / risk | 分析类型列表 |
| `top_k_keywords` | int | 否 | 10 | 1-50 | 关键词提取数量 |
| `topic_options` | array | 否 | [] | - | 主题候选列表（为空则自动识别） |
| `intent_options` | array | 否 | [] | - | 意图候选列表（为空则自动识别） |
| `llm_service` | json | 条件必填 | 无 | - | LLM服务连接信息（keywords/topic/intent/sentiment/risk时必填） |

**analysis_types 可选值说明：**

| 类型标识 | 类型名称 | 说明 | 是否需要LLM |
|----------|----------|------|-------------|
| `tokenization` | 分词 | 将文本切分为词语序列 | 否 |
| `pos_tagging` | 词性标注 | 为每个词标注词性（名词、动词等） | 否 |
| `keywords` | 关键词提取 | 提取文本关键词及权重 | 是 |
| `topic` | 主题识别 | 识别文本所属主题类别 | 是 |
| `intent` | 意图识别 | 识别用户意图 | 是 |
| `sentiment` | 情感分析 | 分析文本情感倾向（正面/负面/中性） | 是 |
| `risk` | 风险分析 | 识别文本中的风险信号 | 是 |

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

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `tokens` | array | 分词结果（analysis_types含tokenization时返回） |
| `pos_tags` | array | 词性标注结果（analysis_types含pos_tagging时返回） |
| `keywords` | array | 关键词及权重（analysis_types含keywords时返回） |
| `topic` | object | 主题识别结果（analysis_types含topic时返回） |
| `intent` | object | 意图识别结果（analysis_types含intent时返回） |
| `sentiment` | object | 情感分析结果（analysis_types含sentiment时返回） |
| `risk` | object | 风险分析结果（analysis_types含risk时返回） |

**输出示例：**
```json
{
  "tokens": [
    {"token": "我"}, {"token": "想"}, {"token": "了解"}, {"token": "一下"},
    {"token": "你们"}, {"token": "银行"}, {"token": "的"}, {"token": "信用卡"},
    {"token": "分期"}, {"token": "手续费"}, {"token": "是"}, {"token": "怎么"},
    {"token": "计算"}, {"token": "的"}, {"token": "，"}, {"token": "最近"},
    {"token": "有"}, {"token": "什么"}, {"token": "优惠"}, {"token": "活动"},
    {"token": "吗"}, {"token": "？"}
  ],
  "pos_tags": [
    {"token": "我", "pos": "r", "pos_name": "代词"},
    {"token": "想", "pos": "v", "pos_name": "动词"},
    {"token": "了解", "pos": "v", "pos_name": "动词"},
    {"token": "银行", "pos": "n", "pos_name": "名词"},
    {"token": "信用卡", "pos": "n", "pos_name": "名词"},
    {"token": "手续费", "pos": "n", "pos_name": "名词"}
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

## 4. 使用示例

```python
# -*- coding: utf-8 -*-

import znwd_operators
import json


if __name__ == "__main__":
    demo_input = {
        "text": "我想了解一下你们银行的信用卡分期手续费是怎么计算的，最近有什么优惠活动吗？",
        "analysis_types": [
            {"type": "tokenization"},
            {"type": "pos_tagging"},
            {"type": "keywords"},
            {"type": "topic"},
            {"type": "intent"},
            {"type": "sentiment"}
        ],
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
            {"option": "咨询问题"}
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen3-14B"
        }
    }

    out = znwd_operators.run("text_analyzer_1_0_0", demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

**目录结构：**
```
.
├── README.md
├── core.py                # 核心逻辑（分词、词性标注、LLM调用、关键词提取、主题/意图/情感/风险分析）
├── log.py                 # 日志配置
├── main.py                # 算子入口函数（参数校验、错误捕获）
├── operator.yml           # 算子描述文件
└── response.py            # 标准响应封装（错误类型定义）
```

**处理逻辑：**
1. 参数校验：验证text、analysis_types必填，验证分析类型有效性，验证LLM服务配置（如需要）
2. 执行分析：根据analysis_types依次执行各类分析
   - tokenization：使用jieba分词
   - pos_tagging：使用jieba.posseg进行词性标注
   - keywords：调用LLM提取关键词及权重
   - topic：调用LLM识别主题（支持候选列表）
   - intent：调用LLM识别意图（支持候选列表）
   - sentiment：调用LLM进行情感分析
   - risk：调用LLM进行风险分析
3. 错误处理：所有异常均在算子内部捕获，不向外抛出

**使用场景：**
1. 辅助问题改写：基于关键词和主题信息进行问题改写和扩展
2. 辅助意图识别：提供文本特征作为意图判断的辅助输入
3. 检索优化：利用分词和关键词提取结果优化检索策略
4. 内容审核：通过情感分析和风险分析识别异常内容