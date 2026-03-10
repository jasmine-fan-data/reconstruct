#### 文生图算子

**算子名称：** `image_generator`

**功能说明：** 根据自然语言指令生成符合语义描述的图像内容，作为文本问答的补充表达方式。支持中文指令输入，可选风格控制（示意图、流程图、写实、插画等），可输出多分辨率、多风格结果。

**输出格式说明：**

- `url` 模式：生成的图像将自动上传至配置的对象存储服务（如 S3、阿里云OSS、MinIO等），返回对象存储中的文件路径（不含域名和bucket）。适用于需要持久化存储和分享的场景。
- `base64` 模式：图像以 Base64 编码格式直接返回，适用于即时展示或临时使用的场景。

**输入参数：**

| 参数名               | 类型   | 是否必填 | 默认值    | 取值范围                                                | 说明                                                     | 来源      |
| -------------------- | ------ | -------- | --------- | ------------------------------------------------------- | -------------------------------------------------------- | -------------- |
| `prompt`             | string | 是       | 无        | -                                                       | 图像描述（中文或英文）                                     | 本轮配置 |
| `style`              | string | 否       | "default" | default/diagram/flowchart/realistic/illustration/sketch | 图像风格                                                   | 本轮配置       |
| `resolution`         | string | 否       | "512x512" | 256x256/512x512/1024x1024/1024x768/768x1024         | 输出分辨率                                                   | 本轮配置       |
| `output_format`      | string | 否       | "url"     | url/base64                                              | 输出格式                                                   | 本轮配置       |
| `num_images`         | int    | 否       | 1         | 1-4                                                     | 生成图像数量                                               | 本轮配置       |
| `num_inference_steps` | int    | 否       | 1      | 1-100                                                   | 推理步数（可选，步数越多质量越高但速度越慢，默认值为1） | 本轮配置       |
| `image_service`      | json   | 是       | 无        | -                                                       | 图像生成服务配置                                           | 本轮配置       |
| `storage_service`    | json   | 否       | 无        | -                                                       | 对象存储服务配置（output_format为url时必填）                   | 本轮配置       |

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

| 字段名        | 类型    | 是否必填 | 说明                                                    |
| ------------- | ------- | -------- | ------------------------------------------------------- |
| `endpoint`    | string  | 是       | 对象存储服务地址                                        |
| `access_key`  | string  | 是       | 访问密钥                                                |
| `secret_key`  | string  | 是       | 访问密钥                                                |
| `bucket_name` | string  | 是       | 存储桶名称                                              |
| `image_path`  | string  | 否       | 图像存储路径前缀，默认为空（根目录）                    |
| `secure`      | boolean | 否       | 是否使用HTTPS，默认为true                               |

**输入示例：**

```json
{
  "prompt": "请生成一张银行贷款审批流程的示意图，包含申请、审核、放款三个主要步骤",
  "style": "flowchart",
  "resolution": "1024x768",
  "output_format": "url",
  "num_images": 1,
  "image_service": {
    "base_url": "https://api.xxx.com/v1/images/generations",
    "api_key": "sk-xxxx",
    "model_name": "dall-e-3"
  },
  "storage_service": {
    "endpoint": "https://s3.cn-north-1.amazonaws.com.cn",
    "access_key": "your-access-key",
    "secret_key": "your-secret-key",
    "bucket_name": "znwd-images",
    "image_path": "generated/images/",
    "secure": true
  }
}
```

**输出参数：**

| 参数名            | 类型   | 说明                                     |
| ----------------- | ------ | ---------------------------------------- |
| `images`          | array  | 生成的图像列表                           |
| `generation_info` | object | 生成信息（包含使用的参数、耗时、token等） |

**images 数组元素结构：**

| 字段名          | 类型   | 说明                                                         |
| --------------- | ------ | ------------------------------------------------------------ |
| `image_path`    | string | 对象存储路径（output_format为url时返回，上传至对象存储后的文件路径，不含域名和bucket） |
| `image_base64`  | string | Base64编码图像数据（output_format为base64时返回）             |
| `image_format`  | string | 图像格式（png/jpg/webp）                                      |
| `revised_prompt`| string | 模型优化后的提示词（如有）                                    |

**输出示例：**

```json
{
  "images": [
    {
      "image_path": "generated/images/img_20250128_101530_a1b2c3d4.png",
      "image_base64": "",
      "image_format": "png",
      "revised_prompt": "A flowchart diagram showing bank loan approval process with three main steps: application submission, review and approval, and loan disbursement, in a clean professional style"
    }
  ],
  "generation_info": {
    "model": "dall-e-3",
    "style": "flowchart",
    "resolution": "1024x768",
    "created_at": "2025-01-28T10:30:00Z",
    "duration_ms": 3500
  }
}
```

**使用场景：**

1. **图文混合回答**：在文字回答后附带解释性配图，增强用户理解
2. **流程介绍回答场景**：生成业务流程图、操作示意图
3. **概念可视化**：将抽象概念转化为直观图像


