# http_caller - HTTP调用算子

## 功能说明
通用 HTTP 请求调用算子，用于编排流程中接入基础 REST 接口。支持同步请求、自定义请求头、查询参数、常见请求体编码方式，以及 Bearer、Basic、API Key 认证。

## 能力边界
可支持：
- 同步 REST 请求
- `GET`、`POST`、`PUT`、`PATCH`、`DELETE`
- 查询参数、请求头、JSON 请求体、原始文本请求体、`application/x-www-form-urlencoded`
- Bearer、Basic、API Key 认证
- 超时控制

不支持：
- 流式响应
- 文件上传下载
- `multipart/form-data`
- 代理、Cookie、Session 管理
- 动态对象结构输入输出

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 |
| ------ | ---- | -------- | ------ | ---- |
| `url` | string | 是 | 无 | 请求地址 |
| `method` | string | 否 | `POST` | HTTP 请求方法，支持 `GET/POST/PUT/PATCH/DELETE` |
| `query_params` | string | 否 | `{}` | 查询参数，JSON 对象字符串 |
| `headers` | string | 否 | `{}` | 请求头，JSON 对象字符串 |
| `body` | string | 否 | 空串 | 请求体内容 |
| `body_type` | string | 否 | `json` | 请求体类型，支持 `json/raw/form_urlencoded` |
| `auth_type` | string | 否 | `none` | 认证方式，支持 `none/bearer/basic/api_key` |
| `auth_config` | object | 否 | `{}` | 认证配置对象；`auth_type=none` 时可传空对象 |
| `timeout_seconds` | integer | 否 | `30` | 超时时间，单位秒 |

### `auth_config` 字段说明

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
| ------ | ---- | -------- | ------ | ---- |
| `auth_token` | string | 否 | 空串 | Bearer Token |
| `auth_username` | string | 否 | 空串 | Basic 用户名 |
| `auth_password` | string | 否 | 空串 | Basic 密码 |
| `auth_api_key_name` | string | 否 | 空串 | API Key 名称 |
| `auth_api_key_value` | string | 否 | 空串 | API Key 值 |
| `auth_api_key_location` | string | 否 | `header` | API Key 注入位置，支持 `header/query` |

## 输入示例

```json
{
  "url": "https://httpbin.org/post",
  "method": "POST",
  "query_params": "{\"source\":\"demo\"}",
  "headers": "{\"Content-Type\":\"application/json\",\"User-Agent\":\"MyApp/1.0\"}",
  "body": "{\"name\":\"test\",\"value\":123}",
  "body_type": "json",
  "auth_type": "bearer",
  "auth_config": {
    "auth_token": "demo-token"
  },
  "timeout_seconds": 30
}
```

## 输出参数

| 参数名 | 类型 | 说明 |
| ------ | ---- | ---- |
| `status` | integer | 目标接口返回的 HTTP 状态码 |
| `result` | string | 响应体原文 |
| `total_time` | float | 从发起请求到收到完整响应的耗时，单位秒 |
| `response_size` | integer | 响应体字节数 |
| `response_headers` | string | 响应头，JSON 对象字符串 |
| `final_url` | string | 实际请求完成后的 URL |
| `error_message` | string | 请求失败时的错误原因，成功时为空 |

## 顶层返回码约定
- `200`：请求执行成功且目标接口返回 2xx
- `400`：参数校验失败，`msg` 中追加具体原因
- `500`：目标接口返回非 2xx，或请求执行异常，`msg` 中追加具体原因

当顶层 `code=200` 或 `code=500` 时，实际 HTTP 请求结果都放在 `data` 中返回。

## 输出示例

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "status": 200,
    "result": "{\"ok\":true,\"echo\":{\"name\":\"test\",\"value\":123}}",
    "total_time": 0.143251,
    "response_size": 39,
    "response_headers": "{\"Content-Type\":\"application/json\",\"Content-Length\":\"39\"}",
    "final_url": "https://httpbin.org/post?source=demo",
    "error_message": ""
  }
}
```
