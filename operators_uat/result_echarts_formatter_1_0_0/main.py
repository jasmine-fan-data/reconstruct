# -*- coding: utf-8 -*-

import json
from log import logger
from core import convert_to_echarts
from response import ResponseCode, ResponseMessage


def validate_parameters(convert_data, x_name, y_name):
    """参数校验函数

    参数：
        convert_data: 待转换的数据列表
        x_name: X轴名称
        y_name: Y轴名称

    返回：
        (is_valid, x_key, y_key):
        - is_valid: 校验是否通过
        - x_key: X轴对应的字段名（校验通过时有效）
        - y_key: Y轴对应的字段名（校验通过时有效）
    """
    # 检查数据是否为空
    if not convert_data:
        return False, None, None

    # 去除前后空格
    x_name = x_name.strip() if x_name else ""
    y_name = y_name.strip() if y_name else ""

    # 检查参数至少有一个有值
    if not x_name and not y_name:
        return False, None, None

    x_key = None
    y_key = None

    # 如果只有一个有值，需要自动推断另一个axis
    if (x_name and not y_name) or (y_name and not x_name):
        # 检查convert_data中每个元素是否只有两个key
        for item in convert_data:
            if len(item.keys()) != 2:
                return False, None, None

        first_item = convert_data[0]
        keys = list(first_item.keys())

        # 根据提供的axis名称推断另一个
        if x_name and not y_name:
            x_key = x_name
            if x_key not in keys:
                return False, None, None
            y_key = [k for k in keys if k != x_key][0]
        else:
            y_key = y_name
            if y_key not in keys:
                return False, None, None
            x_key = [k for k in keys if k != y_key][0]

    else:
        # 两个都有值，直接使用
        x_key = x_name
        y_key = y_name
        first_item = convert_data[0]
        keys = list(first_item.keys())

        # 检查指定的key是否存在于数据中
        if x_key not in keys or y_key not in keys:
            return False, None, None

    return True, x_key, y_key


def run(inputs):
    """
    结果格式化算子入口函数

    输入参数：
    - query_result: array, 必填, 需要转换的输出（标准格式）
    - x_name: string, 非必填, x轴名称
    - y_name: string, 非必填, y轴名称

    输出参数：
    - result: obj, echarts格式的数据
    """
    # 定义校验失败时返回的空数据结构
    empty_result = {
        "xAxis": {
            "type": "category",
            "data": []
        },
        "yAxis": {
            "type": "value"
        },
        "series": []
    }

    try:
        # 参数提取
        convert_data = inputs.get("convert_data", [])
        x_name = inputs.get("x_name", "")
        y_name = inputs.get("y_name", "")

        # 打印输入日志
        logger.info(f"result_formatter 输入参数 ===> 原始待转换数据: {len(convert_data)}, X轴名称: {x_name}, Y轴名称: {y_name}")

        # 执行参数校验
        is_valid, x_key, y_key = validate_parameters(convert_data, x_name, y_name)

        # 如果校验不通过，返回空数据结构
        if not is_valid:
            logger.warning("参数校验失败，返回空数据结构")
            return {
                "code": ResponseCode.SUCCESS,
                "msg": ResponseMessage.SUCCESS,
                "data": empty_result
            }

        # 执行结果格式化（使用校验后获得的 x_key 和 y_key）
        result = convert_to_echarts(convert_data, x_key, y_key)

        # 返回成功结果
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": result
        }

    except Exception as e:
        logger.exception("result_formatter 执行异常")

        # 异常时返回错误信息及空数据结构
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": empty_result
        }


if __name__ == '__main__':
    # 测试数据
    data = [
        {"指标值": "26471.759999999995", "机构": "上海分行"},
        {"指标值": "17.990000000000002", "机构": "合肥分行"},
        {"指标值": "252.990000000000002", "机构": "成都分行"},
        {"指标值": "62.990000000000002", "机构": "山东分行"}
    ]
    data1 = [
        {"指标值": "26471.759999999995", "机构": "上海分行", "机构1": "上海分行"},
        {"指标值": "17.990000000000002", "机构": "合肥分行", "机构1": "上海分行"},
        {"指标值": "252.990000000000002", "机构": "成都分行", "机构1": "上海分行"},
        {"指标值": "62.990000000000002", "机构": "山东分行", "机构1": "上海分行"}
    ]

    # 所有参数均合规
    inputs1 = {
        "convert_data": data,
        "x_name": "机构",
        "y_name": "指标值"
    }

    print("=" * 80)
    # 调用run函数处理数据
    result = run(inputs1)
    print(json.dumps(result, ensure_ascii=False, indent=2))

    # 无X轴名称
    inputs2 = {
        "convert_data": data,
        "x_name": "",
        "y_name": "指标值"
    }

    print("=" * 80)
    # 调用run函数处理数据
    result = run(inputs2)
    print(json.dumps(result, ensure_ascii=False, indent=2))

    # 无Y轴名称
    inputs3 = {
        "convert_data": data,
        "x_name": "机构",
        "y_name": ""
    }

    print("=" * 80)
    # 调用run函数处理数据
    result = run(inputs3)
    print(json.dumps(result, ensure_ascii=False, indent=2))

    # 构造输入参数
    inputs4 = {
        "convert_data": data1,
        "x_name": "机构",
        "y_name": "指标值"
    }

    print("=" * 80)
    # 调用run函数处理数据
    result = run(inputs4)
    print(json.dumps(result, ensure_ascii=False, indent=2))