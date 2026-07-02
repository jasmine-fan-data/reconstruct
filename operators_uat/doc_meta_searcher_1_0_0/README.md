## 1. 基本信息

算子名称：文档元信息查询算子 

算子编号：doc_meta_searcher

## 2. 功能概述

通过 Function Call 查询知识库文档的元信息，解决文档列举、资产统计等类别问题。支持按多维度条件（知识专栏、所属部门、时间范围、文档类型、分类标签）查询文档数量、文档列表和统计信息，为知识盘点和资产治理提供数据支持。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
|--------|------|----------|--------|----------|------|
| `messages` | array | 否 | [] | - | 历史对话消息（用于上下文理解） |
| `fn_name` | string | 是 | 无 | get_knowledge_stats / list_knowledge_by_category | 调用的函数名称 |
| `state_args` | object | 是 | 无 | - | 查询条件参数 |
| `category_args` | object | 否 | {} | - | 分类查询参数（仅list_knowledge_by_category函数需要） |
| `goldendb_config` | object | 是 | 无 | - | GoldenDB数据库连接配置 |
| `llm_service` | json | 否 | 无 | - | LLM服务连接信息（用于智能参数解析，可选） |

**state_args 结构说明：**

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
|--------|------|----------|--------|------|
| `brand_prefix` | string | 否 | 无 | 知识专栏名称 |
| `department` | string | 否 | 无 | 所属部门 |
| `start_time` | string | 否 | 无 | 起始时间（yyyy-MM-dd） |
| `end_time` | string | 否 | 无 | 结束时间（yyyy-MM-dd） |
| `file_type` | string | 否 | 无 | 文件类型（如.docx） |
| `knowledge_base_id` | string | 是 | 无 | 知识库ID |

**category_args 结构说明：**

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
|--------|------|----------|--------|------|
| `category` | string | 是 | 无 | 分类标签（制度/行业/案例/产品/流程） |
| `limit` | int | 否 | 10 | 返回结果数量限制 |

**goldendb_config 结构说明：**

| 字段名 | 类型 | 是否必填 | 默认值 | 说明 |
|--------|------|----------|--------|------|
| `host` | string | 是 | 无 | 数据库主机地址 |
| `port` | int | 是 | 无 | 数据库端口 |
| `database` | string | 是 | 无 | 数据库名称 |
| `user` | string | 是 | 无 | 数据库用户名 |
| `password` | string | 是 | 无 | 数据库密码 |
| `password_is_base64` | boolean | 否 | false | 密码是否为Base64编码 |

**输入示例（知识列举）：**
```json
{
  "messages": [
    {
      "role": "user",
      "content": "帮我查一下数智普惠专栏在2025年有哪些行业类的文档？"
    }
  ],
  "fn_name": "list_knowledge_by_category",
  "state_args": {
    "brand_prefix": "数智普惠",
    "department": "总行普惠金融部",
    "start_time": "2025-01-01",
    "end_time": "2025-12-31",
    "file_type": ".docx",
    "knowledge_base_id": "66da7a5d-8151-4938-951a-683989135606"
  },
  "category_args": {
    "category": "行业",
    "limit": 3
  },
  "goldendb_config": {
    "host": "21.36.14.105",
    "port": 8888,
    "database": "applet_backend",
    "user": "kep",
    "password": "a2VwQDEyMzQ1Ng==",
    "password_is_base64": true
  }
}
```

