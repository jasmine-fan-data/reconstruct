# -*- coding: utf-8 -*-

__all__ = [
    'cwfx_few_shots', 
    'cwfx_function_list'
]

few_shots_get_index_cwfx = [{
    '用户问题': '2023年12月总资产增长率行业均值小于0.2的行业是哪些？',
    '参考指标': ['总资产增长率行业均值'],
    '回答': {
        "function": "get_index_cwfx",
        "parameters": {
            "kpi_name": ['总资产增长率行业均值'],
            "hy_name": [],
            "statis_dt": '20231231',
            "idx_val": '&lt; 0.2',
            "orderBy": '',
            "limit": '',
            'meter': '无'
        }
    }
}
]


function_get_index_cwfx = {
    "type": "function", 
    "function": {
        "name": "get_index_cwfx",
        "description": "查询某几个时间段某几个行业的总资产、总负债、营业收入等行业均值的数据情况。如果是多个行业、多个指标、多个时间的对比，则需要提取多个参数出来作比较。例如：2023年5月和6月林业和畜牧业的总负债行业均值、净利润行业均值分别是多少？",
        "parameters": {
            "properties": {
                "kpi_name": {
                    "description": "指标名称。例如：['总负债行业均值','净利润行业均值']",
                    "type": "list"
                },
                "hy_name": {
                    "description": "行业名称。例如：['林业','畜牧业']",
                    "type": "list"
                },
                "statis_dt": {
                    "description": "时间表示。格式为YYYYMMDD，例如1：'20231231' 例如2：'20211232,20211231'；如果问题和上下文中没有提供日期，则默认使用去年年末日期。",
                    "type": "string"
                },
                "idx_val": {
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
            "required": ["kpi_name", "hy_name", "statis_dt", "idx_val", "orderBy", "limit", "meter"],
            "type": "object"
        }
    }
}

cwfx_few_shots = {
    "get_index_cwfx": few_shots_get_index_cwfx
}

cwfx_function_list = {
    "get_index_cwfx": function_get_index_cwfx
}

