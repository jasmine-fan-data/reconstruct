from typing import List, Dict, Any


def convert_to_echarts(convert_data: List[Dict[str, Any]],
                       x_key: str,
                       y_key: str):
    """将数据转换为ECharts格式
    
    参数：
        convert_data: 待转换的数据列表
        x_name: X轴显示名称
        y_name: Y轴显示名称
        x_key: 数据中X轴对应的字段名
        y_key: 数据中Y轴对应的字段名
        
    返回：
        ECharts格式的配置对象
    """

    # 提取X轴数据（分类数据）
    x_data = [item[x_key] for item in convert_data]

    # 提取Y轴数据（数值数据）并转换为浮点数
    y_data = [float(item[y_key]) for item in convert_data]

    # 构建并返回ECharts配置对象
    return {
        "xAxis": {
            "type": "category",
            "data": x_data
        },
        "yAxis": {
            "type": "value"
        },
        "series": [
            {
                "name": y_key,
                "type": "bar",
                "data": y_data
            },
            {
                "name": y_key,
                "type": "line",
                "data": y_data,
                "smooth": True
            }
        ]
    }
