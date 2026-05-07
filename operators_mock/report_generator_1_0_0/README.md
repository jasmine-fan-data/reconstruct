## 1. 基本信息

算子名称：报告生成算子

算子编号：report_generator

## 2. 功能概述

将上游大模型输出的富文本与各节点（图片、表格、代码块、卡片等）元信息解析聚合为统一的 Markdown 富文本，适用于报告生成、内容整合等场景。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `raw_text` | string | 是 | 无 | - | 上游大模型的富文本输出，可能包含 thinking 标签 |
| `metadata` | object | 否 | `{}` | - | 富文本元信息，可包含 image、card、table、code 字段 |

`metadata` 子结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `image` | object | 否 | 图片信息，包含 url、alt、action 字段 |
| `card` | object | 否 | 卡片信息，包含 title、desc、action_payload 字段 |
| `table` | object | 否 | 表格信息，包含 headers 和 rows 字段 |
| `code` | object | 否 | 代码信息，包含 language 和 content 字段 |

`image` 子结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `url` | string | 是 | 图片的 URL 地址 |
| `alt` | string | 否 | 图片替代文本描述 |
| `action` | string | 否 | 图片交互动作类型 |

`card` 子结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `title` | string | 否 | 卡片标题 |
| `desc` | string | 否 | 卡片描述内容 |
| `action_payload` | object | 否 | 卡片关联的操作载荷数据 |

`table` 子结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `headers` | array | 是 | 表头列表，每项包含 column 字段 |
| `rows` | array | 是 | 数据行列表，每行包含 row 单元格数组 |

`code` 子结构如下：

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `language` | string | 否 | 编程语言标识，如 python、javascript |
| `content` | string | 是 | 代码文本内容 |

输入参数示例：

```json
{
  "raw_text": "这是大模型的输出结果，可能包含<thinking>思考过程</thinking>以及正文内容。",
  "metadata": {
    "image": {
      "url": "https://example.com/chart.png",
      "alt": "月度趋势图",
      "action": "preview_image"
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
    },
    "card": {
      "title": "执行全量测试套件",
      "desc": "运行完整的单元测试、集成测试和E2E测试，生成覆盖率报告",
      "action_payload": {
        "action": "run_test_suite",
        "test_types": ["unit", "integration", "e2e"],
        "parallel": true
      }
    }
  }
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `data` | string | 生成的 Markdown 富文本字符串 |

输出参数示例：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": "这是大模型的输出结果，可能包含以及正文内容。\n\n![月度趋势图](https://example.com/chart.png)\n\n| 指标 | 数量 |\n| --- | --- |\n| DAU | 500000 |\n| MAU | 2000000 |\n\n```python\nprint('Hello, World!')\n```\n\n**执行全量测试套件**\n\n运行完整的单元测试、集成测试和E2E测试，生成覆盖率报告\n\n<details>\n<summary>操作详情</summary>\n\n```json\n{\n  \"action\": \"run_test_suite\",\n  \"test_types\": [\"unit\", \"integration\", \"e2e\"],\n  \"parallel\": true\n}\n```\n\n</details>"
}
```

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import json
from report_generator_1_0_0.main import run


if __name__ == "__main__":
    demo_input = {
        "raw_text": "这是大模型的输出结果，可能包含<thinking>思考过程</thinking>以及正文内容。",
        "metadata": {
            "image": {
                "url": "https://example.com/chart.png",
                "alt": "月度趋势图",
                "action": "preview_image"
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
            },
            "card": {
                "title": "执行全量测试套件",
                "desc": "运行完整的单元测试、集成测试和E2E测试，生成覆盖率报告",
                "action_payload": {
                    "action": "run_test_suite",
                    "test_types": ["unit", "integration", "e2e"],
                    "parallel": True
                }
            }
        }
    }

    out = run(demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```
.
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

**公共服务说明**：

本算子不适用 `llm_service` 等公共服务字段。
本算子使用自定义的富文本元信息聚合逻辑，无需调用外部 LLM 服务。

**文本清洗特性**：

1. **移除 thinking 标签**：自动清除 `<thinking>...</thinking>` 标签及其内容
2. **移除 think 标签**：清除 `<think />` 等自闭合标签
3. **合并空行**：连续多个空行合并为最多两个换行

**Markdown 构建特性**：

1. **图片块**：将图片元信息转换为 `![alt](url)` 格式
2. **表格块**：将 headers 和 rows 转换为 Markdown 表格语法
3. **代码块**：将代码数据转换为带语言标识的 Markdown 代码块
4. **卡片块**：将卡片数据转换为加粗标题、描述和可展开的操作详情

**异常处理说明**：

| 异常类型 | 状态码 | 说明 |
| --- | --- | --- |
| `ValueError` | 400 | 参数校验失败，如 raw_text 非字符串、metadata 非对象 |
| `ValueError` | 400 | raw_text 和 metadata 同时为空 |
| 其他 `Exception` | 500 | 业务处理失败，记录异常堆栈 |

**状态码说明**：

| 状态码 | 说明 | 使用场景 |
| --- | --- | --- |
| 200 | 请求成功 | 算子执行成功，返回完整的 Markdown 富文本 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或 raw_text 和 metadata 同时为空 |
| 500 | 业务处理失败 | 执行过程中发生异常或业务逻辑处理失败 |

**处理逻辑说明**：

1. 提取输入参数 `raw_text` 和 `metadata`
2. 校验参数类型（raw_text 必须为字符串，metadata 必须为对象）
3. 校验 raw_text 和 metadata 不能同时为空
4. 调用 `generate_report` 函数生成 Markdown 富文本
5. 返回标准响应格式

**依赖说明**：

| 库名 | 说明 |
| --- | --- |
| re | Python 内置库，用于正则表达式匹配（移除 thinking 标签） |
| json | Python 内置库，用于 JSON 序列化（卡片操作载荷） |

注：本算子无外部依赖库，纯 Python 内置模块实现。
