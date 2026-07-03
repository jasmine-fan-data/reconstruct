# file_reconstructor_1_0_0 — 文件重构算子

## 功能说明

该算子用于从对象存储读取原始文档及其解析文本，在本地临时目录执行文档结构重构，并将最终重构后的 `docx` 文档上传回对象存储。

当前支持：

- 输入文件类型：`docx`、`pdf`、`txt`
- 单任务模式：一次处理一个原始文件
- 批量模式：按对象存储目录前缀批量处理多个原始文件
- `parsed` 缺失时回退为空文本继续重构
- 最终输出物为重构后的 `*_结果.docx`
- 重构完成后默认执行切片质量评估，并在返回结果中输出 `quality_eval` 摘要；质量评估不通过不会阻断重构接口成功返回

主要重构策略：

- 有稳定标题层级的 `docx`：优先使用 Word 标题样式提取目录结构，并基于原生段落执行重构。
- 无稳定标题层级的 `docx`：以原生段落为正文主干，合并可唯一匹配的 JSONL heading，再进入 LLM/规则判级与正文切分。
- `pdf`、`txt`：走各自的标题候选提取、LLM/规则判级与正文切分链路；VL 仅用于 PDF 局部图表和图片增强。

## 重构流程

```mermaid
flowchart TD
    A["接收任务并下载文件"] --> B{"文档类型"}

    B -->|"DOCX"| C{"有稳定原生标题层级?"}
    C -->|"是"| D["按原生标题重构"]
    C -->|"否"| E["原生段落与格式候选<br/>合并 JSONL heading"]

    B -->|"TXT"| F["文本规则提取标题候选"]

    B -->|"PDF"| G{"有平台 OCR JSON/JSONL?"}
    G -->|"是"| H["jsonl_layout<br/>解析文字、坐标和结构"]
    G -->|"否，文本层可用"| I["pdf_layout / PyMuPDF"]
    G -->|"否，文本层不可用"| J["返回明确错误<br/>需平台 OCR JSONL"]

    H --> K{"存在需增强图表或图片页?"}
    I --> K
    K -->|"是，受限页数"| L["局部 VL 图文增强"]
    K -->|"否"| M["标题处理"]
    L --> M
    E --> M
    F --> M
    J --> M

    M --> N["候选筛选<br/>LLM 判断标题及层级"]
    N --> O["层级修正与正文切分"]
    D --> P["生成层级结构"]
    O --> P

    P --> Q["加入文章总标题"]
    Q --> R["生成 JSON 和 DOCX"]
    R --> S{"原文能否提取文本?"}

    S -->|"是"| T["使用原文进行质量评估"]
    S -->|"否，有 OCR 文本"| U["使用平台 OCR 文本评估"]
    S -->|"都没有"| V["跳过评估并记录失败"]

    T --> W["输出 chunk_eval.json"]
    U --> W
```

## 脚本职责

### 入口与编排

| 脚本 | 作用 |
| --- | --- |
| `main.py` | 算子标准入口，接收调用参数、启动重构任务，并统一封装成功或失败响应。 |
| `gen_annotator.py` | 重构主流程编排器，负责配置处理、文档类型路由、策略调用、结果生成、上传及质量评估调度。 |
| `task_runtime.py` | 负责任务输入校验、运行时配置合并、临时沙箱目录、parsed 文件本地读取和安全清理。 |

### 文档解析

| 脚本 | 作用 |
| --- | --- |
| `pdf_layout.py` | 解析 PDF 文本层的文字块、坐标和字体信息，完成分区分栏、阅读顺序、噪声过滤、段落修复及视觉标题识别。 |
| `jsonl_layout.py` | 统一解析平台 OCR 输出的 JSON/JSONL；有坐标时复用 PDF 版面流水线，无坐标时按 `heading/paragraph` 直接构造文档结构。 |
| `docx_pipeline.py` | 一次提取无层级 DOCX 的原生段落和格式特征，并将可唯一匹配的 JSONL heading 融合为标题候选。 |
| `annotator_rules.py` | 提供标题编号识别、候选召回、规则层级、目录过滤、标题匹配清洗及 DOCX 生成等通用规则。 |

### 标题与视觉增强

