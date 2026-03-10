#### 文本分析算子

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


