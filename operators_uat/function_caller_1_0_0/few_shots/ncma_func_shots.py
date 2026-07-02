# -*- coding: utf-8 -*-

__all__ = [
    'ncma_few_shots', 
    'ncma_function_list'
]

few_shots_get_index = {
    '用户问题': '全行（浦发银行）23年营收比上一年增加多少',
    '参考指标': ['人民币零售非卡贷款_营业收入', '营业收入', '私人银行业务_非息收入', '公司投行服务类_利息净收入', '公司投行服务类_营业收入'],
    '回答': {
        'function': 'get_index',
        'parameters': {
            'org_name': ['浦发银行'],
            'statis_dt': '20221231,20231231',
            'kpi_name': ['营业收入'],
            'meter': '无'
        }
    }
}

few_shots_get_top_branch = {
    '用户问题': '23年底合肥分行住房贷款规模最多的5家支行或23年底合肥分行住房贷款规模排名第5的支行',
    '参考指标': ['住房贷款_余额', '贷款_余额'],
    '回答': {
        'function': 'get_top_branch',
        'parameters': {
            'statis_dt': '20231231',
            'kpi_name': ['住房贷款_余额'],
            'desc_no': '5',
            'org_lev_cd': '3',
            'lev2_org_name': ['合肥分行'],
            'meter': '无'
        }
    }
}

few_shots_get_branch = {
    '用户问题': '23年7月商票贴现营收大于一千万的分行有哪些',
    '参考字段': ['商票贴现_营业收入', '银票贴现_营业收入', '商票贴现_利息净收入', '商票贴现_余额', '银票贴现_余额'],
    '回答': {
        'function': 'get_branch',
        'parameters': {
            'kpi_name': ['商票贴现_营业收入'],
            'condition': 'gt;10000000',
            'statis_dt': '20230731',
            'org_lev_cd': '2',
            'meter': '无'
        }
    }
}

few_shots_get_sum_index = {
    '用户问题': '长三角地区（上海分行、杭州分行、宁波分行、南京分行、苏州分行、合肥分行）23年底和24年1月的公司业务营收总计有多少',
    '参考字段': ['营业收入', '公司业务(不含汇兑)_营业收入', '公司负债业务_营业收入', '公司投行服务类_营业收入'],
    '回答': {
        'function': 'get_sum_index',
        'parameters': {
            'org_name': ['上海分行', '杭州分行', '宁波分行', '南京分行', '苏州分行', '合肥分行'],
            'statis_dt': '20231231,20240131',
            'kpi_name': ['公司业务(不含汇兑)_营业收入'],
            'meter': '无'
        }
    }
}

few_shots_get_orgsub_index = {
    '用户问题': '2023年7月，杭州分行各支行（杭州分行下辖机构）的公司存款余额比上月增加多少？',
    '参考字段': ['公司存款_余额', '人民币公司板块直营存款_余额', '公司非结算存款_余额'],
    '回答': {
        "function": "get_orgsub_index",
        "parameters": {
            "orgsub": [{"杭州分行": "1"}],
            "statis_dt": "20230630,20230731",
            "kpi_name": ["公司存款_余额"],
            'meter': '无'
        }
    }
}

few_shots_get_branch_rank = {
    '用户问题': '24年9月底合肥分行存款余额在全行排名',
    '参考指标': ['存款_余额', '人民币零售结算存款_余额', '同业存款_余额'],
    '回答': {
        'function': 'get_branch_rank',
        'parameters': {
            'statis_dt': '20240930',
            'kpi_name': ['存款_余额'],
            'org_lev_cd': '2',
            'lev2_org_name': ['浦发银行'],
            'lev3_org_name': ['合肥分行'],
            'meter': '无'
        }
    }
}

few_shots_get_rate_increase_rank = {
    '用户问题': '与2023年12月底相比，2024年5月底全行存款规模增长率排名前三的是哪些？',
    '参考指标': ['存款_余额'],
    '回答': {
        'function': 'get_rate_increase_rank',
        'parameters': {
            'statis_dt': '20240531,20231231',
            'kpi_name': ['存款_余额'],
            'lev2_org_name': ['浦发银行'],
            'org_lev_cd': '2',
            'desc_no': '3'
        }
    }
}