| 脚本 | 作用 |
| --- | --- |
| `title_pipeline.py` | 负责标题候选评分、去重、LLM 输入窗口筛选、作用域提示、视觉层级归一和弱视觉标题补回。 |
| `vl_enrichment.py` | 负责选择局部 VL 增强页、过滤和合并 VL 标题候选，并将 VL 表格/图注/图表短描述作为正文补充。 |
| `annotator_remote.py` | 负责 PDF 页面渲染、LLM/VL HTTP 请求与重试，以及 VL 页面结果的标准化。 |

### 基础设施与评估

| 脚本 | 作用 |
| --- | --- |
| `obs_storage.py` | 负责解析 OBS URI、下载原始及解析文件、上传结果文档和批量枚举对象。 |
| `reconstruct_quality_eval.py` | 对重构结果执行切片质量评估，计算相似度、覆盖率、顺序和长度超限等指标。 |
| `gen_cc_chunk_nozd.py` | 已上线的正式切片器，仅由质量评估链路调用，用于生成 `content/corpus` 切片。 |
| `response.py` | 定义算子响应码、响应消息及统一的成功和失败响应结构。 |
| `log.py` | 默认将日志输出到 stdout，供容器或平台采集；本地调试时可显式开启按日期滚动的文件日志。 |

### 配置与说明文件

| 文件 | 作用 |
| --- | --- |
| `operator.yml` | 定义算子的名称、版本、输入输出参数、LLM/VL 服务配置及平台展示信息，是算子发布和平台调用的接口描述文件。 |
| `README.md` | 说明算子的功能、重构流程、文件职责、输入输出参数、调用示例和质量评估规则，供开发、部署和排查时参考。 |

## 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `task_id` | string | 否 | 自动生成 | 本次任务标识。不传时根据 `raw_uri` 自动生成；显式传入时仅允许字母、数字、中文、下划线和短横线。 |
| `raw_uri` | string | 是 | 无 | 原始文件地址。单任务时为具体文件 URI，批量模式时为目录前缀 URI。 |
| `parsed_uri` | string | 否 | 空字符串 | 解析文本地址。单任务时为具体解析文件 URI，批量模式时为解析目录前缀 URI。 |
| `output_uri` | string | 是 | 无 | 结果文档上传地址。单任务时为具体输出文件 URI，批量模式时为输出目录前缀 URI。 |
| `batch_mode` | boolean | 否 | 自动识别 | 为 `true` 时强制批量模式；为 `false` 时强制单任务模式；不传时根据 `raw_uri` 自动识别。 |
| `obs_config` | object | 是 | `{}` | 对象存储连接配置。 |
| `llm_service` | object | 是 | `{}` | 文本模型服务配置，用于标题筛选和层级判定。 |
| `vl_service` | object | 是 | `{}` | 视觉模型服务配置，用于 PDF 或页图解析。 |

### `obs_config` 字段

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `endpoint` | string | 是 | 无 | 对象存储服务地址，例如 `http://host:9000`。 |
| `access_key` | string | 是 | 无 | 对象存储访问密钥 AK。 |
| `secret_key` | string | 是 | 无 | 对象存储访问密钥 SK。 |
| `session_token` | string | 否 | 空字符串 | 临时凭证场景下使用的会话令牌。 |
| `region` | string | 否 | 空字符串 | 对象存储区域字段，预留给需要 region 的服务端。 |
| `bucket` | string | 否 | 空字符串 | 默认 bucket。显式传 `obs://bucket/key` 时通常可不单独提供。 |
| `temp_root` | string | 否 | `temp` | 本地临时目录根路径。 |
| `keep_temp_on_failure` | boolean | 否 | `true` | 任务失败时是否保留本地临时目录。 |
| `keep_temp_on_success` | boolean | 否 | `false` | 任务成功时是否保留本地临时目录。 |
| `ssl_verify` | boolean | 否 | `false` | HTTPS 场景下是否校验证书。 |

### `llm_service` 字段

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `base_url` | string | 是 | 无 | LLM 接口地址。 |
| `api_key` | string | 是 | 无 | LLM 服务鉴权信息。 |
| `model_name` | string | 是 | 无 | LLM 模型名称。 |
| `uid` | string | 是 | 无 | 实际调用大模型处理业务的用户工号，通过 `uid` 请求头传递。 |
| `gid` | string | 是 | 无 | 遵循行内两码一号规范生成的单笔业务全链路唯一编号，通过 `gid` 请求头传递。 |

