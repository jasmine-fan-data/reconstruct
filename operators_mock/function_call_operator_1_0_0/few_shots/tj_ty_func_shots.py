# -*- coding: utf-8 -*-

__all__= [
    "tj_ty_few_shots",
    "tj_ty_function_list"
]

few_shots_get_index_tj_ty = [
    {
        '用户问题': '2024年8余额，中信银行、光大银行的武汉分行个人贷款市场占有率是多少，以及个人贷款市场占有率比月初、个人贷款市场占有率比年初的数据。',
        '参考指标': ['对标同业隔行个人贷款规模市占率', '对标同业各行个人贷款规模市占率比上月', '对标同业各行个人贷款规模市占率比上年'],
        '回答': {
            "function": "get_index_tj_ty",
            "parameters": {
                "kpi_name": ["对标同业隔行个人贷款规模市占率", "对标同业各行个人贷款规模市占率比上月", "对标同业各行个人贷款规模市占率比上年"],
                "org_name": ["中信银行", "光大银行"],
                "area_name": [],
                "province_name": [],
                "branch_name": ["武汉分行"],
                "statis_dt": "20240831",
                "orderBy": "",
                "limit": ""
            }
        }
    }, 
    {
        '用户问题': '2024年7月，中信银行在东北地区的本年新开对公客户的排名是多少',
        '参考指标': ['对标同业各行本年新开对公客户'],
        '回答': {
            "function": "get_index_tj_ty",
            "parameters": {
                "kpi_name": ["对标同业各行本年新开对公客户"],
                "org_name": [],
                "area_name": ["东北地区"],
                "province_name": [],
                "branch_name": [],
                "statis_dt": "20240731",
                "orderBy": "",
                "limit": ""
            }
        }
    }
]

function_get_index_tj_ty = {
    "type": "function",
    "function": {
        "name": "get_index_tj_ty",
        "description": "查询浦发银行、招商银行、兴业银行、中信银行或光大银行在各地区、各省份或直辖市、各分行的存款、贷款、不良贷款余额指标的数据情况，比上年、比上月情况或个省份、各分行占比情况，样例如：2024年9月底浦发银行、招商银行在上海对标同业各行单位存款规模市占率比上年增加多少？",
        "parameters": {
            "properties": {
                "kpi_name": {
                    "type": "list",
                    "description": "指标名称。例如：['对标同业各行单位存款规模市占率比上年']",
                },
                "org_name": {
                    "type": "list",
                    "description": "银行名称。如果问题中没有提及则为空。如果是问某银行在五大行中排名第几，或者排名前几的银行是哪些，则为空。例如1：['浦发银行', '招商银行']，例如2：[]",
                },
                "area_name": {
                    "type": "list",
                    "description": "区域名称。可选区域：长三角地区、东北地区、环渤海地区、西部地区、中部地区、珠三角及海西地区、非沪长三角地区。如果问题中没有提及则为空。例如1：['长三角地区','珠三角及海西地区']，例如2：[]",
                },
                "province_name": {
                    "type": "list",
                    "description": "省份或直辖市名称。如果问题中没有提及则为空。例如1：['上海市', '江苏省']，例如2：[]",
                },
                "branch_name": {
                    "type": "list",
                    "description": "分行名称。如果问题中没有提及则为空。例如1：['苏州分行', '南京分行']，例如2：[]",
                },
                "statis_dt": {
                    "type": "string",
                    "description": "时间表示，如果问题中没有提及则为空。例如1：'20240930'。例如2：'20240731,20240831'",
                },
                "orderBy": {
                    "type": "string",
                    "description": "排序条件，默认为空。如：需要查询排名前三的数据，则排序条件默认为降序desc；如：需要查询排名后五的数据，则查询条件默认为升序asc；例如1：''，例如2：'desc'，例如3：'asc'",
                },
                "limit": {
                    "type": "string",
                    "description": "查询结果条数，为空则结果全部显示。如：需要查询排名前三的数据，则查询结果条数为3；如：需要查询排名后五的数据，则查询结果条数为5.例如1：''，例如2：'3'，例如3：'5'",
                },
            },
            "required": ["kpi_name", "org_name", "area_name", "province_name", "branch_name", "statis_dt", "orderBy", "limit"],
            "type": "object"
        }
    }
}

tj_ty_few_shots = {
    "get_index_tj_ty": few_shots_get_index_tj_ty
}

tj_ty_function_list = {
    "get_index_tj_ty": function_get_index_tj_ty
}

