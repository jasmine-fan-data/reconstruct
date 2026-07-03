# 文件重构算子接口文档

本文档面向下游系统对接 `file_reconstructor_1_0_0`。接口用于从对象存储读取原始文档和解析结果，执行文档重构，上传最终 `docx`，并返回重构质量评估摘要。

## 1. 调用入口

平台调用算子入口：

```python
main.run(inputs)
```

请求体即 `inputs` 字典。响应统一为：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {}
}
```

## 2. 支持模式

| 模式 | 触发方式 | 说明 |
| --- | --- | --- |
| 单文件模式 | `raw_uri` 指向具体文件，或 `batch_mode=false` | 一次处理一个原始文件，返回单个重构结果。 |
| 批量模式 | `raw_uri` 指向目录前缀，或 `batch_mode=true` | 扫描目录下支持的文件，逐个重构并返回汇总结果。 |

支持的原始文件后缀：

```text
.docx / .pdf / .txt
```

## 3. 请求参数

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `task_id` | string | 否 | 任务标识。不传时根据 `raw_uri` 自动生成；显式传入时仅允许字母、数字、中文、下划线和短横线。 |
| `raw_uri` | string | 是 | 原始文件地址。单文件模式为具体文件 URI，批量模式为目录前缀 URI。 |
| `parsed_uri` | string | 否 | 解析文本地址。单文件模式为具体解析文件 URI，批量模式为解析目录前缀 URI。缺失时回退为空文本继续重构。 |
| `output_uri` | string | 是 | 结果文档上传地址。单文件模式为具体输出 docx URI，批量模式为输出目录前缀 URI。 |
| `batch_mode` | boolean | 否 | 是否强制批量模式。不传时根据 `raw_uri` 自动识别。 |
| `obs_config` | object | 是 | 对象存储连接配置。 |
| `llm_service` | object | 是 | 文本模型服务配置，用于标题筛选和层级判定链路。 |
| `vl_service` | object | 是 | 视觉模型服务配置，用于 PDF 局部图表和图片增强链路。 |

### 3.1 `obs_config`

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `endpoint` | string | 是 | 对象存储服务地址，例如 `http://host:9000`。 |
| `access_key` | string | 是 | 对象存储访问密钥 AK。 |
| `secret_key` | string | 是 | 对象存储访问密钥 SK。 |
| `session_token` | string | 否 | 临时凭证场景使用。 |
| `region` | string | 否 | 对象存储区域。 |
| `bucket` | string | 否 | 默认 bucket；显式传 `obs://bucket/key` 时通常可为空。 |
| `temp_root` | string | 否 | 本地临时目录根路径，默认 `temp`。 |
| `keep_temp_on_failure` | boolean | 否 | 任务失败时是否保留本地临时目录，默认 `true`。 |
| `keep_temp_on_success` | boolean | 否 | 任务成功时是否保留本地临时目录，默认 `false`。 |
| `ssl_verify` | boolean | 否 | HTTPS 场景是否校验证书，默认 `false`。 |

### 3.2 `llm_service`

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `base_url` | string | 是 | LLM 接口地址。 |
| `api_key` | string | 是 | LLM 服务鉴权信息。 |
| `model_name` | string | 是 | LLM 模型名称。 |
| `uid` | string | 是 | 实际调用大模型处理业务的用户工号，通过 `uid` 请求头传递。 |
| `gid` | string | 是 | 遵循行内两码一号规范生成的单笔业务全链路唯一编号，通过 `gid` 请求头传递。 |

### 3.3 `vl_service`

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `base_url` | string | 是 | 视觉模型接口地址。 |
| `api_key` | string | 是 | 视觉模型服务鉴权信息。 |
| `model_name` | string | 是 | 视觉模型名称。 |
| `uid` | string | 是 | 实际调用大模型处理业务的用户工号，通过 `uid` 请求头传递。 |
| `gid` | string | 是 | 遵循行内两码一号规范生成的单笔业务全链路唯一编号，通过 `gid` 请求头传递。 |
| `timeout` | string | 否 | VL 单次 HTTP 请求超时时间，单位秒，默认 `120`；单页最多请求两次。 |
| `max_concurrency` | string | 否 | 局部 VL 页图增强的最大并发页数，默认 `3`，允许范围 `1-5`。 |
| `full_pdf_timeout` | string | 否 | 兼容保留字段，默认 `1800`；当前主流程不再使用旧版全量页图解析。 |

