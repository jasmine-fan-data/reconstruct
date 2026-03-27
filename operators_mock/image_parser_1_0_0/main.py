# -*- coding: utf-8 -*-
import json
from typing import Dict, Any, Tuple, Optional
from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from core import parse_image
from utils import file_to_base64

# 允许的输入格式
_ALLOWED_INPUT_FORMATS = {"url", "base64", "storage"}
# 允许的解析类型
_ALLOWED_PARSE_TYPES = {"general_summary", "text_extract", "table_extract"}


def _validate(inputs: dict) -> Tuple[Optional[dict], Optional[str]]:
    """统一校验入口参数，并返回归一化后的结果。

    Args:
        inputs: 算子输入参数

    Returns:
        (validated_data, error): 校验通过返回归一化后的数据和None，否则返回None和错误信息
    """
    # 1. 校验 image_data 参数
    image_data_raw = inputs.get("image_data")
    if not isinstance(image_data_raw, str):
        return None, "image_data 必须为字符串"

    image_data = image_data_raw.strip()
    if not image_data:
        return None, "image_data 不能为空"

    # 2. 校验 parse_type 参数（可选）
    parse_type_raw = inputs.get("parse_type", [{"parsetype": "text_extract"}])
    if not isinstance(parse_type_raw, list):
        return None, "parse_type 必须为数组"

    if not parse_type_raw:
        return None, "parse_type 不能为空数组"

    parse_type = []
    for index, item in enumerate(parse_type_raw):
        if not isinstance(item, dict):
            return None, f"parse_type[{index}] 必须为对象"

        parsetype = item.get("parsetype")
        if parsetype is None:
            return None, f"parse_type[{index}] 需包含 parsetype 字段"

        if parsetype not in _ALLOWED_PARSE_TYPES:
            return None, f"parse_type[{index}].parsetype 必须为 general_summary/text_extract/table_extract 之一"

        parse_type.append({"parsetype": parsetype})

    # 3. 校验 input_format 参数
    input_format_raw = inputs.get("input_format")
    if not isinstance(input_format_raw, str):
        return None, "input_format 必须为字符串"

    input_format = input_format_raw.strip()
    if not input_format or input_format not in _ALLOWED_INPUT_FORMATS:
        return None, "input_format 必须为 url/base64/storage 之一"

    # 4. 校验 llm_service 参数
    llm_service_raw = inputs.get("llm_service")
    if not isinstance(llm_service_raw, dict):
        return None, "llm_service 必须为对象"

    base_url = llm_service_raw.get("base_url")
    api_key = llm_service_raw.get("api_key")
    model_name = llm_service_raw.get("model_name")

    if not isinstance(base_url, str) or not base_url.strip():
        return None, "llm_service.base_url 必须为非空字符串"

    if not isinstance(api_key, str) or not api_key.strip():
        return None, "llm_service.api_key 必须为非空字符串"

    if not isinstance(model_name, str) or not model_name.strip():
        return None, "llm_service.model_name 必须为非空字符串"

    llm_service = dict(llm_service_raw)
    llm_service["base_url"] = base_url.strip()
    llm_service["api_key"] = api_key.strip()
    llm_service["model_name"] = model_name.strip()

    # 5. 校验 storage_service 参数（当 input_format=storage 时必填）
    storage_service_raw = inputs.get("storage_service", {})

    if input_format == "storage":
        if not isinstance(storage_service_raw, dict):
            return None, "当 input_format 为 storage 时，storage_service 必须为对象"

        endpoint = storage_service_raw.get("endpoint")
        access_key = storage_service_raw.get("access_key")
        secret_key = storage_service_raw.get("secret_key")
        bucket_name = storage_service_raw.get("bucket_name")
        image_path = storage_service_raw.get("image_path")
        secure = storage_service_raw.get("secure", True)

        if not isinstance(endpoint, str) or not endpoint.strip():
            return None, "storage_service.endpoint 必须为非空字符串"

        if not isinstance(access_key, str) or not access_key.strip():
            return None, "storage_service.access_key 必须为非空字符串"

        if not isinstance(secret_key, str) or not secret_key.strip():
            return None, "storage_service.secret_key 必须为非空字符串"

        if not isinstance(bucket_name, str) or not bucket_name.strip():
            return None, "storage_service.bucket_name 必须为非空字符串"

        if not isinstance(image_path, str) or not image_path.strip():
            return None, "storage_service.image_path 必须为非空字符串"

        if not isinstance(secure, bool):
            return None, "storage_service.secure 必须为布尔值"

        storage_service = {
            "endpoint": endpoint.strip(),
            "access_key": access_key.strip(),
            "secret_key": secret_key.strip(),
            "bucket_name": bucket_name.strip(),
            "image_path": image_path.strip(),
            "secure": secure
        }
    else:
        storage_service = {}

    return {
        "image_data": image_data,
        "parse_type": parse_type,
        "input_format": input_format,
        "llm_service": llm_service,
        "storage_service": storage_service,
    }, None


def run(inputs: Dict[str, Any]):
    """
    图片解析算子对外统一入口（包含参数校验）
    :param inputs: 输入参数字典
    :return: 标准响应结构
    """
    resp = ResMsg()
    default_data = {}

    try:
        # 1. 参数校验
        validated, err = _validate(inputs)
        if err:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=f"{ResponseMessage.PARAM_FAIL}: {err}",
                data=default_data
            )
            return resp.data

        # 2. 提取校验后的参数
        image_data = validated["image_data"]
        parse_type = validated["parse_type"]
        input_format = validated["input_format"]
        llm_service = validated["llm_service"]
        storage_service = validated["storage_service"]

        # 3. 执行解析
        parse_result = parse_image(
            image_data=image_data,
            parse_type=parse_type,
            input_format=input_format,
            llm_service=llm_service,
            storage_service=storage_service
        )
        # 4. 判断是否存在解析错误
        parser_info = parse_result.get("parser_info", {})
        if "error" in parser_info:
            # 解析失败，返回500错误
            return {
                "code": 500,
                "msg": f"解析失败：{parser_info['error']}",
                "data": parse_result
            }
        # 4. 判断是否存在图像处理错误
        image_info = parse_result.get("image_info", {})
        if "error" in image_info:
            # 解析失败，返回500错误
            return {
                "code": 500,
                "msg": f"图像处理失败：{parser_info['error']}",
                "data": parse_result
            }

        # 5. 组装响应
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
            data=default_data
        )
        return resp.data


if __name__ == "__main__":
    # qwen25-vl
    types = ['base64','url','storage']
    # 三个测试用例在用type切换即可
    type = types[0]
    if type == "base64":
        # 测试用例1：Base64输入（本地图片转换）
        base64_data = file_to_base64('operators_mock/image_parser_1_0_0/img.png', with_prefix=True)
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