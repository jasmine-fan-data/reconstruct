# -*- coding: utf-8 -*-

__all__ = [
    'jg_few_shots', 
    'jg_function_list'
]

few_shots_get_index_jg = [
    {
        "用户问题": "2024年8月，北京分行的单位存款是多少？",
        "参考指标": ["单位存款", "单位定期存款", "单位结构性存款"],
        "回答": {
            "function": "get_index_jg",
            "parameters": {
                "kpi_name": ["单位存款"],
                "branch_name": ["北京分行"],
                "statis_dt": "20240831"
            }
        }
    },
    {
        "用户问题": "2024年8月，上海分行和杭州分行的个人存款是多少？",
        "参考指标": ["个人存款", "个人定期存款", "个人结构性存款（不含保本理财）"],
        "回答": {
            "function": "get_index_jg",
            "parameters": {
                "kpi_name": ["个人存款"],
                "branch_name": ["上海分行", "杭州分行"],
                "statis_dt": "20240831"
            }
        }
    },
    {
        "用户问题": "2024年8月，深圳分行的营业收入和汇兑净收益是多少？",
        "参考指标": ["营业收入", "汇兑净收益"],
        "回答": {
            "function": "get_index_jg",
            "parameters": {
                "kpi_name": ["营业收入", "汇兑净收益"],
                "branch_name": ["深圳分行"],
                "statis_dt": "20240831"
            }
        }
    },
    {
        "用户问题": "2024年8月，浦发全行的营业收入是多少？",
        "参考指标": ["营业收入"],
        "回答": {
            "function": "get_index_jg",
            "parameters": {
                "kpi_name": ["营业收入"],
                "branch_name": ["浦发境内"],
                "statis_dt": "20240831"
            }
        }
    }
]

function_get_index_jg = {
    "type": "function", 
    "function": {
        "name": "get_index_jg",
        "description": "查询分行监管指标的数据情况",
        "parameters": {
            "properties": {
                "kpi_name": {
                    "description": "指标名称。例如：['单位存款]",
                    "type": "list"
                },
                "branch_name": {
                    "description": "分行名称。如果问题中没有提及则为空。例如1：['苏州分行', '南京分行']。例如2：[]。",
                    "type": "list"
                },
                "statis_dt": {
                    "description": "时间表示。如果问题中没有提及则为空。例如1：'20240930' 例如2：'20240731,20240831'。",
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
            },
            "required": ["kpi_name", "branch_name", "statis_dt", "orderBy", "limit"],
            "type": "object"
        }
    }
}

jg_few_shots = {
    "get_index_jg": few_shots_get_index_jg
}

jg_function_list = {
    "get_index_jg": function_get_index_jg
}

