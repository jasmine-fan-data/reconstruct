from enum import Enum


class MockDataConfig:
    def __init__(self):
        self._data = {
            "peer_metric_list": [
                "对标同业各行单位存款余额（亿元）",
                "对标同业各行单位存款规模市占率",
                "全行同业各行单位存款余额较上月增量"
            ],
            "peer_bank_list": [
                "浦发银行", "招商银行", "光大银行", "兴业银行", "中信银行"
            ],
            "bankwide": [
                "全行"
            ],
            "region_list": [
                "长三角地区", "上海市", "上海分行"
            ],
            "industry_metric_list": [
                "总资产行业均值", "总负债行业均值", "营业收入行业均值"
            ],
            "industry_list": [
                "稻谷种植", "小麦种植", "玉米种植"
            ],
            "customer_segment_metric_list": [
                "流动资产周转率客群均值", "应付账款周转率客群均值", "存货周转率客群均值"
            ],
            "customer_segment_size_type_list": [
                "大型客户", "中型客户", "小型客户", "微型客户"
            ],
            "internal_operation_metric_list": [
                "经济增加值", "营业收入", "AUM", "贷款_余额"
            ],
            "org_list": [
                "合肥分行", "南京分行", "深圳分行"
            ],
            "five_major_tracks_metric_list": [
                "政采e贷_余额", "数字普惠贷款_余额", "财资金融赛道_资产减值损失"
            ],
            "supervision_operation_metric_list": [
                "发行单位大额存单", "单位存款", "单位定期存款"
            ]
        }

    @property
    def data(self):
        """只读访问数据（返回拷贝）"""
        return self._data.copy()


_MOCK_DATA = MockDataConfig()


class DataListType(Enum):
    """数据列表类型枚举定义"""
    PEER_METRIC_LIST = "peer_metric_list"
    PEER_BANK_LIST = "peer_bank_list"
    BANKWIDE = "bankwide"
    REGION_LIST = "region_list"
    INDUSTRY_METRIC_LIST = "industry_metric_list"
    INDUSTRY_LIST = "industry_list"
    CUSTOMER_SEGMENT_METRIC_LIST = "customer_segment_metric_list"
    CUSTOMER_SEGMENT_SIZE_TYPE_LIST = "customer_segment_size_type_list"
    INTERNAL_OPERATION_METRIC_LIST = "internal_operation_metric_list"
    ORG_LIST = "org_list"
    FIVE_MAJOR_TRACKS_METRIC_LIST = "five_major_tracks_metric_list"
    SUPERVISION_OPERATION_METRIC_LIST = "supervision_operation_metric_list"

    @property
    def default_data(self):
        return _MOCK_DATA.data.get(self.value, [])


SQL_MAP = {
    DataListType.PEER_METRIC_LIST.value: """SELECT t1.content
    FROM index_list t1
        JOIN index_list t2 ON t1.pid = t2.id
        JOIN index_list t3 ON t2.pid = t3.id
    WHERE
        t3.content = '同业指标'
        AND t2.content = '指标';""",
    DataListType.PEER_BANK_LIST.value: """SELECT t1.content
    FROM index_list t1
        JOIN index_list t2 ON t1.pid = t2.id
        JOIN index_list t3 ON t2.pid = t3.id
    WHERE
        t3.content = '同业指标'
        AND t2.content = '同业';""",
    DataListType.BANKWIDE.value: ["全行"],
    DataListType.REGION_LIST.value: """SELECT t2.content
    FROM index_list t1
        JOIN index_list t2 ON t2.pid = t1.id
    WHERE t1.content IN ('区域', '省份', '分行');""",
    DataListType.INDUSTRY_METRIC_LIST.value: """SELECT t3.content
    FROM index_list t1
        JOIN index_list t2 ON t2.pid = t1.id
        JOIN index_list t3 ON t3.pid = t2.id
    WHERE t1.content = '财报标准值'
        AND t2.content = '上市公司指标';""",
    DataListType.INDUSTRY_LIST.value: """SELECT t3.content
    FROM index_list t1
        JOIN index_list t2 ON t2.pid = t1.id
        JOIN index_list t3 ON t3.pid = t2.id
    WHERE t1.content = '财报标准值'
        AND t2.content = '行业';""",
    DataListType.CUSTOMER_SEGMENT_METRIC_LIST.value: """SELECT t3.content
    FROM index_list t1
        JOIN index_list t2 ON t2.pid = t1.id
        JOIN index_list t3 ON t3.pid = t2.id
    WHERE t1.content = '财报标准值'
        AND t2.content = '行内客户指标';""",
    DataListType.CUSTOMER_SEGMENT_SIZE_TYPE_LIST.value: """SELECT t3.content
    FROM index_list t1
        JOIN index_list t2 ON t2.pid = t1.id
        JOIN index_list t3 ON t3.pid = t2.id
    WHERE t1.content = '财报标准值'
        AND t2.content = '客群';""",
    DataListType.INTERNAL_OPERATION_METRIC_LIST.value: """SELECT t3.content
    FROM index_list t1
        JOIN index_list t2 ON t2.pid = t1.id
        JOIN index_list t3 ON t3.pid = t2.id
    WHERE t1.content = '经营指标'
        AND t2.content IN ('损益', '规模');""",
    DataListType.ORG_LIST.value: """SELECT t2.content
    FROM index_list t1
        JOIN index_list t2 ON t2.pid = t1.id
    WHERE t1.content = '分行';""",
    DataListType.FIVE_MAJOR_TRACKS_METRIC_LIST.value: """SELECT t3.content
    FROM index_list t1
        JOIN index_list t2 ON t2.pid = t1.id
        JOIN index_list t3 ON t3.pid = t2.id
    WHERE t1.content = '五大赛道';""",
    DataListType.SUPERVISION_OPERATION_METRIC_LIST.value: """SELECT t3.content
    FROM index_list t1
        JOIN index_list t2 ON t2.pid = t1.id
        JOIN index_list t3 ON t3.pid = t2.id
    WHERE t1.content = '监管指标'
        AND t2.content = '指标';""",
}
