#### 文本转语音算子

**算子名称：** `tts_generator`

**功能说明：** 将文本内容转化为自然语言语音输出。使用外部 TTS API 服务进行语音合成，支持中文语音输出，可选多种语音角色（音色），支持语速控制。输出格式支持 URL（对象存储）或 Base64 编码。适用于语音问答、语音助手、无障碍服务等场景。

**输入参数：**

| 参数名            | 类型    | 是否必填 | 默认值      | 取值范围         | 说明                                           | 来源       |
| ----------------- | ------- | -------- | ----------- | ---------------- | ---------------------------------------------- | ---------- |
| `text`            | string  | 是       | 无          | -                | 待转换的文本内容                               | 上游传入   |
| `voice`           | string  | 否       | "alloy"     | alloy/echo/fable/onyx/nova/shimmer | 语音角色/音色    | 本轮配置   |
| `speed`           | float   | 否       | 1.0         | 0.25-4.0         | 语速倍率（0.25为慢速，1.0为正常，4.0为快速）    | 本轮配置   |
| `output_format`   | string  | 否       | "url"       | url/base64  | 输出格式                                      | 本轮配置   |
| `storage_service` | json    | 条件必填 | 无          | -                | 对象存储服务配置（output_format为url时必填）   | 本轮配置   |
| `tts_service`     | json    | 是       | 无          | -                | TTS服务连接信息（外部API）                     | 本轮配置   |

**文本长度限制：** 单次合成的文本长度不超过 2000 字符，超出将返回错误。

**tts_service 结构：**

```json
{
  "base_url": "https://api.siliconflow.cn/v1/audio/speech",
  "api_key": "sk-xxxx",
  "model": "fishaudio-1.4b"
}
```

**tts_service 字段说明：**

| 字段名    | 类型   | 说明                 |
| --------- | ------ | -------------------- |
| `base_url`| string | TTS API 服务地址     |
| `api_key` | string | API 密钥             |
| `model`   | string | TTS 模型名称         |

**storage_service 结构（与文生图算子保持一致）：**

```json
{
  "endpoint": "https://s3.cn-north-1.amazonaws.com.cn",
  "access_key": "your-access-key",
  "secret_key": "your-secret-key",
  "bucket_name": "znwd-audio",
  "audio_path": "generated/audio/",
  "secure": true
}
```

**语音角色定义：**

| 语音标识  | 语音名称 | 说明         |
| --------- | -------- | ------------ |
| `alloy`   | Alloy    | 默认语音（中性） |
| `echo`    | Echo     | 男声         |
| `fable`   | Fable    | 英式男声     |
| `onyx`    | Onyx     | 深沉男声     |
| `nova`    | Nova     | 女声         |
| `shimmer` | Shimmer  | 柔和女声     |

**输入示例1：基本语音合成（URL输出）**

```json
{
  "text": "您的信用卡被冻结可能由于风险监控触发或长期未激活。您可以采取以下方式解除冻结：拨打客服热线或携带身份证前往银行营业网点进行身份核验。",
  "voice": "nova",
  "speed": 1.0,
  "output_format": "url",
  "storage_service": {
    "endpoint": "https://s3.cn-north-1.amazonaws.com.cn",
    "access_key": "your-access-key",
    "secret_key": "your-secret-key",
    "bucket_name": "znwd-audio",
    "audio_path": "generated/audio/",
    "secure": true
  },
  "tts_service": {
    "base_url": "https://api.siliconflow.cn/v1/audio/speech",
    "api_key": "sk-xxxx",
    "model": "fishaudio-1.4b"
  }
}
```

**输入示例2：Base64格式输出**

```json
{
  "text": "欢迎使用智能语音助手。我可以帮您查询账户余额、办理转账汇款、了解理财产品。请告诉我您需要什么帮助？",
  "voice": "alloy",
  "speed": 1.2,
  "output_format": "base64",
  "tts_service": {
    "base_url": "https://api.siliconflow.cn/v1/audio/speech",
    "api_key": "sk-xxxx",
    "model": "fishaudio-1.4b"
  }
}
```

**输出参数：**

| 参数名            | 类型   | 说明                                     |
| ----------------- | ------ | ---------------------------------------- |
| `audio_data`      | array  | 生成的音频数据列表                       |
| `generation_info` | object | 生成信息（包含使用的参数、耗时等）       |

**audio_data 数组元素结构：**

