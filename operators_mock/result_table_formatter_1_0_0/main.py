# -*- coding: utf-8 -*-

import json
from log import logger
from core import generate_tables
from response import ResponseCode, ResponseMessage


def run(inputs):
    """
    结果格式化算子入口函数
    
    输入参数：
    - query_result: array, 必填, index_query_caller算子的输出结果（标准格式）
    - output_format: string, 必填, 输出格式，支持 "markdown" 或 "html"
    
    输出参数：
    - formatted_output: 包含各场景表格内容的结构化结果
    - raw_output: 各场景数据的原始文本拼接，可直接传给下游算子用于LLM生成
    """
    try:
        # 参数提取
        query_result = inputs.get("query_result", [])
        output_format = inputs.get("output_format", "markdown")
        
        # 参数校验
        if not isinstance(query_result, list):
            logger.error("参数校验失败：query_result 必须是数组类型")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：query_result 必须是数组类型",
                "data": {}
            }
        
        if output_format not in ("markdown", "html"):
            logger.error("参数校验失败：output_format 必须是 'markdown' 或 'html'")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：output_format 必须是 'markdown' 或 'html'",
                "data": {}
            }
        
        # 打印输入日志
        logger.info(f"result_formatter 输入参数 ===> 数据场景数: {len(query_result)}, 输出格式: {output_format}")
        
        # 执行结果格式化
        result = generate_tables(query_result, output_format)
        
        # 返回成功结果
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": result
        }
        
    except Exception as e:
        logger.exception("result_formatter 执行异常")
        
        # 异常时返回错误信息
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {
                "formatted_output": {
                    "tables": [],
                    "format": inputs.get("output_format", "markdown")
                },
                "raw_output": ""
            }
        }


if __name__ == '__main__':
    # 测试用例1：单个场景（内部经营指标 - ncma_index）
    demo_input_1 = {
        "query_result": [
            {
                "request_type": "mdi",
                "scene": "ncma_index",
                "data": "[{\"kpi_id\":\"营业收入\",\"org_name\":\"上海分行\",\"org_id\":\"310001\",\"area_name\":\"华东\",\"kpi_value\":1000000.0,\"statis_dt\":\"2023-12-31\",\"rank\":1},{\"kpi_id\":\"营业利润\",\"org_name\":\"上海分行\",\"org_id\":\"310001\",\"area_name\":\"华东\",\"kpi_value\":250000.0,\"statis_dt\":\"2023-12-31\",\"rank\":1},{\"kpi_id\":\"营业收入\",\"org_name\":\"北京分行\",\"org_id\":\"100001\",\"area_name\":\"华北\",\"kpi_value\":850000.0,\"statis_dt\":\"2023-12-31\",\"rank\":2}]"
            }
        ],
        "output_format": "markdown"
    }
    
    print("=" * 80)
    print("测试用例1：单个场景（Markdown格式）")
    print("=" * 80)
    result1 = run(demo_input_1)
    print(json.dumps(result1, ensure_ascii=False, indent=2))
    print("\n--- raw_output 内容 ---")
    print(result1["data"]["raw_output"])
    
    # 测试用例2：多个场景（cwfx_index 和 jg_index），HTML格式
    demo_input_2 = {
        "query_result": [
            {
                "request_type": "mdi",
                "scene": "cwfx_index",
                "data": "[{\"idx_name\":\"资产收益率\",\"idx_cd\":\"CWFX001\",\"idy_name\":\"零售业\",\"idy_cd\":\"HY001\",\"COCAZ00010013BA1001M\":12.5,\"idx_dt\":\"2023-12-31\",\"RANK\":1},{\"idx_name\":\"净资产收益率\",\"idx_cd\":\"CWFX002\",\"idy_name\":\"制造业\",\"idy_cd\":\"HY002\",\"COCAZ00010013BA1001M\":15.8,\"idx_dt\":\"2023-12-31\",\"RANK\":2}]"
            },
            {
                "request_type": "mdi",
                "scene": "jg_index",
                "data": "[{\"BRANCH\":\"浦发银行\",\"DATE_DT\":\"2023-12-31\",\"kpi_id\":\"资本充足率\",\"kpi_value\":0.00158},{\"BRANCH\":\"浦发银行\",\"DATE_DT\":\"2023-12-31\",\"kpi_id\":\"流动性覆盖率\",\"kpi_value\":0.01205}]"
            }
        ],
        "output_format": "html"
    }
    
    print("\n" + "=" * 80)
    print("测试用例2：多个场景（HTML格式）")
    print("=" * 80)
    result2 = run(demo_input_2)
    print(json.dumps(result2, ensure_ascii=False, indent=2))
    print("\n--- raw_output 内容 ---")
    print(result2["data"]["raw_output"])
    
    # 测试用例3：空数据
    demo_input_3 = {
        "query_result": [],
        "output_format": "markdown"
    }
    
    print("\n" + "=" * 80)
    print("测试用例3：空数据")
    print("=" * 80)
    result3 = run(demo_input_3)
    print(json.dumps(result3, ensure_ascii=False, indent=2))
