# -*- coding: utf-8 -*-
import json
from typing import Dict, Any
from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import parse_image
from utils import file_to_base64


def run(inputs: Dict[str, Any]):
    """
    图片解析算子对外统一入口（移除参数校验）
    :param inputs: 输入参数字典
    :return: 标准响应结构
    """
    resp = ResMsg()
    try:
        # 1. 直接提取参数（移除校验步骤）
        image_data = inputs.get("image_data")
        parse_type = inputs.get("parse_type", [{"parsetype": "text_extract"}])
        input_format = inputs.get("input_format")
        llm_service = inputs.get("llm_service")
        storage_service = inputs.get("storage_service", {})

        # 2. 执行解析
        parse_result = parse_image(
            image_data=image_data,
            parse_type=parse_type,
            input_format=input_format,
            llm_service=llm_service,
            storage_service=storage_service
        )

        # 3. 组装响应
        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data=parse_result
        )
        return resp.data

    except Exception:
        logger.exception("图片解析算子执行异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={}
        )
        return resp.data


if __name__ == "__main__":
    # qwen25-vl
    types = ['base64','url','storage']
    # 三个测试用例在用type切换即可
    type = types[1]
    if type == "base64":
        # 测试用例1：Base64输入（本地图片转换）
        base64_data = file_to_base64('img.png', with_prefix=True)
    elif type == "url":
        # 测试用例2：URL输入
        base64_data = "https://sf-maas-uat-prod.oss-cn-shanghai.aliyuncs.com/dog.png"
    else:
        # 测试用例3：对象存储输入（image_data可填任意值，实际用storage_service中的配置）
        base64_data = "placeholder"

    demo_input = {
        "image_data": base64_data,
        "parse_type": [
            {"parsetype": "general_summary"},
            {"parsetype": "text_extract"},
            {"parsetype": "table_extract"}
        ],
        "input_format": type,  # 可选：base64/url/storage
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen2.5-VL-32B-Instruct"
        },
        "storage_service": {
            "endpoint": "https://172.18.132.71:9000",
            "access_key": "minioadmin",
            "secret_key": "transwarp123",
            "bucket_name": "znwd",
            "image_path": "images/img_20260318_132806_e5285d1e.png",
            "secure": False
        }
    }
    # 执行测试
    result = run(demo_input)
    logger.info("\n📊 解析结果：")
    logger.info(json.dumps(result, ensure_ascii=False, indent=2))