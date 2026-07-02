## 1. 基本信息

算子名称：文本归纳总结算子 

算子编号：text_summarizer

## 2. 功能概述

对长文本或多段内容进行语义压缩与重点提炼。支持两种总结形式：摘要型总结（对原文进行高度压缩，突出重点内容）和要点型总结（以条目化的树形结构组织提炼出的要点）。适用于文档总结、内容压缩等场景，帮助用户快速获取长文档的核心信息。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
|--------|------|----------|--------|----------|------|
| `summary_type` | string | 是 | 无 | summary / tree | 总结类型：summary为摘要型，tree为要点型 |
| `content` | array | 是 | [] | - | 待总结的文档内容列表，每项包含content和doc_name |
| `llm_service` | object | 是 | {} | - | LLM服务连接信息（base_url/api_key/model_name） |
| `summary_config` | object | 否 | {} | - | 总结配置参数（summary_max_len/summary_max_words/tree_level等） |

**content 数组元素结构：**

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `content` | string | 文档的文本内容 |
| `doc_name` | string | 文档名称（用于标识文档来源） |

**summary_config 结构：**

| 字段名 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `summary_max_len` | string | 25000 | 总结输出的最大字符长度 |
| `summary_max_words` | string | 51000 | 输入文本的最大字数 |
| `summary_min_words` | string | 100 | 输入文本的最小字数 |
| `summary_min_workers` | string | 1 | 并行处理的最小工作线程数 |
| `tree_level` | string | 3 | 要点型总结的层级深度（仅tree类型有效） |

**输入示例（摘要型）：**
```json
{
  "summary_type": "summary",
  "content": [
    {
      "content": "2023年度财务报告显示，公司总营收达到150亿元，同比增长15%。其中，主营业务收入120亿元，占比80%...",
      "doc_name": "财务对比分析v1"
    },
    {
      "content": "慢性病管理市场规模持续扩大，预计2025年将突破5000亿元...",
      "doc_name": "慢性病行业研究报告"
    }
  ],
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "qwen2.5-7b"
  }
}
```

**输入示例（要点型）：**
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
  "summary_config": { "tree_level": "4" }
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `success` | boolean | 处理是否成功 |
| `summary_type` | string | 总结类型（与输入一致） |
| `summary` | array | 摘要型总结结果列表（summary类型时返回），每项为JSON字符串 |
| `tree_summary` | array | 要点型总结结果列表（tree类型时返回），每项为JSON字符串 |

**输出示例（摘要型）：**
```json
{
  "success": true,
  "summary_type": "summary",
  "summary": [
    { "result": "{\"doc_name\": \"财务对比分析v1\", \"summary\": \"公司2023年总营收150亿元，同比增长15%，主营业务收入120亿元占比80%...\" }" }
  ],
  "tree_summary": []
}
```

**输出示例（要点型）：**
```json
{
  "success": true,
  "summary_type": "tree",
  "summary": [],
  "tree_summary": [
    {
      "result": "{\"doc_name\": \"智能制造行业研究报告\", \"key_points\": [{\"level\": 1, \"title\": \"市场概况\", \"children\": [{\"level\": 2, \"title\": \"市场规模\", \"content\": \"2025年市场规模超过4万亿元\"}]}]}"
    }
  ]
}
```

## 4. 使用示例

```python
# -*- coding: utf-8 -*-

import znwd_operators
import json


if __name__ == "__main__":
    demo_input = {
        "summary_type": "summary",
        "content": [
            {
                "content": "2023年度财务报告显示，公司总营收达到150亿元，同比增长15%。其中，主营业务收入120亿元，占比80%...",
                "doc_name": "财务对比分析v1"
            }
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen3-14B"
        }
    }

    out = znwd_operators.run("text_summarizer_1_0_0", demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

**目录结构：**
```
.
├── README.md
├── core.py                # 核心逻辑（生成摘要型/要点型总结）
├── main.py                # 算子入口函数（参数校验、错误捕获）
├── operator.yml           # 算子描述文件
├── log.py                 # 日志配置
└── response.py            # 标准响应封装
```

**处理逻辑：**
1. 参数校验：验证summary_type、content、llm_service必填，验证summary_type取值有效性
2. 根据summary_type执行对应总结：
   - summary：生成摘要型总结，每个文档输出连贯的摘要文本
   - tree：生成要点型总结，输出树形结构的要点列表
3. 错误处理：所有异常均在算子内部捕获，不向外抛出

**异常处理规范：**
- `run()` 函数禁止向外抛出异常，使用 `try-except Exception` 包裹整个函数逻辑
- 使用 `logger.exception()` 记录完整异常堆栈
- 异常时返回 `ResponseCode.BUSINESS_FAIL`（500）或对应的自定义错误码
- 在 `msg` 字段中包含具体错误原因，便于问题定位

**自定义错误码：**

| 错误码 | 说明 |
|--------|------|
| 501 | LLM服务调用失败 |

**标准状态码：**

| 状态码 | 说明 | 使用场景 |
|--------|------|----------|
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 算子执行过程中发生异常或业务逻辑处理失败 |

**使用场景：**
1. 文档总结：对长篇研究报告、分析文档进行快速总结
2. 内容压缩：将多份相关文档压缩为简洁的摘要
3. 会议纪要：对会议记录进行结构化总结
4. 知识提取：从大量文档中提取关键知识点
