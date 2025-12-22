# -*- coding: utf-8 -*-

import json
from log import logger
from core import normalize_parameters
from response import ResponseCode, ResponseMessage


def run(inputs):
    """
    参数标准化算子入口函数
    
    输入参数：
    - function_params: array, 必填, 函数参数列表
    - scene: string, 必填, 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）
    - emp_id: string, 必填, 员工ID
    - vector_store: json, 可选, 向量检索库连接信息
    - embedding_service: json, 可选, Embedding服务连接信息
    - database: json, 可选, 数据库连接信息
    
    输出参数：
    - normalized_params: array, 标准化后的参数列表
    """
    try:
        # 参数提取
        function_params = inputs.get("function_params") or []
        scene = inputs.get("scene", "")
        emp_id = inputs.get("emp_id", "")
        vector_store = inputs.get("vector_store")
        embedding_service = inputs.get("embedding_service")
        database = inputs.get("database")
        
        # 参数校验
        if not function_params:
            logger.error("参数校验失败：function_params 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：function_params 不能为空",
                "data": {
                    "normalized_params": []
                }
            }
        
        if not scene:
            logger.error("参数校验失败：scene 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：scene 不能为空",
                "data": {
                    "normalized_params": []
                }
            }
        
        if scene not in ["cwfx", "cwfxkq", "tj_ty", "ncma", "jg"]:
            logger.error(f"参数校验失败：scene 值无效: {scene}")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": f"参数校验失败：scene 值无效，必须是 cwfx/cwfxkq/tj_ty/ncma/jg 之一",
                "data": {
                    "normalized_params": []
                }
            }
        
        if not emp_id:
            logger.error("参数校验失败：emp_id 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：emp_id 不能为空",
                "data": {
                    "normalized_params": []
                }
            }
        
        # 打印输入日志
        logger.info(f"parameter_normalizer 输入参数 ===> scene: {scene}, "
                   f"function_params: {len(function_params)} 个, emp_id: {emp_id}")
        
        # 执行参数标准化
        normalized_params = normalize_parameters(
            function_params=function_params,
            scene=scene,
            emp_id=emp_id,
            vector_store=vector_store,
            embedding_service=embedding_service,
            database=database
        )
        
        # 返回成功结果
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "normalized_params": normalized_params
            }
        }
        
    except Exception as e:
        logger.exception("parameter_normalizer 执行异常")
        
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {
                "normalized_params": []
            }
        }


if __name__ == '__main__':
    # 测试用例1：财务分析场景
    demo_input_cwfx = {
        "function_params": [
            {
                "function": "get_index_cwfx",
                "arguments": {
                    "kpi_name": "营业利润,营业收入",
                    "statis_dt": "20231231,20230931",
                    "hy_name": "零售业",
                    "idx_val": "",
                    "orderBy": "",
                    "limit": "",
                    "meter": ""
                }
            }
        ],
        "scene": "cwfx",
        "emp_id": "12056243"
    }
    
    print("=" * 80)
    print("测试用例1：财务分析场景（cwfx）")
    print("=" * 80)
    result1 = run(demo_input_cwfx)
    print(json.dumps(result1, ensure_ascii=False, indent=2))
    
    # 测试用例2：财务客群场景
    demo_input_cwfxkq = {
        "function_params": [
            {
                "function": "get_index_cwfxkq",
                "arguments": {
                    "kpi_name": "资产收益率",
                    "statis_dt": "20231231",
                    "kq_name": "大型企业",
                    "hy_name": "制造业"
                }
            }
        ],
        "scene": "cwfxkq",
        "emp_id": "12056243"
    }
    
    print("\n" + "=" * 80)
    print("测试用例2：财务客群场景（cwfxkq）")
    print("=" * 80)
    result2 = run(demo_input_cwfxkq)
    print(json.dumps(result2, ensure_ascii=False, indent=2))
    
    # 测试用例3：同业场景
    demo_input_tj_ty = {
        "function_params": [
            {
                "function": "get_index_tj_ty",
                "arguments": {
                    "kpi_name": "存贷款规模",
                    "statis_dt": "20231231",
                    "bank_name": "工商银行,建设银行",
                    "branch_name": "上海分行"
                }
            }
        ],
        "scene": "tj_ty",
        "emp_id": "12056243"
    }
    
    print("\n" + "=" * 80)
    print("测试用例3：同业场景（tj_ty）")
    print("=" * 80)
    result3 = run(demo_input_tj_ty)
    print(json.dumps(result3, ensure_ascii=False, indent=2))

