## 1. 基本信息

算子名称：文本转语音算子 

算子编号：tts_generator

## 2. 功能概述

将文本内容转化为自然语言语音输出。使用外部 TTS API 服务进行语音合成，支持中文语音输出，可选多种语音角色（音色），支持语速控制。输出格式支持 URL（对象存储）或 Base64 编码。适用于语音问答、语音助手、无障碍服务等场景。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
|--------|------|----------|--------|----------|------|
| `text` | string | 是 | 无 | - | 待转换的文本内容 |
| `voice` | string | 否 | "alloy" | alloy/echo/fable/onyx/nova/shimmer | 语音角色/音色 |
| `speed` | float | 否 | 1.0 | 0.25-4.0 | 语速倍率（0.25为慢速，1.0为正常，4.0为快速） |
| `output_format` | string | 否 | "url" | url/base64 | 输出格式 |
| `tts_service` | json | 是 | 无 | - | TTS服务连接信息（外部API） |
| `storage_service` | json | 条件必填 | 无 | - | 对象存储服务配置（output_format为url时必填） |

**文本长度限制：** 单次合成的文本长度不超过 2000 字符，超出将返回错误。

**tts_service 结构：**
```json
{
  "base_url": "https://api.siliconflow.cn/v1/audio/speech",
  "api_key": "sk-xxxx",
  "model": "fishaudio-1.4b"
}
```

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `base_url` | string | TTS API 服务地址 |
| `api_key` | string | API 密钥 |
| `model` | string | TTS 模型名称 |

**storage_service 结构：**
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

| 字段名 | 类型 | 是否必填 | 说明 |
|--------|------|----------|------|
| `endpoint` | string | 是 | 对象存储服务地址 |
| `access_key` | string | 是 | 访问密钥 |
| `secret_key` | string | 是 | 密钥 |
| `bucket_name` | string | 是 | 存储桶名称 |
| `audio_path` | string | 否 | 音频存储路径前缀 |
| `secure` | boolean | 否 | 是否使用HTTPS，默认为true |

**语音角色定义：**

| 语音标识 | 语音名称 | 说明 |
|----------|----------|------|
| `alloy` | Alloy | 默认语音（中性） |
| `echo` | Echo | 男声 |
| `fable` | Fable | 英式男声 |
| `onyx` | Onyx | 深沉男声 |
| `nova` | Nova | 女声 |
| `shimmer` | Shimmer | 柔和女声 |

**输入示例（URL输出）：**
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

**输入示例（Base64输出）：**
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

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `audio_data` | array | 生成的音频数据列表 |
| `generation_info` | object | 生成信息（包含使用的参数、耗时等） |

**audio_data 数组元素结构：**
| 字段名 | 类型 | 说明 |
|--------|------|------|
| `audio_path` | string | 对象存储路径（output_format为url时返回） |
| `audio_base64` | string | Base64编码音频数据（output_format为base64时返回） |
| `audio_format` | string | 音频格式（固定为mp3） |
| `duration_ms` | int | 音频时长（毫秒） |
| `text_segment` | string | 该段音频对应的文本 |
| `segment_index` | int | 分段索引（固定为0） |

**输出示例（URL格式）：**
```json
{
  "audio_data": [
    {
      "audio_path": "generated/audio/audio_20250130_143000_a1b2c3d4.mp3",
      "audio_base64": "",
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

**输出示例（Base64格式）：**
```json
{
  "audio_data": [
    {
      "audio_path": "",
      "audio_base64": "//NkxAAAAANIAAAAAExBTUUzLjEwMKqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq",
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

## 4. 使用示例

```python
# -*- coding: utf-8 -*-

import znwd_operators
import json


if __name__ == "__main__":
    demo_input = {
        "text": "欢迎使用智能语音助手。我可以帮您查询账户余额、办理转账汇款、了解理财产品。请告诉我您需要什么帮助？",
        "voice": "nova",
        "speed": 1.0,
        "output_format": "base64",
        "tts_service": {
            "base_url": "https://api.siliconflow.cn/v1/audio/speech",
            "api_key": "sk-xxxx",
            "model": "fishaudio-1.4b"
        }
    }

    out = znwd_operators.run("tts_generator_1_0_0", demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

**目录结构：**
```
.
├── README.md
├── core.py                # 核心业务流程编排
├── tts_service.py         # TTS 服务调用模块
├── storage_service.py     # 对象存储服务模块
├── log.py                 # 日志配置
├── main.py                # 算子入口函数
├── operator.yml           # 算子描述文件
└── response.py            # 标准响应封装
```

**处理逻辑：**
1. 参数校验：验证text、tts_service必填，验证output_format为url时storage_service必填
2. 文本长度检查：单次合成文本不超过2000字符
3. TTS生成：调用TTS API生成MP3格式音频二进制数据
4. 结果处理：
   - base64模式：直接返回Base64编码的音频数据
   - url模式：上传至对象存储并返回存储路径
5. 错误处理：所有异常均在算子内部捕获，不向外抛出

**异常处理规范：**
- `run()` 函数禁止向外抛出异常，使用 `try-except Exception` 包裹整个函数逻辑
- 使用 `logger.exception()` 记录完整异常堆栈
- 异常时返回 `ResponseCode.BUSINESS_FAIL`（500）或对应的自定义错误码
- 在 `msg` 字段中包含具体错误原因，便于问题定位

**自定义错误码：**

| 错误码 | 说明 |
|--------|------|
| 501 | TTS服务调用失败 |
| 502 | 对象存储服务调用失败 |
| 503 | 输入文本长度超过限制 |

**使用场景：**
1. 语音问答：将文字答案转换为语音播报，提供多模态交互体验
2. 语音助手：为智能客服、虚拟助手提供语音输出能力
3. 无障碍服务：为视障用户提供语音阅读服务
4. 培训教育：将培训材料转换为语音课程