### `vl_service` 字段

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `base_url` | string | 是 | 无 | 视觉模型接口地址。 |
| `api_key` | string | 是 | 无 | 视觉模型服务鉴权信息。 |
| `model_name` | string | 是 | 无 | 视觉模型名称。 |
| `uid` | string | 是 | 无 | 实际调用大模型处理业务的用户工号，通过 `uid` 请求头传递。 |
| `gid` | string | 是 | 无 | 遵循行内两码一号规范生成的单笔业务全链路唯一编号，通过 `gid` 请求头传递。 |
| `timeout` | string | 否 | `120` | VL 单次 HTTP 请求超时时间，单位秒；单页最多请求两次。 |
| `max_concurrency` | string | 否 | `3` | 局部 VL 页图增强的最大并发页数，代码限制在 `1-5`。 |
| `full_pdf_timeout` | string | 否 | `1800` | 兼容保留字段；当前主流程不再使用旧版全量页图解析。 |

说明：

- `llm_service` 是标题筛选和层级判定链路的生产必需配置。
- `vl_service` 主要用于 PDF 局部图表和图片增强，不再作为扫描 PDF 的全量兜底解析路径。
- OCR JSONL 已提供完整 `text_as_html` 的表格直接写入 Word 表格；已有图片路径和图注的图片直接输出占位，不额外调用 VL。
- 扫描 PDF 如果没有可用文本层，需要优先提供平台 OCR JSON/JSONL；否则重构会返回明确错误。
- 局部 VL 单页失败不会阻断主链路；该页继续使用原有 OCR/PDF layout 结果。
- LLM/VL 请求固定使用 `Content-Type: application/json`，调用方无需传入且不能覆盖。
- 同一笔重构业务的 LLM/VL 调用应使用相同 `gid`，便于全链路日志串联、问题追溯和耗时统计。
- `parsed_uri` 仍为非必填；缺失时可通过原始文件或 PyMuPDF 文本抽取继续处理，但无文本层扫描 PDF 需要平台 OCR JSON/JSONL。

- `raw_uri`、`parsed_uri`、`output_uri` 统一使用 `obs://bucket/key` 形式。
- prompt 为算子内置策略，不作为平台入参暴露；如需调整 prompt，需要修改算子代码并重新发版。
- 批量模式下，系统会按原始文件相对路径推导解析文件和输出文件路径。

## 输入示例

### 单任务输入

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
    "session_token": "",
    "region": "",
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

### 批量输入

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
    "session_token": "",
    "region": "",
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

批量模式路径推导规则：

- 原文：`raw_uri + relative_path`
- 解析：`parsed_uri + relative_path 去后缀 + .json`
- 输出：`output_uri + relative_path 去后缀 + _结果.docx`

例如：

- `raw_uri = obs://bucket/raw/`
- 列到对象：`obs://bucket/raw/行业/报告A.docx`

则自动推导：

- `parsed_uri = obs://bucket/parsed/行业/报告A.json`
- `output_uri = obs://bucket/output/行业/报告A_结果.docx`

## 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `mode` | string | 运行模式，`single` 表示单任务，`batch` 表示批量。 |
| `task_id` | string | 实际执行的任务标识。 |
| `result_docx_uri` | string | 单任务模式下最终上传成功的结果文档 URI。 |
| `used_fallback_parsed` | boolean | 单任务模式下，解析文件缺失时是否走了空文本兜底。 |
| `quality_eval` | object | 单任务或批量子任务的重构质量评估摘要。 |
| `processed` | integer | 批量模式下发现并尝试处理的文件总数。 |
| `succeeded` | integer | 批量模式下成功完成重构的文件数量。 |
| `failed` | integer | 批量模式下失败的文件数量。 |
| `quality_eval_succeeded` | integer | 批量模式下质量评估流程执行成功的文件数量。 |
| `quality_eval_failed` | integer | 批量模式下质量评估流程执行失败的文件数量。 |
| `quality_passed` | integer | 批量模式下质量自动通过的文件数量。 |
| `quality_manual_check` | integer | 批量模式下需要人工复核的文件数量。 |
| `quality_failed` | integer | 批量模式下质量评估执行成功但质量不通过、且不属于人工复核的文件数量。 |
| `results` | array | 批量模式下成功子任务明细列表。 |
| `failures` | array | 批量模式下失败子任务明细列表。 |

### `quality_eval` 字段

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `enabled` | boolean | 是否启用质量评估。当前默认启用。 |
| `success` | boolean | 质量评估流程是否执行成功；`false` 表示无法自动判断质量。 |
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

