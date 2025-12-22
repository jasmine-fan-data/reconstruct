# -*- coding: utf-8 -*-

import json
from log import logger
from core import query_with_fallback, handle_error_code
from response import ResponseCode, ResponseMessage, ESFStatusCode


def run(inputs):
    """
    接口查询算子入口函数
    
    输入参数：
    - normalized_params: array, 必填, 标准化后的参数列表
    - scene: string, 必填, 场景标识 (cwfx/cwfxkq/tj_ty/ncma/jg)
    - emp_id: string, 必填, 员工ID
    - esf_config: json, 必填, ESF接口配置
    
    输出参数：
    - raw_data: array, 接口返回的原始数据
    """
    try:
        # 参数提取
        normalized_params = inputs.get("normalized_params") or []
        scene = inputs.get("scene", "")
        emp_id = inputs.get("emp_id", "")
        esf_config = inputs.get("esf_config") or {}
        
        # 参数校验
        if not normalized_params:
            logger.error("参数校验失败：normalized_params 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：normalized_params 不能为空",
                "data": {
                    "raw_data": []
                }
            }
        
        if not scene:
            logger.error("参数校验失败：scene 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：scene 不能为空",
                "data": {
                    "raw_data": []
                }
            }
        
        # 验证 scene 是否合法
        valid_scenes = ["cwfx", "cwfxkq", "tj_ty", "ncma", "jg"]
        if scene not in valid_scenes:
            logger.error(f"参数校验失败：scene 必须是 {valid_scenes} 之一，当前值: {scene}")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": f"参数校验失败：scene 必须是 {valid_scenes} 之一",
                "data": {
                    "raw_data": []
                }
            }
        
        if not emp_id:
            logger.error("参数校验失败：emp_id 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：emp_id 不能为空",
                "data": {
                    "raw_data": []
                }
            }
        
        if not esf_config:
            logger.error("参数校验失败：esf_config 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：esf_config 不能为空",
                "data": {
                    "raw_data": []
                }
            }
        
        # 打印输入日志
        logger.info(f"api_query_operator 输入参数 ===> scene: {scene}, "
                   f"normalized_params: {len(normalized_params)} 个, emp_id: {emp_id}")
        
        # 执行查询（带降级策略）
        raw_data = query_with_fallback(
            normalized_params=normalized_params,
            scene=scene,
            emp_id=emp_id,
            esf_config=esf_config,
            max_retry=3
        )
        
        # 返回成功结果
        logger.info(f"api_query_operator 查询完成，返回 {len(raw_data)} 个结果")
        
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "raw_data": raw_data
            }
        }
        
    except Exception as e:
        logger.exception("api_query_operator 执行异常")
        
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {
                "raw_data": []
            }
        }


if __name__ == '__main__':
    # 测试用例 - 财务分析场景
    demo_input = {
        "normalized_params": [
            {
                "function": "get_index_cwfx",
                "arguments": {
                    "kpi_name": "营业利润行业均值,营业收入行业均值",
                    "kpi_id": "COCAZ00010013BA1001M_001,COCAZ00010013BA1001M_002",
                    "statis_dt": "20231231",
                    "hy_name": "零售业",
                    "hy_id": "HY001",
                    "idx_val": "",
                    "orderBy": "",
                    "limit": "",
                    "meter": "万元",
                    "meter_type": "万元,万元"
                }
            }
        ],
        "scene": "cwfx",
        "emp_id": "12056243",
        "esf_config": {
            "url_esf": "http://esb.spdbbiz.com:7603/services/S120021484",
            "sys_code": "03650004",
            "sys2_code": "05600004",
            "rule_name": "get_mdi_index",
            "token": "mock_token_xxxx"
        }
    }
    
    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))