说明：`llm_service` 是标题筛选和层级判定链路的生产必需配置；`vl_service` 仅用于 PDF 局部图表和图片增强，不再作为扫描 PDF 的全量兜底解析路径。OCR JSONL 已提供完整 `text_as_html` 的表格会直接写入 Word 表格；已有图片路径和图注的图片会直接输出占位，不额外调用 VL。无层级 DOCX 始终使用原生段落，并以可唯一匹配的 JSONL heading 增强标题，不进行 DOCX 转 PDF；没有可信标题时保留完整正文并标记人工复核。老式 `.doc` 不受支持，请在调用前转换为 `.docx`。扫描 PDF 如果没有可用文本层，需要优先提供平台 OCR JSON/JSONL；否则重构会返回明确错误。局部 VL 单页失败不会阻断主链路，该页继续使用原有 OCR/PDF layout 结果。LLM/VL 请求固定使用 `Content-Type: application/json`，调用方无需传入且不能覆盖。同一笔重构业务的 LLM/VL 调用应使用相同 `gid`，便于全链路日志串联、问题追溯和耗时统计。

## 4. 响应公共结构

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `code` | integer | 响应码。`200` 表示接口执行成功，`400` 表示参数错误，`500` 表示内部执行失败。 |
| `msg` | string | 响应消息。 |
| `data` | object | 业务数据。失败时通常为空对象。 |

## 5. 单文件模式响应

当 `data.mode = "single"` 时，`data` 字段如下：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `mode` | string | 固定为 `single`。 |
| `task_id` | string | 实际执行任务标识。 |
| `result_docx_uri` | string | 最终上传成功的重构 docx URI。 |
| `used_fallback_parsed` | boolean | 解析文件缺失时是否回退为空文本。 |
| `quality_eval` | object | 重构质量评估摘要。 |

## 6. 批量模式响应

当 `data.mode = "batch"` 时，`data` 字段如下：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `mode` | string | 固定为 `batch`。 |
| `task_id` | string | 批量任务标识。 |
| `processed` | integer | 扫描到并尝试处理的支持文件数量。 |
| `succeeded` | integer | 重构成功的文件数量。 |
| `failed` | integer | 重构失败的文件数量。 |
| `quality_eval_succeeded` | integer | 质量评估流程执行成功的文件数量。 |
| `quality_eval_failed` | integer | 质量评估流程执行失败的文件数量。 |
| `quality_passed` | integer | 质量自动通过的文件数量。 |
| `quality_manual_check` | integer | 需要人工复核的文件数量。 |
| `quality_failed` | integer | 质量评估执行成功但质量不通过、且不属于人工复核的文件数量。 |
| `results` | array | 成功子任务结果列表。每个元素结构与单文件模式 `data` 基本一致。 |
| `failures` | array | 失败子任务列表。 |

### 6.1 `failures[]`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `raw_uri` | string | 失败子任务的原始文件 URI。 |
| `error` | string | 失败原因。 |

## 7. `quality_eval` 字段

`quality_eval` 表示重构完成后的切片质量评估摘要。质量评估不阻断重构接口：只要重构和上传成功，即使 `quality_eval.pass=false`，接口仍可返回 `code=200`。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `enabled` | boolean | 是否启用质量评估。当前默认启用。 |
| `success` | boolean | 质量评估流程是否执行成功。`false` 表示无法自动判断质量。 |
| `pass` | boolean | 质量是否自动通过。 |
| `manual_check` | boolean | 是否需要人工复核。 |
| `decision_level` | string | 判定级别：`direct_pass`、`manual_check`、`fail`、`eval_failed`。 |
| `grade` | string | 质量等级：`A/B/C/D/F`。 |
| `decision_reason` | string | 中文判定原因。 |
| `chunk_count` | integer | 生成的切片数量。 |
| `similarity` | float | 切片 `content` 拼接文本与原文抽取文本的相似度。 |
| `coverage_ratio` | float | 原文片段被切片 `content` 覆盖的比例。 |
| `order_score` | float | 原文片段在切片 `content` 中出现顺序的一致性评分。 |
| `length_pass` | boolean | 切片长度规则是否通过。 |
| `report_path` | string | 本地质量评估报告路径。 |
| `error` | string | 质量评估执行失败时的错误信息。 |

## 8. 下游推荐判断逻辑

### 8.1 通用判断

| 条件 | 建议处理 |
| --- | --- |
| `code != 200` | 调用失败，读取 `msg` 定位原因。 |
| `code == 200 && data.mode == "single" && data.quality_eval.pass == true` | 单文件重构结果可自动使用。 |
| `data.quality_eval.manual_check == true` | 进入人工复核流程。 |
| `data.quality_eval.decision_level == "fail"` | 质量不通过，不建议自动入库或下游使用。 |
| `data.quality_eval.success == false` | 质量评估失败，需按业务策略处理；不等同于重构文档一定不可用。 |

### 8.2 批量模式判断

