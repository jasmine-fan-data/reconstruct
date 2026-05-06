## 1. 基本信息

算子名称：实体标准化算子 

算子编号：entity_normalizer

## 2. 功能概述

将输入实体映射为统一的标准名称和标准 ID，当前支持机构（org）与行业（industry）两类实体。机构实体支持两种机构号类别（8位/4位），通过本地 CSV 文件进行精确匹配，未命中时降级到向量检索兜底。可通过 `include_hierarchy` 控制是否返回上级、下级机构信息。行业实体仅返回标准化 ID 与名称，不返回层级扩展信息。未命中的实体保留原始名称并返回空 ID。

## 3. 参数说明

### 3.1 输入参数

| 参数名 | 类型 | 是否必填 | 默认值 | 取值范围 | 说明 |
|--------|------|----------|--------|----------|------|
| `entities` | string | 是 | 无 | - | 待标准化的实体名称，多个用英文逗号分隔 |
| `entity_type` | string | 是 | 无 | org / industry | 实体类型 |
| `org_id_type` | string | 否 | org_id_8 | org_id_8 / org_id_4 | 机构号类别，仅机构场景生效 |
| `include_hierarchy` | string | 否 | no | yes / no | 是否查询机构层级，仅机构场景生效 |
| `vector_store` | object | 条件 | 无 | - | 向量库配置；行业场景必填，机构场景用于兜底检索 |
| `embedding_service` | object | 条件 | 无 | - | Embedding服务配置；行业场景必填 |
| `index_config` | array | 条件 | [] | - | 索引配置列表，当前只读第1项；行业场景必填 |
| `retrieve_score` | float | 否 | 0.3 | 0-1 | 向量检索阈值 |

**输入示例（机构）：**
```json
{
  "entities": "北京分行,北分",
  "entity_type": "org",
  "org_id_type": "org_id_8",
  "include_hierarchy": "yes",
  "vector_store": {},
  "embedding_service": {},
  "index_config": [],
  "retrieve_score": 0.3
}
```

**输入示例（行业）：**
```json
{
  "entities": "金融业",
  "entity_type": "industry",
  "vector_store": {
    "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
    "TRS_DATABASE_DB": "index_qa_db",
    "TRS_DATABASE_LICENSE": "xxxx"
  },
  "embedding_service": {
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ApiName": "bge-m3-fengxian-new"
  },
  "index_config": [{"index_name": "entity_index", "top_k": 1}],
  "retrieve_score": 0.3
}
```

### 3.2 输出参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `entity_type` | string | 输出实体类型，大写值：ORG 或 INDUSTRY |
| `normalized` | array | 标准化结果数组 |

**normalized 数组元素结构：**

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `source` | string | 原始输入名称 |
| `id` | string | 标准化后的实体 ID |
| `name` | string | 标准化后的实体名称 |
| `level` | string | 实体层级；行业场景为空 |
| `extra` | string | 机构层级查询时返回 JSON（含 parent/children）；其他为空 |

**输出示例（机构）：**
```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "entity_type": "ORG",
    "normalized": [
      {
        "source": "北京分行",
        "id": "01500000",
        "name": "北京分行",
        "level": "2",
        "extra": "{\"parent\":{\"id\":\"00000001\",\"name\":\"浦发银行\",\"level\":\"1\"},\"children\":[{\"id\":\"01510100\",\"name\":\"北京分行海淀区支行\",\"level\":\"3\"}]}"
      },
      {
        "source": "北分",
        "id": "01500000",
        "name": "北京分行",
        "level": "2",
        "extra": "{\"parent\":{\"id\":\"00000001\",\"name\":\"浦发银行\",\"level\":\"1\"},\"children\":[]}"
      }
    ]
  }
}
```

**输出示例（行业）：**
```json
{
  "code": 200,
  "msg": "请求成功",
  "data": {
    "entity_type": "INDUSTRY",
    "normalized": [
      {
        "source": "金融业",
        "id": "1231456",
        "name": "金融业",
        "level": "",
        "extra": ""
      }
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
        "entities": "北京分行,北分",
        "entity_type": "org",
        "org_id_type": "org_id_8",
        "include_hierarchy": "yes",
        "vector_store": {},
        "embedding_service": {},
        "index_config": [],
        "retrieve_score": 0.3
    }

    out = znwd_operators.run("entity_normalizer_1_0_0", demo_input)
    print(json.dumps(out, ensure_ascii=False, indent=2))
```

## 5. 算子说明

**目录结构：**
```
.
├── README.md
├── core.py                      # 核心逻辑（机构/行业标准化、层级查询）
├── main.py                      # 算子入口（参数校验、错误捕获）
├── operator.yml                 # 算子描述文件
├── log.py                       # 日志配置
├── response.py                  # 标准响应封装
└── data/
    ├── index_qa_org_ncma_index.csv   # 8位机构号数据
    ├── index_qa_org_rtbn_index.csv   # 4位机构号数据
    └── entity_data.csv               # 行业/客群元数据
```

**词典文件说明：**

| 文件 | 机构号长度 | 用途 | 关键字段 |
|------|-----------|------|----------|
| `index_qa_org_ncma_index.csv` | 8位 | 机构本地精确匹配（ncma口径） | 机构名称、机构别称、机构号、机构层级、机构信息 |
| `index_qa_org_rtbn_index.csv` | 4位 | 机构本地精确匹配（rtbn口径） | 机构名称、机构别称、机构号、机构层级、机构信息 |
| `entity_data.csv` | - | 行业/客群元数据（预留扩展） | 知识类型、知识编号、知识内容 |

**处理逻辑：**
1. 参数校验：验证 entities、entity_type 必填；行业场景必须提供向量检索配置
2. 机构标准化：
   - 根据 `org_id_type` 选择对应的 CSV 文件
   - 先按机构名称精确匹配
   - 未命中按机构别称精确匹配（CSV 中 `机构别称` 字段用 `|` 分隔）
   - 仍未命中且提供向量配置时进行向量检索兜底
   - 开启层级查询时从 CSV 的 `children_map` 中获取下级机构，从 `机构信息` 获取上级机构
3. 行业标准化：直接进行向量检索，返回 top1 结果
4. 未命中实体：保留原始名称，返回空 ID

**异常处理规范：**
- `run()` 函数禁止向外抛出异常，使用 `try-except Exception` 包裹整个函数逻辑
- 使用 `logger.exception()` 记录完整异常堆栈
- 异常时返回 `ResponseCode.BUSINESS_FAIL`（500）
- 在 `msg` 字段中包含具体错误原因，便于问题定位

**标准状态码：**

| 状态码 | 说明 | 使用场景 |
|--------|------|----------|
| 200 | 请求成功 | 算子执行成功，返回完整的预期结果 |
| 400 | 参数校验失败 | 输入参数缺失、格式错误或不符合校验规则 |
| 500 | 业务处理失败 | 算子执行过程中发生异常或业务逻辑处理失败 |

**使用场景：**
1. 机构名称标准化：将分行的多种称呼（如"北京分行"、"北分"）统一映射到标准机构ID
2. 行业分类标准化：将行业名称映射到标准行业分类代码
3. 机构层级查询：获取指定机构的上级和下级机构信息