**输入示例（知识统计）：**
```json
{
  "messages": [
    {
      "role": "user",
      "content": "统计一下数智普惠专栏2025年的文档数量分布情况"
    }
  ],
  "fn_name": "get_knowledge_stats",
  "state_args": {
    "brand_prefix": "数智普惠",
    "department": "总行普惠金融部",
    "start_time": "2025-01-01",
    "end_time": "2025-12-31",
    "file_type": ".docx",
    "knowledge_base_id": "66da7a5d-8151-4938-951a-683989135606"
  },
  "category_args": {},
  "goldendb_config": {
    "host": "21.36.14.105",
    "port": 8888,
    "database": "applet_backend",
    "user": "kep",
    "password": "a2VwQDEyMzQ1Ng==",
    "password_is_base64": true
  }
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `code` | int | 响应状态码（200为成功） |
| `msg` | string | 响应消息 |
| `data` | object | 查询结果数据 |

**data 对象结构：**

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `success` | boolean | 查询是否成功 |
| `called_function` | string | 实际调用的函数名称 |
| `reasoning` | string | 查询推理类型（list_content/stats_data） |
| `retrieved_items` | array | 检索到的文档列表（list函数返回） |
| `stats_summary` | array | 统计摘要信息（stats函数返回） |

**输出示例（知识列举）：**
```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "success": true,
    "called_function": "list_knowledge_by_category",
    "reasoning": "list_content",
    "stats_summary": [],
    "retrieved_items": [
      {
        "doc_id": "66da7a5d-8151-4938-951a-683989135606",
        "doc_name": "制造业行业分析报告2025",
        "meta_data": "{\"category\": \"行业\", \"department\": \"总行普惠金融部\", \"create_time\": \"2025-03-15\", \"file_type\": \".docx\", \"file_size\": \"2.5MB\", \"author\": \"张三\"}"
      },
      {
        "doc_id": "77ea8b6e-9262-5a49-a62b-794a89246717",
        "doc_name": "零售业市场调研报告",
        "meta_data": "{\"category\": \"行业\", \"department\": \"总行普惠金融部\", \"create_time\": \"2025-05-20\", \"file_type\": \".docx\", \"file_size\": \"1.8MB\", \"author\": \"李四\"}"
      },
      {
        "doc_id": "88fb9c7f-a373-6b5a-b73c-8a5b9a357828",
        "doc_name": "农业行业发展趋势分析",
        "meta_data": "{\"category\": \"行业\", \"department\": \"总行普惠金融部\", \"create_time\": \"2025-08-10\", \"file_type\": \".docx\", \"file_size\": \"3.2MB\", \"author\": \"王五\"}"
      }
    ]
  }
}
```

**输出示例（知识统计）：**
```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "success": true,
    "called_function": "get_knowledge_stats",
    "reasoning": "stats_data",
    "retrieved_items": [],
    "stats_summary": [
      { "knowledge_type": "total", "type_count": 493 },
      { "knowledge_type": "行业", "type_count": 493 },
      { "knowledge_type": "制度", "type_count": 236 },
      { "knowledge_type": "案例", "type_count": 147 },
      { "knowledge_type": "产品", "type_count": 13 },
      { "knowledge_type": "流程", "type_count": 11 }
    ]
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
        "messages": [
            {
                "role": "user",
                "content": "帮我查一下数智普惠专栏在2025年有哪些行业类的文档？"
            }
        ],
        "fn_name": "list_knowledge_by_category",
        "state_args": {
            "brand_prefix": "数智普惠",
            "department": "总行普惠金融部",
            "start_time": "2025-01-01",
            "end_time": "2025-12-31",
            "file_type": ".docx",
            "knowledge_base_id": "66da7a5d-8151-4938-951a-683989135606"
        },
        "category_args": {
            "category": "行业",
            "limit": 3
        },
        "goldendb_config": {
            "host": "21.36.14.105",
            "port": 8888,
            "database": "applet_backend",
            "user": "kep",
            "password": "a2VwQDEyMzQ1Ng==",
            "password_is_base64": True
        }
    }

    out = znwd_operators.run("doc_meta_searcher_1_0_0", demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

**目录结构：**
```
.
├── README.md
├── core.py                # Mock数据构造（检索项和统计摘要）
├── log.py                 # 日志配置
├── main.py                # 算子入口函数（参数校验、错误捕获）
├── operator.yml           # 算子描述文件
└── response.py            # 标准响应封装
```

**处理逻辑：**
1. 参数校验：验证必填参数（fn_name、state_args、goldendb_config）是否存在
2. Mock数据构造：根据fn_name参数返回对应的模拟数据
   - `list_knowledge_by_category`：返回文档列表（retrieved_items）
   - `get_knowledge_stats`：返回统计摘要（stats_summary）
3. 错误处理：所有异常均在算子内部捕获，不向外抛出

**异常处理规范：**
- `run()` 函数禁止向外抛出异常，使用 `try-except Exception` 包裹整个函数逻辑
- 使用 `logger.exception()` 记录完整异常堆栈
- 异常时返回 `ResponseCode.BUSINESS_FAIL`（500）或对应的自定义错误码
- 在 `msg` 字段中包含具体错误原因，便于问题定位

**标准状态码：**

| 状态码 | 说明 | 使用场景 |
|--------|------|----------|
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 算子执行过程中发生异常或业务逻辑处理失败 |

**使用场景：**
1. 知识盘点：定期统计知识库文档数量、类型分布，了解知识资产现状
2. 资产治理问答：回答"某部门有多少文档"、"某时间段新增了哪些文档"等问题
3. 分类查询：按业务分类（制度/行业/案例/产品/流程）快速定位相关文档
4. 合规审计：统计特定时间范围内的文档变更情况，支持审计需求