质量评估结果的核心判断口径如下：

| 状态 | 典型返回 | 说明 |
| --- | --- | --- |
| 自动通过 | `success=true`、`pass=true`、`decision_level=direct_pass` | 无硬失败项，且相似度/顺序等指标达到自动通过标准。 |
| 人工复核 | `success=true`、`manual_check=true`、`decision_level=manual_check` | 无硬失败项，但相似度、覆盖率或顺序指标处于临界区间。 |
| 质量不通过 | `success=true`、`pass=false`、`manual_check=false`、`decision_level=fail` | 命中硬失败规则，例如相似度过低、切片超限比例过高、重复或过短切片过多。 |
| 评估失败 | `success=false`、`decision_level=eval_failed` | 评估流程没有正常完成，例如扫描版 PDF 原文抽取为空、依赖缺失或切片异常。 |

### `results` 子项

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `task_id` | string | 成功子任务的任务标识。 |
| `result_docx_uri` | string | 成功子任务最终上传的结果文档 URI。 |
| `used_fallback_parsed` | boolean | 成功子任务是否走了解析文本兜底。 |
| `quality_eval` | object | 成功子任务的重构质量评估摘要，字段结构同上。 |

### `failures` 子项

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `raw_uri` | string | 失败子任务的原始文件 URI。 |
| `error` | string | 失败原因。 |

## 输出示例

### 单任务输出

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "mode": "single",
    "task_id": "file_reconstruct_demo_001",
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

### 批量输出

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "mode": "batch",
    "task_id": "file_reconstruct_batch_001",
    "processed": 10,
    "succeeded": 8,
    "failed": 2,
    "quality_eval_succeeded": 7,
    "quality_eval_failed": 1,
    "quality_passed": 5,
    "quality_manual_check": 1,
    "quality_failed": 1,
    "results": [
      {
        "mode": "single",
        "task_id": "file_reconstruct_report_a",
        "result_docx_uri": "obs://bucket/output/行业/报告A_结果.docx",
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
          "report_path": "temp/file_reconstruct_report_a/output/报告A_annotate_result_chunk_eval.json",
          "error": ""
        }
      }
    ],
    "failures": [
      {
        "raw_uri": "obs://bucket/raw/行业/报告B.docx",
        "error": "string"
      }
    ]
  }
}
```

## 注意事项

- 原始文档和 `parsed_uri` 对应的原始 JSON/JSONL 都会先下载到任务的 `input` 目录，再从本地文件参与重构：
  ```text
  temp/<task_id前24字符>_<task_id哈希前8位>_<run_id前16位>/
  ├── input/
  │   ├── 原始文档.pdf
  │   └── 原始文档.jsonl
  └── output/
      ├── 原始文档_annotate_result.json
      └── 原始文档/
          └── 原始文档_ocr_jsonl_layout_blocks.json
  ```
- `input` 中的 parsed 文件保留平台原始内容；`ocr_jsonl_layout_blocks.json` 是处理后的版面诊断，两者用途不同。
- 实际任务目录使用“短任务前缀 + 任务哈希 + 短运行标识”命名，避免 Windows 长路径问题并隔离同一 `task_id` 的并发任务；接口返回仍使用完整 `task_id`。
- 默认情况下，任务成功后仅清理由当前算子创建且通过归属校验的任务目录。
- `keep_temp_on_success=true` 时，任务成功后也会保留本地临时目录，便于排查。
- `keep_temp_on_failure=true` 时，任务失败后会保留本地临时目录，便于排查。
- 无层级 DOCX 不依赖转 PDF：正文始终使用原生段落，JSONL 仅增强标题；没有可信标题时保留完整正文并将质量结果标记为人工复核。
- 老式 `.doc` 不受支持，请在调用前转换为 `.docx`。
- `quality_eval.report_path` 是本地临时文件路径；默认 `keep_temp_on_success=false` 时，该路径对应文件可能随临时目录一起清理，接口消费方应优先使用 `quality_eval` 摘要字段。
- `quality_eval.success=false` 表示质量评估流程失败，不等同于重构文档一定不可用；常见原因包括扫描版 PDF 原文抽取为空、切片依赖缺失或切片过程异常。
- `quality_eval.pass=false` 且 `manual_check=true` 表示自动规则建议人工复核，不是重构任务硬失败。