| 字段名          | 类型   | 说明                                                         |
| --------------- | ------ | ------------------------------------------------------------ |
| `audio_path`    | string | 对象存储路径（output_format为url时返回，上传至对象存储后的文件路径，不含域名和bucket） |
| `audio_base64`  | string | Base64编码音频数据（output_format为base64时返回）            |
| `audio_format`  | string | 音频格式（固定为mp3）                                        |
| `duration_ms`   | int    | 音频时长（毫秒）                                             |
| `text_segment`  | string | 该段音频对应的文本（固定返回完整输入文本）                   |
| `segment_index` | int    | 分段索引（固定为0）                                          |

**generation_info 结构：**

| 字段名               | 类型   | 说明                       |
| -------------------- | ------ | -------------------------- |
| `model`              | string | 使用的模型名称             |
| `voice`              | string | 使用的语音角色             |
| `speed`              | float  | 使用的语速倍率             |
| `total_duration_ms`  | int    | 总音频时长（毫秒）         |
| `segment_count`      | int    | 分段数量（固定为1）         |
| `text_length`        | int    | 输入文本长度（字符数）     |
| `created_at`         | string | 生成时间（ISO 8601格式）   |
| `duration_ms`        | int    | 生成耗时（毫秒）           |

**输出示例1：URL格式输出**

```json
{
  "audio_data": [
    {
      "audio_path": "generated/audio/audio_20250130_143000_a1b2c3d4.mp3",
      "audio_base64": "",
      "audio_file": "",
      "audio_format": "mp3",
      "duration_ms": 8500,
      "text_segment": "您的信用卡被冻结可能由于风险监控触发或长期未激活。您可以采取以下方式解除冻结：拨打客服热线或携带身份证前往银行营业网点进行身份核验。",
      "segment_index": 0
    }
  ],
  "generation_info": {
    "model": "fishaudio-1.4b",
    "voice": "nova",
    "speed": 1.0,
    "total_duration_ms": 8500,
    "segment_count": 1,
    "text_length": 58,
    "created_at": "2025-01-30T14:30:00Z",
    "duration_ms": 1200
  }
}
```

**输出示例2：Base64格式输出**

```json
{
  "audio_data": [
    {
      "audio_path": "",
      "audio_base64": "//NkxAAAAANIAAAAAExBTUUzLjEwMKqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq//NkxAAAAANIAAAAAExBTUUzLjEwMKqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq",
      "audio_file": "",
      "audio_format": "mp3",
      "duration_ms": 6500,
      "text_segment": "欢迎使用智能语音助手。我可以帮您查询账户余额、办理转账汇款、了解理财产品。请告诉我您需要什么帮助？",
      "segment_index": 0
    }
  ],
  "generation_info": {
    "model": "fishaudio-1.4b",
    "voice": "alloy",
    "speed": 1.2,
    "total_duration_ms": 6500,
    "segment_count": 1,
    "text_length": 45,
    "created_at": "2025-01-30T14:31:00Z",
    "duration_ms": 900
  }
}
```

**输出示例3：错误响应（文本超长）**

```json
{
  "error": {
    "code": "TEXT_TOO_LONG",
    "message": "输入文本长度超过限制。当前长度：2500字符，最大长度：2000字符",
    "details": {
      "text_length": 2500,
      "max_length": 2000
    }
  }
}
```

**使用场景：**

1. **语音问答**：将文字答案转换为语音播报，提供多模态交互体验
2. **语音助手**：为智能客服、虚拟助手提供语音输出能力
3. **无障碍服务**：为视障用户提供语音阅读服务
4. **培训教育**：将培训材料转换为语音课程

**说明：**

- 使用外部 TTS API 服务（SiliconFlow，兼容 OpenAI Audio API 格式）
- 通过 HTTP POST 请求调用语音合成接口，支持 API Key 认证
- 音频格式为 MP3（采样率 24kHz），压缩率高，传输带宽占用小
- 不支持长文本分段合成，超过 2000 字符的文本直接返回错误，由上游控制文本长度
- 支持两种输出格式：
  - **url**：上传至对象存储，返回访问链接（持久化存储）
  - **base64**：直接返回 Base64 编码的音频数据（临时使用）
- 支持多种语音角色，涵盖男声、女声、不同风格的声音

**API 调用示例（伪代码）：**

```python
import requests

response = requests.post(
    "https://api.siliconflow.cn/v1/audio/speech",
    headers={
        "Authorization": "Bearer sk-xxxx"
    },
    json={
        "model": "fishaudio-1.4b",
        "input": "待转换的文本",
        "voice": "nova",
        "speed": 1.0
    }
)
audio_data = response.content  # MP3 格式音频二进制数据
```


