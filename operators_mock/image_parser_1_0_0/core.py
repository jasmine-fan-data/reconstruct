# -*- coding: utf-8 -*-

from typing import Dict, Any, List, Optional

try:
    from log import logger
except ImportError:
    import logging

    logger = logging.getLogger(__name__)


def get_image_from_storage(storage_config: Dict[str, Any], image_data: str) -> Optional[bytes]:
    """
    从对象存储服务获取图片数据（Mock版本）
    :param storage_config: 存储服务配置
    :param image_data: 图片标识（URL/存储路径）
    :return: 图片字节数据/None
    """
    logger.info(f"[Mock] 从存储服务读取图片：{image_data}")
    logger.info(f"存储配置：{storage_config}")
    # 实际场景需对接S3/OSS等存储SDK，此处返回Mock字节数据
    return b"mock_image_bytes_data"


def call_multimodal_model(
        model_config: Dict[str, Any],
        image_data: bytes,
        parse_types: List[str],
        input_format: str
) -> Dict[str, Any]:
    """
    调用多模态模型进行图片解析（Mock版本）
    :param model_config: 多模态模型配置
    :param image_data: 图片字节数据
    :param parse_types: 解析类型列表
    :param input_format: 输入格式
    :return: 解析结果字典
    """
    logger.info("=== [Mock image_parser] 调用多模态模型进行图片解析 ===")
    logger.info(f"模型配置：{model_config.get('model_name')}")
    logger.info(f"解析类型：{parse_types}")
    logger.info(f"输入格式：{input_format}")

    # 初始化解析结果
    parser_info = {}

    # 模拟内容理解解析
    if "general_summary" in parse_types:
        parser_info["parser_summary"] = (
            "这是一张餐饮行业的增值税普通发票扫描件，主要包含了商户名称、开票日期、消费明细以及总金额等信息。"
        )

    # 模拟纯文本提取
    if "text_extract" in parse_types:
        parser_info["parser_text"] = (
            "发票代码：011002300111\n"
            "发票号码：12345678\n"
            "开票日期：2023年10月24日\n"
            "价税合计（大写）：壹佰贰拾捌元伍角整\n"
            "（小写）：128.50"
        )

    # 模拟表格提取
    if "table_extract" in parse_types:
        parser_info["parser_table"] = [
            {
                "parser_tab": (
                    "| 货物或应税劳务、服务名称 | 规格型号 | 单位 | 数量 | 单价 | 金额 |\n"
                    "| --- | --- | --- | --- | --- | --- |\n"
                    "| 餐饮服务*餐费 | 无 | 份 | 1 | 128.50 | 128.50 |"
                )
            }
        ]

    return parser_info


def parse_image(
        image_data: str,
        parse_type: List[Dict[str, str]],
        input_format: str,
        image_service: Dict[str, Any],
        storage_service: Dict[str, Any]
) -> Dict[str, Any]:
    """
    图片解析核心执行函数
    :param image_data: 图像数据（URL/Base64/存储路径）
    :param parse_type: 解析类型配置（列表形式）
    :param input_format: 输入格式
    :param image_service: 多模态模型服务配置
    :param storage_service: 存储服务配置
    :return: 包含parser_info的解析结果
    """
    try:
        # 1. 解析parse_type为纯列表
        parse_types = [item.get("parsetype") for item in parse_type if item.get("parsetype")]
        if not parse_types:
            parse_types = ["text_extract"]  # 默认解析类型
        logger.info(f"最终解析类型：{parse_types}")

        # 2. 获取图片数据
        image_bytes = None
        if input_format == "url":
            # 若为URL，模拟从存储/网络获取
            image_bytes = get_image_from_storage(storage_service, image_data)
        elif input_format == "base64":
            # 若为Base64，解码为字节数据（Mock跳过解码）
            logger.info("[Mock] 解析Base64格式图片数据")
            image_bytes = b"mock_base64_image_data"

        if not image_bytes:
            raise ValueError("图片数据获取失败")

        # 3. 调用多模态模型解析
        parser_info = call_multimodal_model(
            model_config=image_service,
            image_data=image_bytes,
            parse_types=parse_types,
            input_format=input_format
        )

        # 4. 返回标准格式结果
        return {"parser_info": parser_info}

    except Exception as e:
        logger.error(f"图片解析失败：{str(e)}", exc_info=True)
        raise