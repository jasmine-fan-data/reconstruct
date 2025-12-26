# -*- coding: utf-8 -*-

import json
from .log import logger
from .core import format_all_results
from .response import ResponseCode, ResponseMessage


def run(inputs):
    """
    结果格式化算子入口函数
    
    输入参数：
    - query_result: array, 必填, index_query_caller算子的输出结果（标准格式）
    
    输出参数：
    - formatted_results: array, 格式化后的结果列表，可直接作为answer_aggregator的candidate_docs
    """
    try:
        # 参数提取
        query_result = inputs.get("query_result", [])
        
        # 参数校验
        if not query_result:
            logger.error("参数校验失败：query_result 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：query_result 不能为空",
                "data": {
                    "formatted_results": []
                }
            }
        
        if not isinstance(query_result, list):
            logger.error("参数校验失败：query_result 必须是数组类型")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：query_result 必须是数组类型",
                "data": {
                    "formatted_results": []
                }
            }
        
        # 打印输入日志
        logger.info(f"result_formatter 输入参数 ===> 数据条数: {len(query_result)}")
        
        # 执行结果格式化
        formatted_results = format_all_results(query_result)
        
        # 返回成功结果
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "formatted_results": formatted_results
            }
        }
        
    except Exception as e:
        logger.exception("result_formatter 执行异常")
        
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {
                "formatted_results": []
            }
        }


if __name__ == '__main__':
    # 测试用例1：单个场景（内部经营指标）
    demo_input_1 = {
        "query_result": [
            {
                "request_type": "mdi",
                "scene": "ncma_index",
                "data": [
                    {
                        "指标名称": "营业收入",
                        "指标代码": "NCMA001",
                        "分行名称": "上海分行",
                        "机构代码": "310001",
                        "客群规模": "大型企业",
                        "指标值": 1000000.00,
                        "单位": "万元",
                        "日期": "2023-12-31"
                    },
                    {
                        "指标名称": "营业利润",
                        "指标代码": "NCMA002",
                        "分行名称": "上海分行",
                        "机构代码": "310001",
                        "客群规模": "大型企业",
                        "指标值": 250000.00,
                        "单位": "万元",
                        "日期": "2023-12-31"
                    },
                    {
                        "指标名称": "营业收入",
                        "指标代码": "NCMA001",
                        "分行名称": "北京分行",
                        "机构代码": "100001",
                        "客群规模": "中小企业",
                        "指标值": 850000.00,
                        "单位": "万元",
                        "日期": "2023-12-31"
                    }
                ]
            }
        ]
    }
    
    print("=" * 80)
    print("测试用例1：单个场景（内部经营指标）")
    print("=" * 80)
    result1 = run(demo_input_1)
    print(json.dumps(result1, ensure_ascii=False, indent=2))
    
    # 测试用例2：多个场景
    demo_input_2 = {
        "query_result": [
            {
                "request_type": "mdi",
                "scene": "cwfx_index",
                "data": [
                    {
                        "指标名称": "资产收益率",
                        "指标代码": "CWFX001",
                        "行业名称": "零售业",
                        "行业代码": "HY001",
                        "客群规模": "大型企业",
                        "地区": "华东",
                        "指标值": 12.5,
                        "单位": "%",
                        "报告期": "2023-12-31"
                    },
                    {
                        "指标名称": "净资产收益率",
                        "指标代码": "CWFX002",
                        "行业名称": "制造业",
                        "行业代码": "HY002",
                        "客群规模": "中型企业",
                        "地区": "华北",
                        "指标值": 15.8,
                        "单位": "%",
                        "报告期": "2023-12-31"
                    }
                ]
            },
            {
                "request_type": "mdi",
                "scene": "jg_index",
                "data": [
                    {
                        "监管指标": "资本充足率",
                        "指标代码": "JG001",
                        "机构名称": "浦发银行",
                        "机构类型": "股份制银行",
                        "指标值": 15.8,
                        "监管要求": 10.5,
                        "单位": "%",
                        "报告期": "2023Q4"
                    },
                    {
                        "监管指标": "流动性覆盖率",
                        "指标代码": "JG002",
                        "机构名称": "浦发银行",
                        "机构类型": "股份制银行",
                        "指标值": 120.5,
                        "监管要求": 100.0,
                        "单位": "%",
                        "报告期": "2023Q4"
                    },
                    {
                        "监管指标": "不良贷款率",
                        "指标代码": "JG003",
                        "机构名称": "浦发银行",
                        "机构类型": "股份制银行",
                        "指标值": 1.25,
                        "监管要求": 3.0,
                        "单位": "%",
                        "报告期": "2023Q4"
                    }
                ]
            }
        ]
    }
    
    print("\n" + "=" * 80)
    print("测试用例2：多个场景")
    print("=" * 80)
    result2 = run(demo_input_2)
    print(json.dumps(result2, ensure_ascii=False, indent=2))
    
    # 测试用例3：包含空数据的场景（应该被跳过）
    demo_input_3 = {
        "query_result": [
            {
                "request_type": "mdi",
                "scene": "ncma_index",
                "data": [
                    {
                        "指标名称": "资产总额",
                        "指标代码": "NCMA003",
                        "分行名称": "深圳分行",
                        "机构代码": "440001",
                        "指标值": 5000000.00,
                        "单位": "万元",
                        "日期": "2023-12-31"
                    }
                ]
            },
            {
                "request_type": "mdi",
                "scene": "cwfxkq_index",
                "data": []  # 空数据，应该被跳过
            },
            {
                "request_type": "mdi",
                "scene": "tj_ty_index",
                "data": [
                    {
                        "同业指标": "同业存款占比",
                        "指标代码": "TY001",
                        "机构名称": "浦发银行",
                        "机构类型": "股份制银行",
                        "客群规模": "全行",
                        "指标值": 25.3,
                        "同业平均": 22.8,
                        "单位": "%",
                        "报告期": "2023Q4"
                    },
                    {
                        "同业指标": "同业资产占比",
                        "指标代码": "TY002",
                        "机构名称": "浦发银行",
                        "机构类型": "股份制银行",
                        "客群规模": "全行",
                        "指标值": 18.7,
                        "同业平均": 20.1,
                        "单位": "%",
                        "报告期": "2023Q4"
                    }
                ]
            }
        ]
    }
    
    print("\n" + "=" * 80)
    print("测试用例3：包含空数据的场景（应该被跳过）")
    print("=" * 80)
    result3 = run(demo_input_3)
    print(json.dumps(result3, ensure_ascii=False, indent=2))
    
    # 测试用例4：错误处理（参数为空）
    demo_input_4 = {
        "query_result": []
    }
    
    print("\n" + "=" * 80)
    print("测试用例4：错误处理（参数为空）")
    print("=" * 80)
    result4 = run(demo_input_4)
    print(json.dumps(result4, ensure_ascii=False, indent=2))
