## 1. 基本信息

算子名称：文生图算子 

算子编号：image_generator

## 2. 功能概述

根据自然语言指令生成符合语义描述的图像内容，作为文本问答的补充表达方式。支持中文指令输入，可选风格控制（示意图、流程图、写实、插画等），可输出多分辨率、多风格结果。

该算子作为独立的功能模块，可集成到问答流程中，用于生成业务流程图、概念可视化图像等，增强用户交互体验。其生成的图像路径或 Base64 数据可被 `report_generator` 等算子用于聚合最终输出。

**输出格式说明：**
- `url` 模式：生成的图像将自动上传至配置的对象存储服务（如 S3、阿里云OSS、MinIO等），返回对象存储中的文件路径（不含域名和bucket）。适用于需要持久化存储和分享的场景。
- `base64` 模式：图像以 Base64 编码格式直接返回，适用于即时展示或临时使用的场景。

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
| `prompt` | string | 是 | 无 | - | 图像描述文本（中文或英文），用于指导图像生成 |
| `style` | string | 否 | "default" | default / diagram / flowchart / realistic / illustration / sketch | 图像风格 |
| `resolution` | string | 否 | "512x512" | 256x256 / 512x512 / 1024x1024 / 1024x768 / 768x1024 | 输出分辨率 |
| `output_format` | string | 否 | "url" | url / base64 | 输出格式 |
| `num_images` | int | 否 | 1 | 1-4 | 生成图像数量 |
| `num_inference_steps` | int | 否 | None | 1-100 | 推理步数，步数越多质量越高但速度越慢，默认使用模型推荐值 |
| `image_service` | json | 是 | 无 | - | 图像生成服务配置，包含 base_url/api_key/model_name |
| `storage_service` | json | 条件必填 | 无 | - | 对象存储服务配置（output_format为url时必填） |

**image_service 结构：**
```json
{
  "base_url": "https://api.xxx.com/v1/images/generations",
  "api_key": "sk-xxxx",
  "model_name": "dall-e-3"
}
```

**storage_service 结构：**
```json
{
  "endpoint": "https://s3.cn-north-1.amazonaws.com.cn",
  "access_key": "your-access-key",
  "secret_key": "your-secret-key",
  "bucket_name": "znwd-images",
  "image_path": "generated/images/",
  "secure": true
}
```

| 字段名 | 类型 | 是否必填 | 说明 |
|--------|------|----------|------|
| `endpoint` | string | 是 | 对象存储服务地址（支持S3协议） |
| `access_key` | string | 是 | 访问密钥 |
| `secret_key` | string | 是 | 密钥 |
| `bucket_name` | string | 是 | 存储桶名称 |
| `image_path` | string | 否 | 图像存储路径前缀，默认为空（根目录） |
| `secure` | boolean | 否 | 是否使用HTTPS，默认为true |

**输入示例：**
```json
{
  "prompt": "请生成一张银行贷款审批流程的示意图，包含申请、审核、放款三个主要步骤",
  "style": "flowchart",
  "resolution": "1024x768",
  "output_format": "url",
  "num_images": 1,
  "image_service": {
    "base_url": "https://api.siliconflow.cn/v1/images/generations",
    "api_key": "sk-xxxx",
    "model_name": "Qwen/Qwen-Image"
  },
  "storage_service": {
    "endpoint": "https://172.18.132.71:9000",
    "access_key": "minioadmin",
    "secret_key": "transwarp123",
    "bucket_name": "znwd",
    "image_path": "generated/images",
    "secure": false
  }
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `images` | array | 生成的图像列表 |
| `generation_info` | object | 生成信息（包含使用的参数、耗时等） |

**images 数组元素结构：**
| 字段名 | 类型 | 说明 |
|--------|------|------|
| `image_path` | string | 对象存储路径（output_format为url时返回） |
| `image_base64` | string | Base64编码图像数据（output_format为base64时返回） |
| `image_format` | string | 图像格式（png/jpg/webp） |
| `revised_prompt` | string | 模型优化后的提示词（如有） |

**输出示例：**
```json
{
  "images": [
    {
      "image_path": "generated/images/img_20250128_101530_a1b2c3d4.png",
      "image_base64": "",
      "image_format": "png",
      "revised_prompt": "A flowchart diagram showing bank loan approval process with three main steps"
    }
  ],
  "generation_info": {
    "model": "Qwen/Qwen-Image",
    "style": "flowchart",
    "resolution": "1024x768",
    "created_at": "2025-01-28T10:30:00Z",
    "duration_ms": 3500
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
        "prompt": "请生成一张银行贷款审批流程的示意图，包含申请、审核、放款三个主要步骤",
        "style": "flowchart",
        "resolution": "1024x768",
        "output_format": "url",
        "num_images": 1,
        "image_service": {
            "base_url": "https://api.siliconflow.cn/v1/images/generations",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen-Image"
        },
        "storage_service": {
            "endpoint": "https://172.18.132.71:9000",
            "access_key": "minioadmin",
            "secret_key": "transwarp123",
            "bucket_name": "znwd",
            "image_path": "generated/images",
            "secure": False
        }
    }

    out = znwd_operators.run("image_generator_1_0_0", demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

**目录结构：**
```
.
├── README.md
├── core.py                # 核心业务流程编排
├── image_service.py       # 图像生成服务调用模块
├── storage_service.py     # 对象存储服务模块
├── log.py                 # 日志配置
├── main.py                # 算子入口函数
├── operator.yml           # 算子描述文件
└── response.py            # 标准响应封装
```

**处理逻辑：**
1. 参数校验：在 `main.py` 的 `run()` 函数中，对输入参数进行完整性、类型和取值范围校验
2. 图像生成：调用 `image_service.py` 中的 `call_image_generation` 函数，向配置的图像生成 API（兼容 OpenAI DALL-E 风格）发送请求，获取图像 URL 或 Base64 数据
3. 风格增强：根据 `style` 参数，自动在原始 `prompt` 后追加风格修饰词，优化生成效果
4. 结果处理：
   - 若 `output_format` 为 `base64`，直接返回图像 Base64 数据
   - 若 `output_format` 为 `url`，则调用 `storage_service.py` 中的上传函数，将图像（从 URL 下载或直接解码 Base64）上传至 S3 兼容的对象存储，并返回存储路径
5. 错误处理：所有异常均在算子内部捕获，不向外抛出。网络超时、服务错误等会返回对应的错误码和详细信息
6. 日志记录：使用 `log.py` 配置的 logger 记录关键步骤和错误信息，便于问题定位

**异常处理规范：**
- `run()` 函数禁止向外抛出异常，使用 `try-except Exception` 包裹整个函数逻辑
- 使用 `logger.exception()` 记录完整异常堆栈
- 异常时返回 `ResponseCode.BUSINESS_FAIL`（500）或对应的自定义错误码
- 在 `msg` 字段中包含具体错误原因，便于问题定位

**自定义错误码：**

| 错误码 | 说明 |
|--------|------|
| 501 | 图像生成服务调用失败 |
| 502 | 对象存储服务调用失败 |

**使用场景：**
1. 图文混合回答：在文字回答后附带解释性配图，增强用户理解
2. 流程介绍回答场景：生成业务流程图、操作示意图
3. 概念可视化：将抽象概念转化为直观图像