批量模式下，整体 `code=200` 只表示批量任务执行完成，不代表每个文件都成功或质量都通过。下游应按以下顺序处理：

1. 查看 `failed` 和 `failures[]`，确认哪些文件重构失败。
2. 遍历 `results[]`，按每个子任务的 `quality_eval` 判断是否可用。
3. 使用 `quality_passed`、`quality_manual_check`、`quality_failed` 做批量质量统计。

推荐伪代码：

```python
if response["code"] != 200:
    raise RuntimeError(response["msg"])

data = response["data"]
if data["mode"] == "single":
    quality = data["quality_eval"]
    if quality["pass"]:
        status = "usable"
    elif quality["manual_check"]:
        status = "manual_check"
    elif not quality["success"]:
        status = "eval_failed"
    else:
        status = "quality_failed"
else:
    for item in data["results"]:
        quality = item["quality_eval"]
        # 逐文件判断 quality.pass / quality.manual_check / quality.success
```

## 9. 请求示例

### 9.1 单文件请求

```json
{
  "task_id": "file-reconstruct-demo-001",
  "raw_uri": "obs://bucket/raw/示例文档.docx",
  "parsed_uri": "obs://bucket/parsed/示例文档.json",
  "output_uri": "obs://bucket/output/示例文档_结果.docx",
  "batch_mode": false,
  "obs_config": {
    "endpoint": "http://host:9000",
    "access_key": "your-access-key",
    "secret_key": "your-secret-key",
    "bucket": "bucket",
    "temp_root": "temp",
    "keep_temp_on_failure": true,
    "keep_temp_on_success": false,
    "ssl_verify": false
  },
  "llm_service": {
    "base_url": "https://llm-endpoint/v1/chat/completions",
    "api_key": "your-llm-api-key",
    "model_name": "your-llm-model",
    "uid": "business-user-001",
    "gid": "global-flow-001"
  },
  "vl_service": {
    "base_url": "https://vl-endpoint/v1/chat/completions",
    "api_key": "your-vl-api-key",
    "model_name": "your-vl-model",
    "uid": "business-user-001",
    "gid": "global-flow-001",
    "timeout": "120",
    "max_concurrency": "3",
    "full_pdf_timeout": "1800"
  }
}
```

### 9.2 批量请求

```json
{
  "task_id": "file-reconstruct-batch-001",
  "raw_uri": "obs://bucket/raw/",
  "parsed_uri": "obs://bucket/parsed/",
  "output_uri": "obs://bucket/output/",
  "batch_mode": true,
  "obs_config": {
    "endpoint": "http://host:9000",
    "access_key": "your-access-key",
    "secret_key": "your-secret-key",
    "bucket": "bucket",
    "temp_root": "temp",
    "keep_temp_on_failure": true,
    "keep_temp_on_success": false,
    "ssl_verify": false
  },
  "llm_service": {
    "base_url": "https://llm-endpoint/v1/chat/completions",
    "api_key": "your-llm-api-key",
    "model_name": "your-llm-model",
    "uid": "business-user-001",
    "gid": "global-flow-001"
  },
  "vl_service": {
    "base_url": "https://vl-endpoint/v1/chat/completions",
    "api_key": "your-vl-api-key",
    "model_name": "your-vl-model",
    "uid": "business-user-001",
    "gid": "global-flow-001",
    "timeout": "120",
    "max_concurrency": "3",
    "full_pdf_timeout": "1800"
  }
}
```

批量模式路径推导：

| 类型 | 推导规则 |
| --- | --- |
| 原文 | `raw_uri + relative_path` |
| 解析文件 | `parsed_uri + relative_path 去后缀 + .json` |
| 输出文件 | `output_uri + relative_path 去后缀 + _结果.docx` |

## 10. 响应示例

### 10.1 单文件成功且质量通过

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "mode": "single",
    "task_id": "file-reconstruct-demo-001",
    "result_docx_uri": "obs://bucket/output/示例文档_结果.docx",
    "used_fallback_parsed": false,
    "quality_eval": {
      "enabled": true,
      "success": true,
      "pass": true,
      "manual_check": false,
      "decision_level": "direct_pass",
      "grade": "A",
      "decision_reason": "通过：无硬失败项，切片内容相似度达到直接通过阈值。",
      "chunk_count": 120,
      "similarity": 0.912345,
      "coverage_ratio": 0.88,
      "order_score": 0.96,
      "length_pass": true,
      "report_path": "temp/file_reconstruct_xxx/output/示例文档_annotate_result_chunk_eval.json",
      "error": ""
    }
  }
}
```

### 10.2 单文件成功但质量评估失败

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "mode": "single",
    "task_id": "file-reconstruct-demo-002",
    "result_docx_uri": "obs://bucket/output/扫描件_结果.docx",
    "used_fallback_parsed": false,
    "quality_eval": {
      "enabled": true,
      "success": false,
      "pass": false,
      "manual_check": false,
      "decision_level": "eval_failed",
      "grade": "F",
      "decision_reason": "质量评估执行失败：raw file extracted text is empty",
      "chunk_count": 0,
      "similarity": 0.0,
      "coverage_ratio": 0.0,
      "order_score": 0.0,
      "length_pass": false,
      "report_path": "",
      "error": "raw file extracted text is empty"
    }
  }
}
```