function_get_index = {
    "type": "function",
    "function": {
        "name": "get_index",
        "description": "查询机构的相关指标，根据输入的机构名称，查询对应机构规定时间内的相关指标数据，例如：2024年1月底及2025年1月底，上海分行和杭州分行的公司存款余额和信用卡营收是多少？如果问的是不同日期或不同机构之间的比较，请识别对应的日期或机构，请查询对应各日期或各机构的指标值",
        "parameters": {
            "properties": {
                "org_name": {
                    "type": "list",
                    "description": "机构名称，如果问题中没有提供，默认浦发银行总行。例如：['上海分行', '杭州分行']"
                },
                "statis_dt": {
                    "type": "string",
                    "description": "时间表示，格式为YYYYMMDD，例如：'20231231，20240131'；如果问题中没有提供，默认上月末。"
                },
                "kpi_name": {
                    "type": "list",
                    "description": "指标名称，如果问题中没有提供，使用上一轮回答的指标。例如：['公司存款余额', '信用卡业务_营业收入']"
                },
                "meter": {
                    "type": "string",
                    "description": "问题中要求返回的单位，默认元，包含元、十元、百元、千元、万元、十万元、百万元、千万元、亿元、十亿元、百亿元、千亿元、万亿元等，如果问题中没有加元需要加上，如请以亿为单位，则输出亿元。若问题中没有要求单位则为无"
                }
            },
            "required": ["org_name", "statis_dt", "kpi_name", "meter"],
            "type": "object"
        }
    }
}

function_get_branch = {
    "type": "function",
    "function": {
        "name": "get_branch",
        "description": "查询符合筛选条件的机构，例如：2023年底、2024年公司存款余额及住房贷款营收大于1000000且利息净收入大于50000的分行有哪些？识别出指标后必须识别出一个最合适的指标筛选条件与其对应（使用,号隔开），不存在指标个数与指标筛选条件不一致的情况",
        "parameters": {
            "properties": {
                "kpi_name": {
                    "type": "list",
                    "description": "指标名称，例如：['公司存款_余额', '住房贷款_营业收入', '住房贷款_利息净收入']"
                },
                "condition": {
                    "type": "string",
                    "description": "指标筛选条件，例如：'gt;1000000,gt;1000000,gt;50000'",
                },
                "statis_dt": {
                    "type": "string",
                    "description": "时间表示，格式为YYYYMMDD，例如：'20231231，20240131'；如果问题中没有提供，默认上月末。"
                },
                "org_lev_cd": {
                    "type": "string",
                    "description": "机构层级，如果问题中没有提供或问题中的不相关（如行业），默认为2.例如问的是排名的机构、分行、行业等设置为2；例如问的是排名的支行，设置为3"
                },
                "meter": {
                    "type": "string",
                    "description": "问题中要求返回的单位，默认元，包含元、十元、百元、千元、万元、十万元、百万元、千万元、亿元、十亿元、百亿元、千亿元、万亿元等，如果问题中没有加元需要加上，如请以亿为单位，则输出亿元。若问题中没有要求单位则为无"
                }
            },
            "required": ["kpi_name", "condition", "statis_dt", "org_lev_cd", "meter"],
            "type": "object"
        }
    }
}

function_get_sum_index = {
    "type": "function",
    "function": {
        "name": "get_sum_index",
        "description": "查询符合筛选条件的机构，例如：2023年底、2024年公司存款余额及住房贷款营收大于1000000且利息净收入大于50000的分行有哪些？识别出指标后必须识别出一个最合适的指标筛选条件与其对应（使用,号隔开），不存在指标个数与指标筛选条件不一致的情况",
        "parameters": {
            "properties": {
                "org_name": {
                    "type": "list",
                    "description": "分行名称，如果问题没有提供，默认浦发银行总行。例如：['上海分行', '南京分行, '杭州分行']"
                },
                "statis_dt": {
                    "type": "string",
                    "description": "时间表示，格式为YYYYMMDD，例如：'20231231，20240131'；如果问题中没有提供，默认上月末。"
                },
                "kpi_name": {
                    "type": "list",
                    "description": "指标名称，例如：['存款_余额']"
                },
                "meter": {
                    "type": "string",
                    "description": "问题中要求返回的单位，默认元，包含元、十元、百元、千元、万元、十万元、百万元、千万元、亿元、十亿元、百亿元、千亿元、万亿元等，如果问题中没有加元需要加上，如请以亿为单位，则输出亿元。若问题中没有要求单位则为无"
                }
            },
            "required": ["org_name", "statis_dt", "kpi_name", "meter"],
            "type": "object"
        }
    }
}

