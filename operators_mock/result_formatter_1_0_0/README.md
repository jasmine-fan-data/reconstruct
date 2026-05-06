## 1. 基本信息

算子名称：命名实体识别算子 

算子编号：ner_extractor

## 2. 功能概述

从文本中抽取可被检索、关联、统计的关键实体信息。支持通用实体类型（人名、机构名、地点、时间、金额、编号）以及自定义业务实体（资产、系统名、项目名等）。支持实体位置标注和出现频次统计，结果可直接作为检索增强信号或 Function Call 参数来源。

**与 entity_extractor 算子的关系：**
- `entity_extractor`：专用于指标问答场景，提取指标名、时间、行业、机构等金融业务实体，输出结构固定
- `ner_extractor`：通用命名实体识别，支持更广泛的实体类型，输出结构灵活，可配置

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
| `text` | string | 是 | 无 | - | 待抽取的文本内容 |
| `entity_types` | array | 否 | ["PER","ORG","LOC","TIME","MONEY"] | PER / ORG / LOC / TIME / MONEY / NUM / PRODUCT / EVENT / KPI | 需要识别的实体类型列表 |
| `custom_entities` | array | 否 | [] | - | 自定义业务实体配置 |
| `return_positions` | boolean | 否 | true | - | 是否返回实体位置信息（start_offset, end_offset） |
| `return_frequency` | boolean | 否 | true | - | 是否返回出现频次 |
| `return_context` | boolean | 否 | false | - | 是否返回实体上下文 |
| `context_window` | int | 否 | 20 | 5-50 | 上下文窗口大小（字符数） |
| `llm_service` | json | 是 | 无 | - | LLM服务连接信息 |

**entity_types 预定义类型：**

| 类型标识 | 类型名称 | 说明 |
|----------|----------|------|
| `PER` | 人名 | 人物姓名，如：张三、李四 |
| `ORG` | 机构名 | 组织机构名称，如：浦发银行、阿里巴巴 |
| `LOC` | 地点 | 地理位置名称，如：上海市、长三角地区 |
| `TIME` | 时间 | 时间表达式，如：2024年、上个月、第三季度 |
| `MONEY` | 金额 | 金额数值，如：100万元、5000美元 |
| `NUM` | 编号 | 各类编号，如：身份证号、合同编号、订单号 |
| `PRODUCT` | 产品 | 产品名称，如：信用卡、理财产品 |
| `EVENT` | 事件 | 事件名称，如：年度报告、股东大会 |
| `KPI` | 指标 | 指标名称，如：营业收入、净利润 |

**custom_entities 结构：**
```json
[
  {
    "type_id": "ASSET",
    "type_name": "资产类型",
    "examples": [{"item": "固定资产"}, {"item": "流动资产"}, {"item": "无形资产"}],
    "description": "企业资产分类"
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
      "examples": [{"item": "固定资产"}, {"item": "流动资产"}, {"item": "无形资产"}],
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

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `entities` | array | 识别出的实体列表 |
| `entity_summary` | object | 实体统计摘要（按类型分组计数） |

**entities 数组元素结构：**
| 字段名 | 类型 | 说明 |
|--------|------|------|
| `text` | string | 实体文本 |
| `type` | string | 实体类型标识 |
| `type_name` | string | 实体类型名称 |
| `start_offset` | int | 起始位置（字符偏移，return_positions=true时） |
| `end_offset` | int | 结束位置（字符偏移，return_positions=true时） |
| `frequency` | int | 出现频次（return_frequency=true时） |
| `context` | string | 实体上下文（return_context=true时） |
| `confidence` | float | 置信度（0-1） |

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

## 4. 使用示例

```python
# -*- coding: utf-8 -*-

import znwd_operators
import json


if __name__ == "__main__":
    demo_input = {
        "text": "2024年第三季度，浦发银行上海分行的张经理负责处理了一笔500万元的企业贷款申请，涉及固定资产抵押。该笔贷款已于2024年10月15日完成审批。",
        "entity_types": ["PER", "ORG", "LOC", "TIME", "MONEY"],
        "custom_entities": [
            {
                "type_id": "ASSET",
                "type_name": "资产类型",
                "examples": [{"item": "固定资产"}, {"item": "流动资产"}, {"item": "无形资产"}],
                "description": "企业资产分类"
            }
        ],
        "return_positions": True,
        "return_frequency": True,
        "return_context": True,
        "context_window": 20,
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen3-14B"
        }
    }

    out = znwd_operators.run("ner_extractor_1_0_0", demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

**目录结构：**
```
.
├── README.md
├── core.py                # 核心逻辑（LLM调用、实体提取与解析、位置计算、频次统计、上下文提取）
├── log.py                 # 日志配置
├── main.py                # 算子入口函数（参数校验、错误捕获）
├── operator.yml           # 算子描述文件
└── response.py            # 标准响应封装（错误类型定义）
```

**处理逻辑：**
1. 参数校验：验证text、llm_service必填，验证entity_types、custom_entities、context_window格式
2. 构建提示词：根据预定义实体类型和自定义实体类型构建NER系统提示词
3. 调用LLM：向配置的LLM服务发送请求，获取实体识别结果
4. 解析响应：解析LLM返回的JSON结果，提取实体列表
5. 丰富实体信息：根据参数设置，为实体添加位置信息、频次统计、上下文片段
6. 构建统计摘要：按实体类型分组统计数量
7. 错误处理：所有异常均在算子内部捕获，不向外抛出

**异常处理规范：**
- `run()` 函数禁止向外抛出异常，使用 `try-except Exception` 包裹整个函数逻辑
- 使用 `logger.exception()` 记录完整异常堆栈
- 异常时返回 `ResponseCode.BUSINESS_FAIL`（500）或对应的自定义错误码
- 在 `msg` 字段中包含具体错误原因，便于问题定位

**自定义错误码：**

| 错误码 | 说明 |
|--------|------|
| 400 | 参数校验失败 |
| 500 | 业务处理失败 |

**使用场景：**
1. 检索增强：提取实体作为检索关键词，提升召回精度
2. 问题拆解：识别多个实体后分别处理，支持复杂问题分解
3. Function Call 参数来源：将识别的实体作为下游 API 调用的参数