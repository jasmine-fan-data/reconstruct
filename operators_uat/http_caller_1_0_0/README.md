## 1. 基本信息

算子名称：HTTP调用算子

算子编号：http_caller

## 2. 功能概述

通用 HTTP 请求调用算子，用于编排流程中接入基础 REST 接口。支持同步请求、自定义查询参数与请求头、常见请求体格式。

若目标接口需要认证信息，调用方应直接将认证内容写入 `headers` 或 `query_params`，例如 Bearer Token 可写入 `headers.Authorization`，API Key 可写入 `headers.X-API-Key` 或 `query_params.token`。

### 2.1 能力边界
- **可支持**：同步 REST 请求、`GET/POST/PUT/PATCH/DELETE`、查询参数、请求头、JSON 请求体、原始文本请求体、`application/x-www-form-urlencoded`、超时控制。
- **不支持**：重试/降级/回退、流式响应、文件上传下载、`multipart/form-data`、代理、Cookie/Session 管理、动态对象结构输入输出。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `url` | string | 是 | 无 | - | 请求的目标 URL |
| `method` | string | 否 | `POST` | `GET/POST/PUT/PATCH/DELETE` | HTTP 请求方法 |
| `query_params` | string | 否 | `{}` | 合法 JSON 对象字符串 | 查询参数 |
| `headers` | string | 否 | `{}` | 合法 JSON 对象字符串 | 请求头 |
| `body` | string | 否 | 空串 | - | 请求体内容 |
| `body_type` | string | 否 | `json` | `json/raw/form_urlencoded` | 请求体编码方式 |
| `timeout_seconds` | integer | 否 | 30 | `1-300` | 超时时间，单位秒 |

输入参数示例：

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

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `status` | integer | 目标接口返回的 HTTP 状态码 |
| `response` | string | 响应体原文 |
| `total_time` | float | 从发起请求到收到完整响应所花费的总时间 |
| `response_size` | integer | 响应体的字节数 |
| `response_headers` | string | 响应头，JSON 对象字符串 |
| `final_url` | string | 实际请求完成后的 URL |
| `error_message` | string | 请求失败时的错误原因，成功时为空 |

输出参数示例：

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

## 4. 使用示例

可使用 Python 代码节点，参考此方式进行调用。

```python
# -*- coding: utf-8 -*-

import znwd_operators
import json

if __name__ == "__main__":
    demo_input = {
        "url": "https://httpbin.org/post",
        "method": "POST",
        "query_params": "{\"source\":\"demo\"}",
        "headers": "{\"Content-Type\":\"application/json\",\"Authorization\":\"Bearer demo-token\",\"User-Agent\":\"MyApp/1.0\"}",
        "body": "{\"name\":\"test\",\"value\":123}",
        "body_type": "json",
        "timeout_seconds": 30
    }

    out = znwd_operators.run("http_caller", demo_input)

    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

算子目录结构：

```text
http_caller
├── README.md
├── core.py
├── log.py
├── main.py
├── operator.yml
└── response.py
```

处理逻辑与异常说明：
1. **顶层返回码约定**：
   - `code=200`：请求执行成功且目标接口返回 `2xx` 状态码。
   - `code=400`：参数校验失败（如 URL 格式非法、`query_params` 或 `headers` 不是合法的 JSON 字符串），`msg` 中会追加具体原因。
   - `code=500`：目标接口返回非 `2xx` 状态码，或请求执行异常（如连接超时、DNS 解析失败），`msg` 中会追加具体原因。
2. **数据返回保障**：当顶层 `code=200` 或 `code=500` 时，只要底层产生了实际的 HTTP 请求和响应状态，实际的调用结果细节（如状态码、耗时、原文等）都会封装在 `data` 块中返回给下游，以便业务流进行进一步的逻辑判断。