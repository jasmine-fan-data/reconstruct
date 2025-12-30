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
            "COCAZ00010013BA1001M": "2.35%",
            "idy_name": "通用设备制造业",
            "idy_cd": "HY001",
            "cust_scale_name": "中型",
            "idx_dt": "2024-12-31"
        },
        {
            "idx_name": "流动资产周转率客群均值",
            "idx_cd": "COCAZ00010013BA1001M_001",
            "COCAZ00010013BA1001M": "2.78%",
            "idy_name": "通用设备制造业",
            "idy_cd": "HY001",
            "cust_scale_name": "中型",
            "idx_dt": "2023-12-31"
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
            "COCAZ00010856BA1001D": "2.35",
            "index_id": "COCAZ00010856BA1001D",
            "indus_type_name": "制造业",
            "cust_scale_name": "小型",
            "idx_dt": "2023-12-31"
        },
        {
            "index_name": "总资产周转率",
            "COCAZ00010856BA1001D": "2.78",
            "index_id": "COCAZ00010856BA1001D",
            "indus_type_name": "制造业",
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
            "org_name": "深圳分行",
            "statis_dt": "2023-12-31"
        },
        {
            "kpi_id": "NCMA_001",
            "kpi_value": "15800000",
            "org_name": "上海分行",
            "statis_dt": "2023-12-31"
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
            "DATE_DT": "2023-12-31 00:00:00"
        },
        {
            "kpi_id": "TJ_KPI_001",
            "kpi_value": "7200000",
            "ORG": "浦发银行",
            "DATE_DT": "2023-12-31 00:00:00"
        }
    ]
}

# 安鲸接口 - 监管场景 mock 数据
MOCK_GGXX_JG_RESPONSE = {
    "code": "0",
    "msg": "查询成功",
    "data": [
        {
            "kpi_id": "JG_KPI_001",
            "kpi_value": "5.5",
            "DATE_DT": "2023-12-31 00:00:00"
        },
        {
            "kpi_id": "JG_KPI_001",
            "kpi_value": "6.2",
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

