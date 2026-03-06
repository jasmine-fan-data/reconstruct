# entity_normalizer_1_0_0 — 实体标准化算子

## 功能说明

将各类实体名称（分行、机构、区域、省份、行业、客群、五大行等）标准化为系统内部 ID 与规范名称，输出 `[{"name": "...", "id": "..."}]` 格式。

- 只做"名称 → ID"映射，不涉及机构层级勾稽关系查询
- 找不到的实体 `id` 字段返回空字符串，由调用方决定兜底策略
- 对应原系统中 `branch_stand()` / `org_stand()` / `org_stand_5()` / `area_stand()` / `province_stand()` / `hy_stand()` / `cust_scale_stand()` 等函数

### 处理策略

遵循原始罗盘项目的查询模式（`get_para_id` + `retrieve_org`）：

**ORG 类型实体（branch / org / area / province / bank）：**
1. 先在本地实体数据（`data/entity_data.xlsx`）中按 `name` 精确匹配（等价于原项目 `get_para_id` 的 `WHERE name='{query}'`）
2. `name` 未命中时，再按 `name_alter`（机构别称）精确匹配
3. 仍未命中时，调用向量检索兜底（等价于原项目 `retrieve_org(emp_id, name, 'ORG' filter)`）
4. 向量检索也未命中时返回 `id=""` 的条目

**HY / KQ 类型实体（industry / customer_group）：**
1. 直接调用向量检索（等价于原项目 `hy_stand` / `cust_scale_stand` 直接走 `retrieve_org`，不经过 SQLite）
2. 未命中时返回 `id=""` 的条目

### 支持的 entity_type

| entity_type | 对应原函数 | 向量检索 knowledge_type |
|-------------|-----------|------------------------|
| `branch` | branch_stand | `ORG` |
| `org` | org_stand | `ORG` |
| `area` | area_stand | `ORG` |
| `province` | province_stand | `ORG` |
| `bank` | org_stand_5 | `ORG` |
| `industry` | hy_stand | `HY` |
| `customer_group` | cust_scale_stand | `KQ` |

## 目录结构

```
entity_normalizer_1_0_0/
├── main.py             # 算子入口，提供 run() 函数
├── core.py             # normalize_entities() 核心逻辑 + 模块级 DataFrame 缓存
├── operator.yml        # 算子描述文件（输入输出参数定义）
├── response.py         # 响应结构定义
├── log.py              # 日志配置
├── data/
│   └── entity_data.xlsx    # 实体样例数据（随算子打包，mock 数据）
└── README.md
```

## 快速开始

### 运行测试

```bash
uv run python operators_mock/entity_normalizer_1_0_0/main.py
```

## 算子输入输出

### 输入参数

```python
inputs = {
    "entities": "浦发银行,工商银行",    # 必填，逗号分隔的实体名称
    "entity_type": "bank",             # 必填，实体类型枚举
    "scene": "tj_ty_index",       # 必填，场景标签（对应 scene）
    # 可选：向量检索兜底所需，mock 版本不使用
    "vector_store": {
        "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
        "TRS_DATABASE_DB": "index_qa_db",
        "TRS_DATABASE_LICENSE": "xxxx"
    },
    "embedding_service": {
        "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "AIIfcCptyGtwStmSvc",
        "ApiName": "bge-m3-fengxian-new"
    },
    "index_config": [
        {
            "index_name": "index1",
            "top_k": 1
        }
    ],
}
```

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `entities` | string | 是 | 逗号分隔的实体名称，如 `"浦发银行,工商银行"` |
| `entity_type` | string | 是 | 实体类型，取值见上方枚举表 |
| `scene` | string | 是 | 场景标识，用于实体数据过滤和向量库索引选择（如 `tj_ty_index`、`ncma_index`、`cwfx_index`、`cwfxkq_index`、`jg_index`） |
| `vector_store` | object | 否 | 向量库连接信息，生产版本兜底检索使用 |
| `embedding_service` | object | 否 | Embedding 服务连接信息，生产版本兜底检索使用 |
| `index_config` | array | 否 | 向量库索引配置列表，每项含 `index_name`（索引名称）和 `top_k`（返回条数），生产版本兜底检索使用 |

### 输出结果

```python
{
    "code": 200,
    "msg": "请求成功",
    "data": {
        "normalized": [
            {"name": "浦发银行", "id": "00000001"},
            {"name": "工商银行", "id": "00000002"}
        ]
    }
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `code` | int | 状态码（200 成功，400 参数错误，500 业务失败） |
| `msg` | string | 响应消息 |
| `data.normalized` | array | 标准化后的实体列表，每项含 `name`（规范名称）和 `id`（系统 ID，未命中时为空字符串） |

## 使用示例

```python
from main import run

