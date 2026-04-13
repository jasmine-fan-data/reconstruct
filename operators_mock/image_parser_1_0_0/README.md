# image_parser -- 图片解析算子

## 功能说明

对文档型图片、扫描图、截图等输入调用内部视觉模型(VL)进行 OCR 和结构化解析，输出统一内容块结构（parse_info / blocks / views / ocr_pages），适用于 AI 阅读和文档问答场景。

## 输入参数

| 参数名 | 类型 | 必填 | 默认值 | 说明 |
|--------|------|------|--------|------|
| `file_data` | string | 是 | - | 图片内容，支持 Base64 编码、可下载 URL、对象存储对象键或本地文件路径 |
| `input_format` | string | 是 | `base64` | `base64`、`url`、`storage`、`local_path` |
| `file_name` | string | 否 | `""` | 原始文件名，用于类型识别与日志记录 |
| `storage_service` | object | 条件 | - | 对象存储连接配置，`input_format=storage` 时必填 |
| `llm_service` | object | 是 | - | 视觉模型服务配置，始终必填 |
| `image_mode` | string | 否 | `auto` | `auto`（自动判断）、`document`（文档型）、`general`（通用图片） |

### image_mode 说明

| 值 | 含义 |
|----|------|
| `auto` | 自动判断图片类型，选择合适的解析策略 |
| `document` | 按文档型图片处理，侧重文字提取和表格识别 |
| `general` | 按通用图片处理，侧重内容理解和描述生成 |

### llm_service 子结构

| 字段名 | 类型 | 必填 | 说明 |
|--------|------|------|------|
| `base_url` | string | 是 | 模型服务接口地址 |
| `api_key` | string | 是 | 模型调用密钥 |
| `model_name` | string | 是 | 多模态模型名称，如 `Qwen-VL` |

### storage_service 子结构

| 字段名 | 类型 | 必填 | 说明 |
|--------|------|------|------|
| `endpoint` | string | 是 | 存储服务端点地址 |
| `access_key` | string | 是 | 访问密钥 |
| `secret_key` | string | 是 | 密钥 |
| `bucket_name` | string | 是 | 存储桶名称 |
| `secure` | boolean | 否 | 是否启用 HTTPS |

## 输入示例

```json
{
  "file_data": "images/sample.png",
  "input_format": "storage",
  "file_name": "sample.png",
  "storage_service": {
    "endpoint": "http://172.18.132.71:9000",
    "access_key": "minioadmin",
    "secret_key": "transwarp123",
    "bucket_name": "znwd",
    "secure": false
  },
  "llm_service": {
    "base_url": "https://api.xxx.com/v1/chat/completions",
    "api_key": "sk-xxxx",
    "model_name": "Qwen-VL"
  },
  "image_mode": "document"
}
```

## 输出结构

统一返回 `parse_info` + `blocks` + `views` + `ocr_pages`：

```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "parse_info": {
      "file_type": "image",
      "parser_name": "vl",
      "has_ocr": true,
      "page_count": 0,
      "detected_mode": "document"
    },
    "blocks": [
      {
        "block_id": "uuid-xxx",
        "block_type": "ocr_text",
        "text": "提取的文字内容...",
        "order_no": 1,
        "path_text": "",
        "page_no": 0,
        "sheet_name": ""
      },
      {
        "block_id": "uuid-yyy",
        "block_type": "table",
        "text": "| 列1 | 列2 |\n| --- | --- |\n| 值1 | 值2 |",
        "order_no": 2,
        "path_text": "",
        "page_no": 0,
        "sheet_name": ""
      }
    ],
    "views": {
      "plain_text": "提取的文字内容...\n| 列1 | 列2 |...",
      "reading_markdown": "提取的文字内容...\n| 列1 | 列2 |...",
      "content_summary": "这是一张制度说明文档首页",
      "layout_description": "图片为纵向A4文档布局，顶部为红色标题栏，中间主体为双栏文本，左栏包含3段正文，右栏嵌入一张柱状图，底部为蓝色页脚..."
    },
    "ocr_pages": [
      {"page_no": 1, "reason": "vl_ocr"}
    ]
  }
}
```

### 输出字段说明

#### parse_info

| 字段 | 类型 | 说明 |
|------|------|------|
| `file_type` | string | 固定为 `"image"` |
| `parser_name` | string | 固定为 `"vl"` |
| `has_ocr` | boolean | 是否执行了 OCR |
| `page_count` | integer | 固定为 `0` |
| `detected_mode` | string | 检测到的图片类型：`document`（文档型）或 `general`（通用图片）；指定模式时与 `image_mode` 一致 |

#### blocks

按阅读顺序排列的内容块数组，每个元素包含：

| 字段 | 类型 | 说明 |
|------|------|------|
| `block_id` | string | 唯一标识（UUID） |
| `block_type` | string | 内容类型：`ocr_text`（文字）、`table`（表格） |
| `text` | string | 文本内容，表格为 Markdown 格式 |
| `order_no` | integer | 排序序号（从 1 开始） |
| `path_text` | string | 保留字段，固定为空 |
| `page_no` | integer | 保留字段，固定为 `0` |
| `sheet_name` | string | 保留字段，固定为空 |

#### views

| 字段 | 类型 | 说明 |
|------|------|------|
| `plain_text` | string | 纯文本视图，表格转为制表符分隔格式 |
| `reading_markdown` | string | Markdown 视图，表格保留原始 Markdown 格式 |
| `content_summary` | string | 内容摘要，一句话概括图片主题 |
| `layout_description` | string | 布局描述，详细描述图片视觉布局和版式特征 |

#### ocr_pages

| 字段 | 类型 | 说明 |
|------|------|------|
| `page_no` | integer | 页码 |
| `reason` | string | OCR 原因，固定为 `"vl_ocr"` |
