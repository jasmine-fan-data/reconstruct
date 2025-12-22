# -*- coding: utf-8 -*-

from typing import List, Dict, Any
from log import logger
from formatters import map_fields, render_table, format_error_message, format_currency_display
from bi_client import generate_bi_link


def format_result(raw_data: List[Dict[str, Any]], 
                 scene: str,
                 query: str,
                 graph_type: str = "柱状图",
                 bi_config: Dict[str, Any] = None,
                 emp_id: str = "") -> Dict[str, Any]:
    """
    格式化结果数据
    
    参数：
        raw_data: 原始数据（来自api_query_operator）
        scene: 场景标识
        query: 用户问题
        graph_type: 图表类型
        bi_config: BI配置
        emp_id: 员工ID
    
    返回：
        formatted_result: {
            "table_data": {...},
            "summary": {...},
            "bi_link": "..."
        }
    """
    logger.info(f"开始格式化结果，数据条数: {len(raw_data)}, 场景: {scene}")
    
    # 如果原始数据为空，返回空结果
    if not raw_data:
        logger.warning("原始数据为空")
        return {
            "table_data": {"headers": [], "rows": []},
            "summary": {"total_count": 0, "date_range": ""},
            "bi_link": ""
        }
    
    # 处理每个接口返回的数据
    all_data = []
    mdi_id_group = []
    has_error = False
    error_message = ""
    
    for item in raw_data:
        code = str(item.get("code", "200"))
        msg = item.get("msg", "")
        data = item.get("data", [])
        
        # 检查错误
        if code != "200":
            logger.warning(f"接口返回错误: code={code}, msg={msg}")
            has_error = True
            error_message = msg
            # 返回错误格式化结果
            return format_error_message(code, msg)
        
        # 提取数据
        if data:
            all_data.extend(data)
        
        # 提取指标ID组
        if "mdiIdGroup" in item:
            mdi_group = item["mdiIdGroup"]
            if mdi_group:
                mdi_id_group.extend(mdi_group)
    
    # 如果没有数据，返回空结果
    if not all_data:
        logger.warning("所有接口都没有返回数据")
        return {
            "table_data": {"headers": [], "rows": []},
            "summary": {"total_count": 0, "date_range": ""},
            "bi_link": ""
        }
    
    # 字段映射
    mapped_data, display_fields = map_fields(all_data, mdi_id_group)
    
    # 单位转换（如果有指标值字段）
    if "指标值" in display_fields:
        mapped_data = _apply_unit_conversion(mapped_data, scene)
    
    # 表格渲染
    table_data = render_table(mapped_data, display_fields)
    
    # 提取统计信息
    summary = _generate_summary(mapped_data)
    
    # 生成BI链接
    bi_link = ""
    if bi_config:
        bi_link = generate_bi_link(all_data, graph_type, bi_config, emp_id, query)
    
    result = {
        "table_data": table_data,
        "summary": summary,
        "bi_link": bi_link
    }
    
    logger.info(f"格式化完成，表格行数: {len(table_data['rows'])}, BI链接: {bool(bi_link)}")
    
    return result


def _apply_unit_conversion(data: List[Dict[str, Any]], scene: str) -> List[Dict[str, Any]]:
    """
    应用单位转换
    
    根据场景和指标类型，对指标值进行单位转换
    
    参数：
        data: 映射后的数据
        scene: 场景标识
    
    返回：
        转换后的数据
    """
    # 默认单位映射（简化处理）
    default_unit = "万元"
    original_unit = "元"
    
    # 场景特定单位配置（可根据实际需要扩展）
    scene_unit_config = {
        "cwfx": "万元",
        "cwfxkq": "万元",
        "tj_ty": "亿元",
        "ncma": "万元",
        "jg": "万元"
    }
    
    target_unit = scene_unit_config.get(scene, default_unit)
    
    for row in data:
        if "指标值" in row:
            value = row["指标值"]
            # 如果值不为空且是数字，进行转换
            if value and str(value).strip():
                try:
                    # 检查是否已经包含单位（如果有，不再转换）
                    if any(unit in str(value) for unit in ["元", "%", "个", "万", "亿"]):
                        continue
                    
                    # 尝试转换为浮点数
                    float_value = float(str(value))
                    
                    # 判断是否为百分比类型（通常小数值 < 100 且指标名包含"率"）
                    is_percentage = False
                    if "指标名" in row:
                        indicator_name = str(row.get("指标名", ""))
                        if "率" in indicator_name and float_value < 100:
                            is_percentage = True
                    
                    # 如果是百分比，直接添加%后缀
                    if is_percentage:
                        row["指标值"] = f"{float_value}%"
                    else:
                        # 进行单位转换
                        formatted_value = format_currency_display(str(value), target_unit, original_unit)
                        row["指标值"] = formatted_value
                    
                except Exception as e:
                    logger.warning(f"单位转换失败: {value}, 错误: {e}")
                    # 转换失败保持原值
                    pass
    
    return data


def _generate_summary(data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    生成统计摘要
    
    参数：
        data: 映射后的数据
    
    返回：
        {
            "total_count": 总行数,
            "date_range": 日期范围
        }
    """
    total_count = len(data)
    
    # 提取日期范围
    dates = []
    for row in data:
        if "数据日期" in row:
            date_value = row["数据日期"]
            if date_value and str(date_value).strip():
                dates.append(str(date_value))
    
    date_range = ""
    if dates:
        unique_dates = sorted(set(dates))
        if len(unique_dates) == 1:
            date_range = unique_dates[0]
        else:
            date_range = f"{unique_dates[0]} ~ {unique_dates[-1]}"
    
    return {
        "total_count": total_count,
        "date_range": date_range
    }

