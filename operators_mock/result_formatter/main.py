# -*- coding: utf-8 -*-

import json
from log import logger
from core import format_result
from response import ResponseCode, ResponseMessage


def run(inputs):
    """
    结果格式化算子入口函数
    
    输入参数：
    - raw_data: array, 必填, 原始数据
    - scene: string, 必填, 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）
    - query: string, 必填, 用户问题
    - graph_type: string, 可选, 图表类型（默认"柱状图"）
    - bi_config: json, 可选, BI配置信息
    - emp_id: string, 可选, 员工ID
    
    输出参数：
    - formatted_result: json, 格式化后的结果
    """
    try:
        # 参数提取
        raw_data = inputs.get("raw_data") or []
        scene = inputs.get("scene", "")
        query = inputs.get("query", "")
        graph_type = inputs.get("graph_type", "柱状图")
        bi_config = inputs.get("bi_config")
        emp_id = inputs.get("emp_id", "")
        
        # 参数校验
        if not raw_data:
            logger.error("参数校验失败：raw_data 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：raw_data 不能为空",
                "data": {
                    "formatted_result": {
                        "table_data": {"headers": [], "rows": []},
                        "summary": {"error": True, "message": "raw_data 不能为空"},
                        "bi_link": ""
                    }
                }
            }
        
        if not scene:
            logger.error("参数校验失败：scene 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：scene 不能为空",
                "data": {
                    "formatted_result": {
                        "table_data": {"headers": [], "rows": []},
                        "summary": {"error": True, "message": "scene 不能为空"},
                        "bi_link": ""
                    }
                }
            }
        
        if scene not in ["cwfx", "cwfxkq", "tj_ty", "ncma", "jg"]:
            logger.error(f"参数校验失败：scene 值无效: {scene}")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": f"参数校验失败：scene 值无效，必须是 cwfx/cwfxkq/tj_ty/ncma/jg 之一",
                "data": {
                    "formatted_result": {
                        "table_data": {"headers": [], "rows": []},
                        "summary": {"error": True, "message": "scene 值无效"},
                        "bi_link": ""
                    }
                }
            }
        
        if not query:
            logger.error("参数校验失败：query 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：query 不能为空",
                "data": {
                    "formatted_result": {
                        "table_data": {"headers": [], "rows": []},
                        "summary": {"error": True, "message": "query 不能为空"},
                        "bi_link": ""
                    }
                }
            }
        
        # 打印输入日志
        logger.info(f"result_formatter 输入参数 ===> scene: {scene}, "
                   f"raw_data: {len(raw_data)} 条, query: {query}, graph_type: {graph_type}")
        
        # 执行结果格式化
        formatted_result = format_result(
            raw_data=raw_data,
            scene=scene,
            query=query,
            graph_type=graph_type,
            bi_config=bi_config,
            emp_id=emp_id
        )
        
        # 返回成功结果
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "formatted_result": formatted_result
            }
        }
        
    except Exception as e:
        logger.exception("result_formatter 执行异常")
        
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {
                "formatted_result": {
                    "table_data": {"headers": [], "rows": []},
                    "summary": {"error": True, "message": str(e)},
                    "bi_link": ""
                }
            }
        }


if __name__ == '__main__':
    # 测试用例1：正常格式化（财务分析场景）
    demo_input_1 = {
        "raw_data": [
            {
                "msg": "success",
                "code": "200",
                "data": [
                    {
                        "idx_name": "营业利润行业均值",
                        "idx_cd": "COCAZ00010013BA1001M_001",
                        "idy_name": "零售业",
                        "idy_cd": "HY001",
                        "idx_dt": "2023-12-31",
                        "COCAZ00010013BA1001M": "1234567.89"
                    },
                    {
                        "idx_name": "营业收入行业均值",
                        "idx_cd": "COCAZ00010013BA1001M_002",
                        "idy_name": "零售业",
                        "idy_cd": "HY001",
                        "idx_dt": "2023-12-31",
                        "COCAZ00010013BA1001M": "9876543.21"
                    }
                ],
                "mdiIdGroup": ["COCAZ00010013BA1001M"]
            }
        ],
        "scene": "cwfx",
        "query": "2023年零售业的营业利润和营业收入怎么样？",
        "graph_type": "柱状图",
        "bi_config": {
            "work_id": "1",
            "host": "https://bi.example.com",
            "auth_url": "https://bi.example.com/api/auth",
            "key": "bi_api_key_xxxx"
        },
        "emp_id": "12056243"
    }
    
    print("=" * 80)
    print("测试用例1：正常格式化（财务分析场景）")
    print("=" * 80)
    result1 = run(demo_input_1)
    print(json.dumps(result1, ensure_ascii=False, indent=2))
    
    # 测试用例2：错误处理（接口返回错误）
    demo_input_2 = {
        "raw_data": [
            {
                "msg": "数据未引入",
                "code": "201",
                "data": []
            }
        ],
        "scene": "cwfx",
        "query": "2024年零售业的营业利润怎么样？"
    }
    
    print("\n" + "=" * 80)
    print("测试用例2：错误处理（接口返回错误）")
    print("=" * 80)
    result2 = run(demo_input_2)
    print(json.dumps(result2, ensure_ascii=False, indent=2))
    
    # 测试用例3：无BI配置
    demo_input_3 = {
        "raw_data": [
            {
                "msg": "success",
                "code": "200",
                "data": [
                    {
                        "idx_name": "资产收益率",
                        "idx_cd": "CWFXKQ_INDEX_001",
                        "kq_name": "大型企业",
                        "kq_cd": "KQ001",
                        "idy_name": "制造业",
                        "idy_cd": "HY002",
                        "idx_dt": "2023-12-31",
                        "CWFXKQ_INDEX": "15.8"
                    }
                ],
                "mdiIdGroup": ["CWFXKQ_INDEX"]
            }
        ],
        "scene": "cwfxkq",
        "query": "2023年大型企业制造业的资产收益率是多少？",
        "graph_type": "折线图"
    }
    
    print("\n" + "=" * 80)
    print("测试用例3：无BI配置")
    print("=" * 80)
    result3 = run(demo_input_3)
    print(json.dumps(result3, ensure_ascii=False, indent=2))


