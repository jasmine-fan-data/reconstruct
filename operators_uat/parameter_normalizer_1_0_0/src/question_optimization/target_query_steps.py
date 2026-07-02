from enum import Enum

from .data_list_types import DataListType


class Steps(Enum):
    """查询流程步骤定义"""
    # 选择同业指标
    STEP_1 = {
        "step_id": 1,
        "guide_content": "请选择您想查询的指标",
        "data_list_type": DataListType.PEER_METRIC_LIST,
        "data_list_name": "自定义指标",
        "recommendation_list": ["对标同业各行单位存款余额（亿元）", "全行同业各行单位存款余额较上月增量"],
        "param_name": "peer_metric",
        "get_dynamic_data_list": False
    }
    STEP_2 = {
        "step_id": 2,
        "guide_content": "请选择您想查询的银行",
        "data_list_type": DataListType.PEER_BANK_LIST,
        "data_list_name": "自定义机构",
        "recommendation_list": ["浦发银行", "招商银行"],
        "param_name": "peer_bank",
        "get_dynamic_data_list": False
    }
    STEP_3 = {
        "step_id": 3,
        "guide_content": "请选择您想查询的机构",
        "data_list_type": DataListType.REGION_LIST,
        "data_list_name": "自定义地区",
        "recommendation_list": ["长三角地区", "上海分行"],
        "param_name": "region",
        "get_dynamic_data_list": True
    }
    STEP_4 = {
        "step_id": 4,
        "guide_content": "请选择您想查询的指标",
        "data_list_type": DataListType.INDUSTRY_METRIC_LIST,
        "data_list_name": "自定义指标",
        "recommendation_list": ["净利润行业均值（上市公司）", "营业收入行业均值（上市公司）"],
        "param_name": "industry_metric",
        "get_dynamic_data_list": False
    }
    STEP_5 = {
        "step_id": 5,
        "guide_content": "请选择您想查询的行业",
        "data_list_type": DataListType.INDUSTRY_LIST,
        "data_list_name": "自定义行业",
        "recommendation_list": ["互联网零售", "应用软件开发"],
        "param_name": "industry",
        "get_dynamic_data_list": False
    }
    STEP_6 = {
        "step_id": 6,
        "guide_content": "请选择您想查询的指标",
        "data_list_type": DataListType.CUSTOMER_SEGMENT_METRIC_LIST,
        "data_list_name": "自定义指标",
        "recommendation_list": ["总资产客群均值（行内客户）", "净利润客群均值（行内客户）"],
        "param_name": "customer_segment_metric",
        "get_dynamic_data_list": False
    }
    STEP_7 = {
        "step_id": 7,
        "guide_content": "请选择您想查询的客群规模类型",
        "data_list_type": DataListType.CUSTOMER_SEGMENT_SIZE_TYPE_LIST,
        "data_list_name": "自定义客群规模类型",
        "recommendation_list": ["大型客户", "小型客户"],
        "param_name": "customer_segment_size_type",
        "get_dynamic_data_list": False
    }
    STEP_8 = {
        "step_id": 8,
        "guide_content": "请选择您想查询的指标",
        "data_list_type": DataListType.INTERNAL_OPERATION_METRIC_LIST,
        "data_list_name": "自定义指标",
        "recommendation_list": ["营业收入", "存款_余额"],
        "param_name": "internal_operation_metric",
        "get_dynamic_data_list": False
    }
    STEP_9 = {
        "step_id": 9,
        "guide_content": "请选择您想查询的机构",
        "data_list_type": DataListType.ORG_LIST,
        "data_list_name": "自定义机构",
        "recommendation_list": ["全行", "南京分行"],
        "param_name": "org_name",
        "get_dynamic_data_list": False
    }
    STEP_10 = {
        "step_id": 10,
        "guide_content": "请选择您想查询的指标",
        "data_list_type": DataListType.FIVE_MAJOR_TRACKS_METRIC_LIST,
        "data_list_name": "自定义指标",
        "recommendation_list": ["普惠两增贷款_余额", "数字普惠贷款_余额"],
        "param_name": "five_major_tracks_metric",
        "get_dynamic_data_list": False
    }
    STEP_11 = {
        "step_id": 11,
        "guide_content": "请选择您想查询的指标",
        "data_list_type": DataListType.SUPERVISION_OPERATION_METRIC_LIST,
        "data_list_name": "自定义指标",
        "recommendation_list": ["发行单位大额存单", "单位存款"],
        "param_name": "supervision_operation_metric",
        "get_dynamic_data_list": False
    }
    STEP_12 = {
        "step_id": 12,
        "guide_content": "请选择您想查询的行业",
        "data_list_type": DataListType.INDUSTRY_LIST,
        "data_list_name": "自定义行业",
        "recommendation_list": ["住宿业", "应用软件开发"],
        "param_name": "industry",
        "get_dynamic_data_list": False
    }

