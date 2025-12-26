# -*- coding: utf-8 -*-

"""
Mock 数据模块，用于测试环境模拟接口返回
"""

# MDI 接口 - 财务分析场景 mock 数据
MOCK_MDI_CWFX_RESPONSE = {
    "code": "200",
    "msg": "查询成功",
    "data": [
        {
            "idx_name": "流动资产周转率客群均值",
            "idx_cd": "COCAZ00010013BA1001M_001",
            "COCAZ00010013BA1001M": "1.23",
            "idy_name": "通用设备制造业",
            "idy_cd": "HY001",
            "cust_scale_name": "小型",
            "idx_dt": "2023-12-31",
            "RANK": "5"
        },
        {
            "idx_name": "流动资产周转率客群均值",
            "idx_cd": "COCAZ00010013BA1001M_001",
            "COCAZ00010013BA1001M": "1.45",
            "idy_name": "通用设备制造业",
            "idy_cd": "HY001",
            "cust_scale_name": "中型",
            "idx_dt": "2023-12-31",
            "RANK": "3"
        }
    ]
}

# MDI 接口 - 财务分析客群场景 mock 数据
MOCK_MDI_CWFXKQ_RESPONSE = {
    "code": "200",
    "msg": "查询成功",
    "data": [
        {
            "index_name": "总资产周转率",
            "index_id": "COCAZ00010856BA1001D_001",
            "COCAZ00010856BA1001D": "2.35",
            "indus_type_name": "制造业",
            "indus_type": "IT001",
            "cust_scale_name": "小型",
            "idx_dt": "2023-12-31"
        },
        {
            "index_name": "总资产周转率",
            "index_id": "COCAZ00010856BA1001D_001",
            "COCAZ00010856BA1001D": "2.78",
            "indus_type_name": "制造业",
            "indus_type": "IT001",
            "cust_scale_name": "大型",
            "idx_dt": "2023-12-31"
        }
    ]
}

# 安鲸接口 - 管会场景 mock 数据
MOCK_GGXX_NCMA_RESPONSE = {
    "code": "0",
    "msg": "查询成功",
    "data": [
        {
            "kpi_id": "NCMA_001",
            "kpi_value": "12500000",
            "org_id": "00001001",
            "org_name": "深圳分行",
            "statis_dt": "2023-12-31",
            "org_lev_cd": "2",
            "area_name": "华南区",
            "rank": "2"
        },
        {
            "kpi_id": "NCMA_001",
            "kpi_value": "15800000",
            "org_id": "00001002",
            "org_name": "上海分行",
            "statis_dt": "2023-12-31",
            "org_lev_cd": "2",
            "area_name": "华东区",
            "rank": "1"
        }
    ]
}

# 安鲸接口 - 统计同业场景 mock 数据
MOCK_GGXX_TJ_TY_RESPONSE = {
    "code": "0",
    "msg": "查询成功",
    "data": [
        {
            "kpi_id": "TJ_KPI_001",
            "kpi_value": "8500000",
            "ORG": "浦发银行",
            "AREA": "华东",
            "PROVINCE": "上海",
            "BRANCH": "上海分行",
            "DATE_DT": "2023-12-31 00:00:00",
            "RANK": "1"
        },
        {
            "kpi_id": "TJ_KPI_001",
            "kpi_value": "7200000",
            "ORG": "浦发银行",
            "AREA": "华南",
            "PROVINCE": "广东",
            "BRANCH": "深圳分行",
            "DATE_DT": "2023-12-31 00:00:00",
            "RANK": "2"
        }
    ]
}

# 安鲸接口 - 机构场景 mock 数据
MOCK_GGXX_JG_RESPONSE = {
    "code": "0",
    "msg": "查询成功",
    "data": [
        {
            "kpi_id": "JG_KPI_001",
            "kpi_value": "5.5",
            "BRANCH": "北京分行",
            "DATE_DT": "2023-12-31 00:00:00"
        },
        {
            "kpi_id": "JG_KPI_001",
            "kpi_value": "6.2",
            "BRANCH": "上海分行",
            "DATE_DT": "2023-12-31 00:00:00"
        }
    ]
}

# 场景到 mock 数据的映射
SCENE_MOCK_DATA_MAP = {
    "cwfx": MOCK_MDI_CWFX_RESPONSE,
    "cwfxkq": MOCK_MDI_CWFXKQ_RESPONSE,
    "ncma": MOCK_GGXX_NCMA_RESPONSE,
    "tj": MOCK_GGXX_TJ_TY_RESPONSE,
    "ty": MOCK_GGXX_TJ_TY_RESPONSE,
    "jg": MOCK_GGXX_JG_RESPONSE
}


def get_mock_response(scene: str, request_type: str):
    """
    获取指定场景的 mock 数据
    
    Args:
        scene: 场景标识
        request_type: 请求类型（mdi/ggxx）
    
    Returns:
        tuple: (mock_data, 200)
    """
    mock_data = SCENE_MOCK_DATA_MAP.get(scene, {
        "code": "200",
        "msg": "查询成功",
        "data": []
    })
    
    return mock_data, 200

