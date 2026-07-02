# -*- coding: utf-8 -*-
import base64
import json
from typing import Dict, Any, List

from log import logger
from response import ResponseCode, ResponseMessage

from core import _handle_knowledge_stats, _handle_list_knowledge


def run(inputs: Dict[str, Any]):
    try:
        # 参数提取
        states_args = inputs.get("states_args", {})
        category_args = inputs.get("category_args", {})
        fn_name = inputs.get("fn_name") or []
        brand_prefix = states_args['brand_prefix']
        goldendb_config = inputs.get("goldendb_config", {})

        # 参数校验
        if not fn_name or not goldendb_config:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {}
            }

        if fn_name == "list_knowledge_by_category" and not category_args:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {}
            }

        # 统一加载品牌前缀（一次性，支持空值）
        try:
            # 支持空前缀
            if brand_prefix is None:
                brand_prefix = ""
        except Exception as e:
            print(e)
            brand_prefix = ""

        # 资产统计及文档列举
        result = {}
        if fn_name == "get_knowledge_stats":
            result = _handle_knowledge_stats(states_args, category_args, brand_prefix, goldendb_config)
            logger.info("【执行完成】 知识统计成功")

        elif fn_name == "list_knowledge_by_category":
            result = _handle_list_knowledge(states_args, category_args,brand_prefix, goldendb_config)
            if not result.get("success"):
                last_error = result.get("error", "处理失败")
                logger.warning(f"【执行失败】 {last_error}")

            logger.info("【执行完成】 知识列举成功")

        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": result
        }

    except Exception:
        logger.exception("doc_metadata_searcher run() 内发生业务异常")

        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": ResponseMessage.BUSINESS_FAIL,
            "data": {}
        }




if __name__ == "__main__":
    #  测试 知识列举
    demo_input = {
        "states_args": {
            "brand_prefix": "数智普惠",  # 知识专栏
            "department": "总行普惠金融部",  # 所属部门
            "start_time": "2025-01-01",
            "end_time": "2025-12-31",
            "file_type": ".docx",
            "knowledge_base_id": "66da7a5d-8151-4b31-ac1c-d824f7197d40"
        },
        "category_args": {
            "category": "行业",  # 支持：制度、行业、案例、产品、流程
            "limit": 3
        },
        "fn_name": "list_knowledge_by_category",
        "goldendb_config": {
            "host": "21.36.14.105",
            "port": 8888,
            "database": "applet_backend",
            "user": "kep",
            "password": "S2VwJTQzMjE=",
            "password_is_base64": True
        }
    }

    # 测试 知识统计
    # demo_input = {
    #     "fn_name": "get_knowledge_stats",
    #     "states_args": {
    #         "brand_prefix": "数智普惠",
    #         "department": "总行普惠金融部",
    #         "start_time": "2025-01-01",
    #         "end_time": "2025-12-31",
    #         "file_type": ".docx",
    #         "knowledge_base_id": "66da7a5d-8151-4b31-ac1c-d824f7197d40"
    #     },
    #     "category_args": {},
    #     "goldendb_config": {
    #         "host": "21.36.14.105",
    #         "port": 8888,
    #         "database": "applet_backend",
    #         "user": "kep",
    #         "password": "S2VwJTQzMjE=",
    #         "password_is_base64": True
    #     }
    # }

    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))
