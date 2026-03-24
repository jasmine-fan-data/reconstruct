# entity_normalizer_1_0_0

## 算子功能

实体标准化算子用于将输入实体映射为统一的标准名称和标准 ID，当前仅支持以下两类实体：

- 机构
- 行业

机构实体支持两种机构号类别：

- 8位机构号
- 4位机构号

当机构实体开启层级查询时，算子会返回当前机构的上级和下级机构信息；行业实体不返回层级扩展信息。

## 处理逻辑

### 机构标准化

1. 根据 `org_id_type` 选择对应的本地机构 CSV 数据。
2. 先按 `机构名称` 精确匹配。
3. 未命中时再按 `机构别称` 精确匹配。
4. 仍未命中时，若提供了向量库配置，则查询 Hybase 向量库。
5. 若开启 `include_hierarchy=yes`，则继续查询当前机构的上级和下级机构信息，并写入 `extra` 字段。

说明：

- 本地 CSV 中 `机构别称` 字段内部多个别称统一使用 `|` 分隔。
- 机构向量检索时会根据 `org_id_type` 过滤机构号长度。
  
### 行业标准化

1. 直接查询 Hybase 向量库。
2. 按 `index_config[0].top_k` 召回候选结果。
3. 过滤低于 `retrieve_score` 的结果。
4. 返回首个有效标准化结果（top1）。

说明：

- 行业实体必须提供 `vector_store`、`embedding_service` 和 `index_config[0].index_name`。
- `index_config[0].top_k` 用于控制候选召回数量，最终仍只返回 1 条标准化结果。
- 行业实体不返回层级信息，`level` 和 `extra` 固定为空字符串。

## 算子输入输出定义

### 输入参数

| 参数名 | 类型 | 是否必填 | 说明 |
| --- | --- | --- | --- |
| `entities` | string | 是 | 待标准化的实体名称，多个值用英文逗号分隔 |
| `entity_type` | string | 是 | 实体类型，仅支持 `org`、`industry` |
| `org_id_type` | string | 否 | 机构号类别，仅机构场景生效，支持 `org_id_8`、`org_id_4`，默认 `org_id_8` |
| `include_hierarchy` | string | 否 | 是否查询机构层级，仅机构场景生效，支持 `yes`、`no`，默认 `no` |
| `vector_store` | object | 否 | 向量库连接配置；行业场景必填 |
| `embedding_service` | object | 否 | Embedding 服务配置；行业场景必填 |
| `index_config` | array | 否 | 索引配置列表，当前只读取第 1 项；行业场景必填 |
| `retrieve_score` | float | 否 | 向量检索阈值，默认 `0.3` |

### 输出参数

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `entity_type` | string | 输出实体类型，大写值：`ORG` 或 `INDUSTRY` |
| `normalized` | array | 标准化结果数组 |

`normalized` 数组元素字段如下：

| 字段名 | 类型 | 说明 |
| --- | --- | --- |
| `source` | string | 原始输入名称，用于与标准化结果对应 |
| `id` | string | 标准化后的实体 ID |
| `name` | string | 标准化后的实体名称 |
| `level` | string | 实体所属层级；行业场景为空 |
| `extra` | string | 机构场景开启层级查询时返回 JSON 字符串，包含 `parent` 和 `children`；其他情况为空 |

## 输入输出示例

### 示例 1：机构标准化并查询层级

输入：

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

输出：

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
        "extra": "{\"parent\":{\"id\":\"00000001\",\"name\":\"浦发银行\",\"level\":\"1\"},\"children\":[{\"id\":\"01510100\",\"name\":\"北京分行海淀区支行\",\"level\":\"3\"},{\"id\":\"01510200\",\"name\":\"北京分行朝阳支行\",\"level\":\"3\"}]}"
      },
      {
        "source": "北分",
        "id": "01500000",
        "name": "北京分行",
        "level": "2",
        "extra": "{\"parent\":{\"id\":\"00000001\",\"name\":\"浦发银行\",\"level\":\"1\"},\"children\":[{\"id\":\"01510100\",\"name\":\"北京分行海淀区支行\",\"level\":\"3\"},{\"id\":\"01510200\",\"name\":\"北京分行朝阳支行\",\"level\":\"3\"}]}"
      }
    ]
  }
}
```

### 示例 2：行业标准化

输入：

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
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "embedding_service",
    "ApiName": "bge-m3-fengxian-new"
  },
  "index_config": [
    {
      "index_name": "entity_index",
      "top_k": 1
    }
  ],
  "retrieve_score": 0.3
}
```

输出：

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

## 错误处理

- 参数校验失败时返回 `code=400`。
- 算子运行异常时返回 `code=500`，并在 `msg` 中带出具体错误信息。
- 当提供了 `vector_store` 时，会先解密 `TRS_DATABASE_LICENSE`，解密失败会作为参数错误返回，因此示例中的 `TRS_DATABASE_LICENSE` 需替换为真实可解析的加密串，不能直接使用占位值。
- 机构场景下，本地数据未命中且向量检索不可用时，不抛异常，返回空 `id` 的结果项。
- 行业场景下，缺少向量检索必填配置时直接返回参数错误。

## 边界能力

- 支持单次输入多个实体，返回顺序与输入顺序一致。
- 支持机构名称精确匹配和机构别称精确匹配。
- 支持 8 位机构号和 4 位机构号两套本地机构数据。
- 机构层级查询仅返回同一机构号类别数据集中的上级和下级机构。
- 机构上级机构若无法在本地表中反查到完整记录，`extra.parent` 返回空对象 `{}`。
- 行业实体不返回层级扩展信息。