# 场景 1：tj_ty_index 场景，bank 类型
result = run({
    "entities": "浦发银行,工商银行",
    "entity_type": "bank",
    "scene": "tj_ty_index",
    "vector_store": {...},
    "embedding_service": {...},
    "index_config": [...],
})
# 输出结果：
# {
#   "code": 200,
#   "data": {
#     "normalized": [
#       {"name": "浦发银行", "id": "00000001"},
#       {"name": "工商银行", "id": "00000002"}
#     ]
#   }
# }

# 场景 2：cwfx_index 场景，industry 类型
result = run({
    "entities": "通用设备制造业",
    "entity_type": "industry",
    "scene": "cwfx_index",
    "vector_store": {...},
    "embedding_service": {...},
    "index_config": [...],
})
# 输出结果：
# {
#   "code": 200,
#   "data": {
#     "normalized": [
#       {"name": "通用设备制造业", "id": "00000001"}
#     ]
#   }
# }
```

## 各场景使用方式

| 场景 | entity_type |
|------|------------|
| jg_index | `branch` |
| ncma_index | `org` / `area` / `industry` |
| cwfx_index | `industry` |
| cwfxkq_index | `industry` / `customer_group` |
| tj_ty_index | `bank` / `area` / `province` / `branch` |

## 数据文件说明

### 文件格式

`data/entity_data.xlsx`（或 `entity_data.csv`）与原始项目的知识数据 Excel（`向量数据库加载内容.xlsx`）列格式完全一致，支持中文列名直接加载：

| 中文列名 | 英文字段名 | 说明 |
|---|---|---|
| `日期` | `statis_dt` | 数据日期 |
| `知识类型` | `knowledge_type` | 实体类型：`ORG`（机构类）/ `HY`（行业）/ `KQ`（客群） |
| `文档编号` | `doc_id` | 文档编号 |
| `文档名称` | `doc_name` | 文档名称 |
| `是否有效` | `is_valid` | 是否有效（`0` 表示无效，会被过滤掉） |
| `场景一级分类` | `label_1_name` | 场景名称 |
| `场景一级编号` | `label_1_id` | **场景标识（即 chat_label，如 `tj_ty_index`、`ncma_index`）** |
| `场景二级分类` | `label_2_name` | 场景二级分类 |
| `场景二级编号` | `label_2_id` | 场景二级编号 |
| `场景三级分类` | `label_3_name` | 场景三级分类 |
| `场景三级编号` | `label_3_id` | 场景三级编号 |
| `场景四级分类` | `label_4_name` | 场景四级分类 |
| `场景四级编号` | `label_4_id` | 场景四级编号 |
| `知识编号` | `knowledge_id` | **实体 ID（对应输出的 `id` 字段）** |
| `知识内容` | `knowledge_content` | **实体规范名称（精确匹配的主键列）** |
| `知识补充` | `knowledge_sup` | 实体别名/别称（逗号分隔，name 未命中时作为备用匹配列） |
| `知识口径` | `knowledge_scope` | 知识口径 |
| `查询方式` | `search_method` | 查询方式 |
| `数据来源` | `data_source` | 数据来源 |
| `主管部门` | `dep_name` | 主管部门 |
| `备用字段1`~`备用字段5` | `backup_field1`~`backup_field5` | 备用字段 |

### 内存分表策略

原始项目为了查询性能，将知识 Excel 拆分为多张 SQLite 表（`index_qa_knowledge`、`index_qa_org_{chat_label}` 等）。本算子采用等价的**内存分表**策略：

| 原始 SQLite 表 | 内存 DataFrame | 用途 |
|---|---|---|
| `index_qa_org_{chat_label}` | `_ORG_DF`（`knowledge_type == "ORG"`） | ORG 类实体精确匹配 |
| （HY 仅走向量库）| `_HY_DF`（`knowledge_type == "HY"`） | 行业实体 mock 模糊匹配兜底 |
| （KQ 仅走向量库）| `_KQ_DF`（`knowledge_type == "KQ"`） | 客群实体 mock 模糊匹配兜底 |

数据文件在进程启动后**模块级懒加载一次**，后续查询直接在内存中过滤，无需重复 I/O。

## 注意事项

- 所有异常均在算子内部捕获，不向外抛出；异常时返回 `code=500`
- `entity_type` 传入非法值时返回 `code=400`
- 找不到 ID 的实体不会被剔除，而是以 `id=""` 保留在结果中，由调用方决定如何处理