### 10.3 批量混合质量结果

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "mode": "batch",
    "task_id": "file-reconstruct-batch-001",
    "processed": 4,
    "succeeded": 4,
    "failed": 0,
    "quality_eval_succeeded": 3,
    "quality_eval_failed": 1,
    "quality_passed": 1,
    "quality_manual_check": 1,
    "quality_failed": 1,
    "results": [
      {
        "mode": "single",
        "task_id": "file_reconstruct_pass_doc",
        "result_docx_uri": "obs://bucket/output/pass_doc_结果.docx",
        "used_fallback_parsed": false,
        "quality_eval": {
          "enabled": true,
          "success": true,
          "pass": true,
          "manual_check": false,
          "decision_level": "direct_pass",
          "grade": "A",
          "decision_reason": "通过：无硬失败项。",
          "chunk_count": 80,
          "similarity": 0.91,
          "coverage_ratio": 0.88,
          "order_score": 0.96,
          "length_pass": true,
          "report_path": "temp/file_reconstruct_pass_doc/output/pass_doc_annotate_result_chunk_eval.json",
          "error": ""
        }
      },
      {
        "mode": "single",
        "task_id": "file_reconstruct_manual_doc",
        "result_docx_uri": "obs://bucket/output/manual_doc_结果.docx",
        "used_fallback_parsed": false,
        "quality_eval": {
          "enabled": true,
          "success": true,
          "pass": false,
          "manual_check": true,
          "decision_level": "manual_check",
          "grade": "C",
          "decision_reason": "人工复核：切片内容相似度处于人工复核区间。",
          "chunk_count": 95,
          "similarity": 0.756789,
          "coverage_ratio": 0.61,
          "order_score": 0.84,
          "length_pass": true,
          "report_path": "temp/file_reconstruct_manual_doc/output/manual_doc_annotate_result_chunk_eval.json",
          "error": ""
        }
      }
    ],
    "failures": []
  }
}
```

### 10.4 参数错误响应

```json
{
  "code": 400,
  "msg": "missing required input: raw_uri",
  "data": {}
}
```

### 10.5 内部错误响应

```json
{
  "code": 500,
  "msg": "请求失败: no supported source files found under raw prefix: obs://bucket/raw/",
  "data": {}
}
```

## 11. 错误码

| code | 含义 | 常见原因 |
| --- | --- | --- |
| `200` | 接口执行成功 | 单文件或批量任务完成。注意：批量中可能存在部分文件失败。 |
| `400` | 请求参数不合法 | 缺少 `raw_uri`、缺少 `output_uri`、`batch_mode` 与 `raw_uri` 类型不匹配等。 |
| `500` | 内部执行失败 | 对象存储异常、没有可处理文件、重构失败、上传失败等。 |

## 12. 注意事项

- 原始文档和 `parsed_uri` 对应的原始 JSON/JSONL 均先下载到任务 `input` 目录，再由本地文件参与重构；parsed 内容不会重新格式化，也不会上传到 `output_uri`。
- 实际任务目录使用“`task_id` 前24字符 + 任务哈希前8位 + `run_id` 前16位”命名；接口仍返回完整 `task_id`。清理前会校验临时根目录归属、完整运行标识和算子标记文件，校验失败时拒绝删除。
- `keep_temp_on_success=false` 时，上述本地输入文件会随任务临时目录一并清理。
- `quality_eval.pass=false` 不代表接口失败；接口是否成功以顶层 `code` 为准。
- `quality_eval.manual_check=true` 表示建议进入人工复核流程。
- `quality_eval.success=false` 表示质量评估流程失败，不等同于重构文档一定不可用。
- `quality_eval.report_path` 是本地路径；默认 `keep_temp_on_success=false` 时，任务成功后临时目录可能被清理，下游应优先使用 `quality_eval` 摘要字段。
- 扫描版 PDF 可能导致原文抽取为空，从而出现 `quality_eval.success=false`。
- 批量模式下整体 `code=200` 不代表所有文件都成功，应同时查看 `failed`、`failures[]` 和 `results[].quality_eval`。
