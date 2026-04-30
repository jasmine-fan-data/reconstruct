# Result Formatter 算子

**版本**: 1.0.0
**类型**: 回答生成算子

---

## 功能说明

根据指标查询结果调用 LLM 模型生成自然语言回答，并在答案后附带渲染的表格内容。输出格式与 `answer_aggregator` 完全一致，可直接作为最终响应返回。

---

## 快速开始

### 安装依赖

```bash
pip install pandas requests
```

### 基本使用

```python
from operators_mock.result_formatter.main import run

# 准备输入参数
inputs = {
    "messages": [
        {
            "role": "user",
            "content": "2023年上海分行的营业收入是多少？"
        }
    ],
    "query_result": [
        {
            "request_type": "mdi",
            "scene": "ncma_index",
            "data": [
                {
                    "指标名称": "营业收入",
                    "分行名称": "上海分行",
                    "指标值": 1000000.00,
                    "单位": "万元",
                    "日期": "2023-12-31"
                }
            ]
        }
    ],
    "llm_service": {
        "base_url": "https://api.xxx.com/v1",
        "api_key": "sk-xxxx",
        "model_name": "qwen2.5-72b",
        "temperature": 0.3
    }
}

# 调用算子
result = run(inputs)

# 输出结果
print(result)
```

---

## 输入参数

| 参数名               | 类型   | 必填 | 说明             |
| -------------------- | ------ | ---- | ---------------- |
| `messages`         | array  | 是   | 用户对话历史     |
| `query_result`     | array  | 是   | 指标查询结果     |
| `llm_service`      | object | 是   | LLM 服务配置     |
| `rewritten_query`  | string | 否   | 重写后的问题     |
| `expanded_queries` | array  | 否   | 扩展后的问题列表 |

### LLM 服务配置

```json
{
  "base_url": "https://api.xxx.com/v1",
  "api_key": "sk-xxxx",
  "model_name": "qwen2.5-72b",
  "temperature": 0.3
}
```

---

## 输出格式

OpenAI 兼容格式：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "id": "chatcmpl-xxx",
    "object": "chat.completion",
    "model": "qwen2.5-72b",
    "choices": [
      {
        "index": 0,
        "message": {
          "role": "assistant",
          "content": "LLM生成的回答\n\n表格内容",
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
}
```

---

## 支持的场景

| 场景标识         | 场景名称           | 数据来源             |
| ---------------- | ------------------ | -------------------- |
| `ncma_index`   | 内部经营指标口径   | 管理会计系统         |
| `cwfx_index`   | 上市公司标准值口径 | 财务分析组件         |
| `cwfxkq_index` | 行内客户标准值口径 | 财务分析组件         |
| `jg_index`     | 监管指标口径       | 金融监管统计报送系统 |
| `tj_ty_index`  | 同业指标口径       | 金融监管统计报送系统 |

---

## 运行测试

```bash
# 运行测试用例
python test_cases.py

# 或运行 main.py 中的示例
python main.py
```

---

## 特点

✅ **智能回答**：使用 LLM 生成专业的自然语言回答
✅ **表格展示**：自动将查询结果转换为 Markdown 表格
✅ **多场景支持**：支持多个场景的数据同时展示
✅ **统一格式**：输出格式与 answer_aggregator 一致
✅ **错误处理**：完善的异常处理和日志记录

---

## 注意事项

1. **LLM 服务**：需要一个兼容 OpenAI API 的 LLM 服务
2. **超时设置**：默认超时 60 秒，可根据需要调整
3. **Token 消耗**：表格内容较多时会消耗较多 Token
4. **错误处理**：LLM 调用失败时仍会返回表格内容

---

## 更多信息

- 详细开发文档：[DEVELOPMENT_SUMMARY.md](./DEVELOPMENT_SUMMARY.md)
- 算子配置：[operator.yml](./operator.yml)
- 测试用例：[test_cases.py](./test_cases.py)

---

**维护者**: znwd-engine 团队
**最后更新**: 2025-12-26