function_get_top_branch = {
    "type": "function",
    "function": {
        "name": "get_top_branch",
        "description": "根据指标查询排名的机构，查询排名前几或排名第几的分行或支行或机构，一般问排名前五的分行支行是哪些，排名第五的分行支行是哪家。例如：2024年5月末商票贴现利息净收入排名前三或第三的分行是什么？例如2：2024年7月底和8月底上海分行集团总资产余额和集团总负债余额排名前二或第二的支行是哪些？例如3：上海分行贷款规模排名第二的支行是哪家",
        "parameters": {
            "properties": {
                "statis_dt": {
                    "type": "string",
                    "description": "时间表示，格式为YYYYMMDD，例如：'20231231，20240131'；如果问题中没有提供，默认上月末。"
                },
                "desc_no": {
                    "type": "string",
                    "description": "排序结果个数，如果问题中没有提供，默认为3，如果问排名前一的为赋值1；如果问排名最差或最低的赋值为-1，以此类比。例如1：'3'。例如2：'2'"
                },
                "kpi_name": {
                    "type": "list",
                    "description": "指标名称，例如1：['商票贴现利息净收入']。例如2：['集团总资产余额','集团总负债余额']"
                },
                "org_lev_cd": {
                    "type": "string",
                    "description": "机构层级，如果问题和上下文没有提供，默认为2。例如问的是排名的机构、分行等设置为2；例如问的是排名的支行，设置为3。例如1：'2'。例如2：'3'"
                },
                "lev2_org_name": {
                    "type": "list",
                    "description": "上级机构名称，默认为浦发银行。例如问的是排名的机构、分行等设置上级机构为浦发银行；例如问的是排名的支行，设置上级机构为对应查询分行的名称。例如1：['浦发银行']。例如2：['上海分行']"
                },
                "meter": {
                    "type": "string",
                    "description": "问题中要求返回的单位，默认元，包含元、十元、百元、千元、万元、十万元、百万元、千万元、亿元、十亿元、百亿元、千亿元、万亿元等，如果问题中没有加元需要加上，如请以亿为单位，则输出亿元。若问题中没有要求单位则为无"
                }
            },
            "required": ["statis_dt", "desc_no", "kpi_name", "org_lev_cd", "lev2_org_name", "meter"],
            "type": "object"
        }
    }
}

function_get_orgsub_index = {
    "type": "function",
    "function": {
        "name": "get_orgsub_index",
        "description": "查询机构下辖或查询机构机器下辖机构/各支行的相关指标（有时也用辖下表示），根据输入的机构名称，查询对应机构下辖或机构及其下辖的相关指标数据（下辖可能用机构、各分行、各支行表示），例如：2023年底上海分行及其下辖机构/各支行的公司存款余额是多少？再如：2023年度上海分行各支行的公司存款余额是多少？如果问的是下辖/各支行不同日期或不同机构之间的比较，请识别对应日期或机构，请查询对应各日期或各机构的指标值，再如：上海分行各支行对公存款余额比上年末增加多少",
        "parameters": {
            "properties": {
                "orgsub": {
                    "type": "list",
                    "description": "1.本机构名称 2.判断问题中询问的是机构下辖（用1表示），还是机构及其下辖（用0表示），默认为1。例如：[{'上海分行', '1'}]"
                },
                "statis_dt": {
                    "type": "string",
                    "description": "时间表示，格式为YYYYMMDD，例如：'20231231，20240131'；如果问题中没有提供，默认上月末。"
                },
                "kpi_name": {
                    "type": "list",
                    "description": "指标名称，如果问题中没有提供，使用上一轮回答的指标。例如：['公司存款_余额','人民币公司结算存款_营业收入']"
                },
                "meter": {
                    "type": "string",
                    "description": "问题中要求返回的单位，默认元，包含元、十元、百元、千元、万元、十万元、百万元、千万元、亿元、十亿元、百亿元、千亿元、万亿元等，如果问题中没有加元需要加上，如请以亿为单位，则输出亿元。若问题中没有要求单位则为无"
                }
            },
            "required": ["org_sub", "statis_dt", "kpi_name", "meter"],
            "type": "object"
        }
    }
}

