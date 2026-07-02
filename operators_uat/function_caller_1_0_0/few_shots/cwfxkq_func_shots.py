# -*- coding: utf-8 -*-

__all__ = [
    'cwfxkq_few_shots', 
    'cwfxkq_function_list'
]

few_shots_get_index_cwfxkq = [{
    '上一次回答': '',
    '用户问题': '2023年12月科技推广和应用服务业小型、微型企业的营业收入均值在什么水平？',
    '改写后问题': '2023年12月科技推广和应用服务业小型、微型企业的营业收入均值在什么水平？',
    '参考指标': ['营业收入客群均值'],
    '回答': {
        "function": "get_index_cwfxkq",
        "parameters": {
            "kpi_name": ['营业收入客群均值'],
            "hy_name": ['科技推广和应用服务业'],
            "cust_scale_name": ['小型', '微型'],
            "statis_dt": '20231231',
            "index_value_n": '',
            "orderBy": '',
            "limit": '',
            'meter': '无'
        }
    }
}
]


function_get_index_cwfxkq = {
    "type": "function", 
    "function": {
        "name": "get_index_cwfxkq",
        "description": "查询行业对应客群规模的总资产、总负债、营业收入等均值数据的情况，可以是多个时间多个行业多种客群规模。例如：23年大型的医药制造行业存货周转率行业均值是多少？再如：2023年12月通用设备制造业中型企业的流动资产周转率客群均值、销售毛利率客群均值分别是多少。如果是对比，则需要提取对应的参数做比较。",
        "parameters": {
            "properties": {
                "kpi_name": {
                    "description": "指标名称。例如：['流动资产周转率客群均值','存货周转率客群均值']",
                    "type": "list"
                },
                "hy_name": {
                    "description": "行业名称。例如：['通用设备制造业']",
                    "type": "list"
                },
                "cust_scale_name": {
                    "description": "客群规模名称。如果问题中没有提供则为空。例如1：['中型']，例如2：['小型','微型']，例如3：[]",
                    "type": "list"
                },
                "statis_dt": {
                    "description": "时间表示。格式为YYYYMMDD，例如1：'20231231' 例如2：'20211232,20211231'；如果问题和上下文中没有提供日期，则默认使用去年年末日期。",
                    "type": "string"
                },
                "index_value_n": {
                    "description": "指标值筛选。默认为空。筛选条件如果遇到\"大于(>)\"、\"小于(<)\"、\"大于等于(>=)\"，\"小于等于(<=)\"、\"等于(=)\"时，请使用'&lt;'、'&gt;'、'&gt;='、'&lt;='、'='代替，请不要生成为\">&gt;\"或者\"<&lt;\"。筛选值如果遇到中文、数字、百分号等，请统一按照阿拉伯数字进行生成，比如'20%'生成为'0.2'。例如1：''，例如2：'&lt; 0.4'，例如3：'&gt; 100000000'",
                    "type": "string"
                },
                "orderBy": {
                    "description": "排序条件，默认为空。如：需要查询排名前三的数据，则排序条件默认为降序desc；如：需要查询排名后五的数据，则查询条件默认为升序asc；例如1：''，例如2：'desc'，例如3：'asc'",
                    "type": "string"
                },
                "limit": {
                    "description": "查询结果条数，为空则结果全部显示。如：需要查询排名前三的数据，则查询结果条数为3；如：需要查询排名后五的数据，则查询结果条数为5.例如1：''，例如2：'3'，例如3：'5'",
                    "type": "string"
                }, 
                "meter": {
                    "description": "问题中要求返回的单位单位，默认元。包含元、十元、百元、千元、万元、十万元、百万元、千万元、亿元、十亿元、百亿元、千亿元、万亿元等，如果问题中没有加元需要加上，如请以亿为单位，则输出亿元，若问题中没有要求单位则为无。",
                    "type": "string"
                }
            },
            "required": ["kpi_name", "hy_name", "cust_scale_name", "statis_dt", "index_value_n", "orderBy", "limit", "meter"],
            "type": "object"
        }
    }
}

cwfxkq_few_shots = {
    "get_index_cwfxkq": few_shots_get_index_cwfxkq
}

cwfxkq_function_list = {
    "get_index_cwfxkq": function_get_index_cwfxkq
}

