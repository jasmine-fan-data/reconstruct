# report_generator_1_0_0 -- 报告生成算子

## 功能说明

将上游传入的大模型节点富文本输出，以及各个节点的自然语言文本、图片/图表引用、代码块、卡片等内容形式的数据进行解析聚合，生成统一的 Markdown 富文本格式输出。

## 目录结构

```
report_generator_1_0_0/
├── main.py         # 算子入口，提供 run() 函数
├── core.py         # 报告生成核心逻辑
├── operator.yml    # 算子描述文件（输入输出参数定义）
├── response.py     # 响应结构定义
├── log.py          # 日志配置
└── README.md
```

## 快速开始

### 运行测试

```bash
uv run python operators_mock/report_generator_1_0_0/main.py
```

## 输入参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `raw_text` | string | 是 | 上游大模型的富文本输出，可能包含 thinking 标签等内容 |
| `metadata` | object | 否 | 富文本元信息，包含 image、card、table、code 等可选字段 |

### metadata 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `image` | object | 图片元信息，包含 url、alt、action |
| `card` | object | 卡片元信息，包含 title、desc、action_payload |
| `table` | object | 结构化表格，包含 headers（列定义）和 rows（数据行） |
| `code` | object | 代码块，包含 language 和 content |

## 输出结果

| 字段 | 类型 | 说明 |
|------|------|------|
| `code` | int | 状态码（200 成功，400 参数错误，500 业务失败） |
| `msg` | string | 响应消息 |
| `data` | string | 生成的 Markdown 富文本 |

## 使用示例

```python
from main import run

# 完整输入示例
result = run({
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
            "desc": "运行完整的单元测试、集成测试和E2E测试",
            "action_payload": {
                "action": "run_test_suite",
                "test_types": ["unit", "integration", "e2e"]
            }
        }
    }
})
# result["data"] 为聚合后的 Markdown 富文本
```

## 注意事项

- `raw_text` 和 `metadata` 不能同时为空，否则返回参数校验失败
- metadata 中各字段均为可选，只处理存在的字段
- 输出组装顺序：清洗后文本 -> 图片 -> 表格 -> 代码块 -> 卡片
- 本算子为纯规则处理，不依赖外部服务（无 LLM 调用）
