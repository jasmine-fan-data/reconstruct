# -*- coding: utf-8 -*-

from typing import List, Dict, Any, Tuple
from log import logger


# 字段映射字典
FIELD_MAPPING = {
    "idx_name": "指标名",
    "idx_cd": "指标代码",
    "idy_name": "行业名",
    "idy_cd": "行业代码",
    "idx_dt": "数据日期",
    "kq_name": "客群名",
    "kq_cd": "客群代码",
    "bank_name": "银行名",
    "bank_cd": "银行代码",
    "org_name": "机构名",
    "org_cd": "机构代码",
    "branch_name": "分行名",
    "branch_cd": "分行代码",
    "RANK": "排名"
}

# 不展示的字段（ID字段）
HIDDEN_FIELDS = ["idx_cd", "idy_cd", "kq_cd", "bank_cd", "org_cd", "branch_cd"]


def convert_unit(value: str, target_unit: str, original_unit: str) -> float:
    """
    单位转换
    
    支持的单位：元、万元、亿元
    
    参数：
        value: 数值字符串
        target_unit: 目标单位
        original_unit: 原始单位
    
    返回：
        转换后的数值
    
    示例：
        convert_unit("1000000", "万元", "元") -> 100.0
        convert_unit("10000", "亿元", "万元") -> 1.0
    """
    try:
        num_value = float(value)
    except (ValueError, TypeError):
        logger.warning(f"无法转换数值: {value}")
        return 0.0
    
    # 单位转换率（相对于元）
    unit_rates = {
        "元": 1,
        "万元": 10000,
        "亿元": 100000000
    }
    
    # 获取原始单位和目标单位的转换率
    original_rate = unit_rates.get(original_unit, 1)
    target_rate = unit_rates.get(target_unit, 1)
    
    # 转换：先转换为元，再转换为目标单位
    result = (num_value * original_rate) / target_rate
    
    return result


def format_currency_display(value: str, unit: str, original_unit: str = "元") -> str:
    """
    单位转换并添加单位后缀
    
    参数：
        value: 数值字符串
        unit: 目标单位
        original_unit: 原始单位（默认为元）
    
    返回：
        格式化后的数值字符串（保留2位小数 + 单位）
    
    示例：
        format_currency_display("1234567.89", "万元", "元") -> "123.46万元"
        format_currency_display("9876543.21", "万元", "元") -> "987.65万元"
    """
    converted_value = convert_unit(value, unit, original_unit)
    return f"{converted_value:.2f}{unit}"


def map_fields(data: List[Dict[str, Any]], mdi_id_group: List[str] = None) -> Tuple[List[Dict[str, Any]], List[str]]:
    """
    将接口返回字段映射为中文显示名
    
    规则：
    1. idx_cd、idy_cd等ID字段不展示
    2. 值字段（如COCAZ00010013BA1001M）映射为"指标值"
    3. 如果指标值为null或空，则该行不展示
    
    参数：
        data: 原始数据列表
        mdi_id_group: 指标ID列表（用于识别值字段）
    
    返回：
        (mapped_data, display_fields) - 映射后的数据和要展示的字段列表
    """
    if not data:
        return [], []
    
    mapped_data = []
    display_fields = []
    
    # 确定要展示的字段
    first_row = data[0]
    for key in first_row.keys():
        # 跳过ID字段
        if key in HIDDEN_FIELDS:
            continue
        
        # 判断是否为指标值字段
        is_value_field = False
        if mdi_id_group:
            for mdi_id in mdi_id_group:
                if key.startswith(mdi_id) or key == mdi_id:
                    is_value_field = True
                    break
        
        # 添加字段映射
        if is_value_field:
            display_fields.append(("指标值", key))
        else:
            display_name = FIELD_MAPPING.get(key, key)
            display_fields.append((display_name, key))
    
    # 映射每行数据
    for row in data:
        # 检查指标值是否为空
        has_value = False
        if mdi_id_group:
            for mdi_id in mdi_id_group:
                value_key = None
                for key in row.keys():
                    if key.startswith(mdi_id) or key == mdi_id:
                        value_key = key
                        break
                
                if value_key and row.get(value_key) is not None and str(row.get(value_key)).strip():
                    has_value = True
                    break
        else:
            has_value = True
        
        # 如果指标值为空，跳过该行
        if not has_value:
            continue
        
        mapped_row = {}
        for display_name, original_key in display_fields:
            mapped_row[display_name] = row.get(original_key, "")
        
        mapped_data.append(mapped_row)
    
    # 返回展示字段名列表（仅中文名）
    field_names = [name for name, _ in display_fields]
    
    return mapped_data, field_names


def render_table(data: List[Dict[str, Any]], headers: List[str]) -> Dict[str, Any]:
    """
    渲染为表格数据结构
    
    参数：
        data: 映射后的数据
        headers: 表头列表
    
    返回：
        {
            "headers": ["列名1", "列名2", ...],
            "rows": [
                ["值1", "值2", ...],
                ["值1", "值2", ...],
            ]
        }
    """
    if not data:
        return {"headers": [], "rows": []}
    
    rows = []
    for row in data:
        row_values = [str(row.get(header, "")) for header in headers]
        rows.append(row_values)
    
    return {
        "headers": headers,
        "rows": rows
    }


def format_error_message(code: str, msg: str) -> Dict[str, Any]:
    """
    格式化错误消息
    
    错误码处理：
    - 100: "输入参数有空值"
    - 201: "数据未引入，请检查指标和日期"
    - 300: "查询异常，请稍后重试"
    - 2: "当前暂无权限"
    
    返回：
    {
        "table_data": {"headers": [], "rows": []},
        "summary": {"error": true, "message": "..."},
        "bi_link": ""
    }
    """
    error_messages = {
        "100": "输入参数有空值",
        "201": "数据未引入，请检查指标和日期",
        "300": "查询异常，请稍后重试",
        "2": "当前暂无权限"
    }
    
    error_msg = error_messages.get(str(code), msg or "查询失败")
    
    return {
        "table_data": {
            "headers": [],
            "rows": []
        },
        "summary": {
            "error": True,
            "message": error_msg
        },
        "bi_link": ""
    }