function_get_branch_rank = {
    "type": "function",
    "function": {
        "name": "get_branch_rank",
        "description": "根据指标值查询机构的排名，查询某分行在全行的排名情况，或某支行在对应分行下的排名情况。例如1：24年9月底合肥分行的存款余额在全行排名。例如2：24年8月底广州东山支行的贷款余额和营业收入在广州分行的排名",
        "parameters": {
            "properties": {
                "statis_dt": {
                    "type": "string",
                    "description": "时间表示，格式为YYYYMMDD，例如：'20231231，20240131'；如果问题中没有提供，默认上月末。"
                },
                "kpi_name": {
                    "type": "list",
                    "description": "指标名称，例如1：['存款余额']。例如2：['贷款余额', '营业收入']"
                },
                "org_lev_cd": {
                    "type": "string",
                    "description": "机构层级，默认为2.如问的是某机构、分行的排名等设置为2；如问的是某支行的排名，设置为3。例如1：'2'。例如2：'3'"
                },
                "lev2_org_name": {
                    "type": "list",
                    "description": "询问排名的机构的所属上级机构，若未体现查询排名的上级机构则默认为['浦发银行']。例如1：['浦发银行']。例如2：['广州分行']"
                },
                "lev3_org_name": {
                    "type": "list",
                    "description": "问题中询问排名的机构，不可为空，如果没获取到就和上级机构名一致。例如1：['合肥分行']。例如2：['广州东山支行']"
                },
                "meter": {
                    "type": "string",
                    "description": "问题中要求返回的单位，默认元，包含元、十元、百元、千元、万元、十万元、百万元、千万元、亿元、十亿元、百亿元、千亿元、万亿元等，如果问题中没有加元需要加上，如请以亿为单位，则输出亿元。若问题中没有要求单位则为无"
                }
            },
            "required": ["statis_dt", "kpi_name", "org_lev_cd", "lev2_org_name", "lev3_org_name", "meter"],
            "type": "object"
        }
    }
}

function_get_rate_increase_rank = {
    "type": "function",
    "function": {
        "name": "get_rate_increase_rank",
        "description": "根据指标增长率查询排名的机构，查询排名前几或排名第几的分行或支行或机构，一般问排名前五的分行支行是哪些，排名第五的分行支行是哪家。例如1：2024年6月底与2023年12月底相比较，全行贷款增长率排名前五的是哪些？例如2：与2023年5月底相比，2024年5月底上海分行商票贴现余额增长率排名前三的有哪些？",
        "parameters": {
            "properties": {
                "statis_dt": {
                    "type": "string",
                    "description": "时间表示，格式为YYYYMMDD，例如：'20231231，20240131'；如果问题中没有提供，默认上月末。"
                },
                "kpi_name": {
                    "type": "list",
                    "description": "指标名称，例如1：['商票贴现_利息净收入']"
                },
                "lev2_org_name": {
                    "type": "list",
                    "description": "上级机构名称，默认为浦发银行。例如问的是排名的机构、分行等设置上级机构为浦发银行；例如问的是排名的支行，设置上级机构为对应查询分行的名称。例如1：['浦发银行']。例如2：['上海分行']"
                },
                "org_lev_cd": {
                    "type": "string",
                    "description": "机构层级，默认为2.如问的是某机构、分行的排名等设置为2；如问的是某支行的排名，设置为3。例如1：'2'。例如2：'3'"
                },
                "desc_no": {
                    "type": "string",
                    "description": "排序结果个数，如果问题中没有提供，默认为3，如果问排名前一的为赋值1；如果问排名最差或最低的赋值为-1，以此类比。例如1：'3'。例如2：'2'"
                }
            },
            "required": ["statis_dt", "kpi_name", "lev2_org_name", "org_lev_cd", "desc_no"],
            "type": "object"
        }
    }
}

ncma_function_list = {
    "get_index": function_get_index,
    "get_branch": function_get_branch,
    "get_sum_index": function_get_sum_index,
    "get_top_branch": function_get_top_branch,
    "get_orgsub_index": function_get_orgsub_index,
    "get_branch_rank": function_get_branch_rank,
    "get_rate_increase_rank": function_get_rate_increase_rank
}

ncma_few_shots = {
    "get_index": few_shots_get_index,
    "get_branch": few_shots_get_branch,
    "get_sum_index": few_shots_get_sum_index,
    "get_top_branch": few_shots_get_top_branch,
    "get_orgsub_index": few_shots_get_orgsub_index,
    "get_branch_rank": few_shots_get_branch_rank,
    "get_rate_increase_rank": few_shots_get_rate_increase_rank
}

