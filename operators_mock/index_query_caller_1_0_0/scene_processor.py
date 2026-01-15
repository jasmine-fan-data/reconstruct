# -*- coding: utf-8 -*-

"""
场景处理模块，根据不同场景对API返回结果进行标准化处理
参考原项目中各场景的处理方式，进行指标反查、字段映射、数据过滤
"""

from typing import Dict, List, Any
from log import logger


def process_query_result(receive_msg: Dict, receive_code: int, request_type: str,
                        scene: str, entities: Dict) -> Dict:
    """
    处理查询结果，根据场景进行标准化

    Args:
        receive_msg: ESF接口返回消息
        receive_code: ESF接口返回码
        request_type: 接口类型（mdi/ggxx）
        scene: 场景标识
        entities: 实体参数字典（用于指标反查）

    Returns:
        dict: 标准化后的结果，始终包含 data 字段（可能为空列表），错误信息在 msg 字段
    """
    logger.info(f"开始处理场景 {scene} 的查询结果，返回码: {receive_code}")

    # 提取错误详情（如果有）
    error_detail = None
    if receive_msg and isinstance(receive_msg, dict):
        error_detail = receive_msg.get('error_detail')

    # 如果接口调用失败，直接返回空数据，但包含错误信息
    if receive_code != 200:
        error_msg = f"接口调用失败，返回码: {receive_code}"
        if error_detail:
            error_msg = f"{error_msg}，详情: {error_detail}"
        logger.warning(error_msg)
        return {
            "request_type": request_type,
            "scene": scene,
            "data": [],
            "msg": error_msg
        }

    # 解析返回数据
    if not receive_msg or 'data' not in receive_msg:
        error_msg = "返回消息中没有data字段"
        if error_detail:
            error_msg = f"{error_msg}，详情: {error_detail}"
        logger.warning(error_msg)
        return {
            "request_type": request_type,
            "scene": scene,
            "data": [],
            "msg": error_msg
        }
    
    # 根据场景调用不同的处理函数
    if scene == "cwfx":
        processed_data = _process_cwfx(receive_msg['data'], entities)
    elif scene == "cwfxkq":
        processed_data = _process_cwfxkq(receive_msg['data'], entities)
    elif scene == "tj" or scene == "ty":
        processed_data = _process_tj_ty(receive_msg['data'], entities)
    elif scene == "ncma":
        processed_data = _process_ncma(receive_msg['data'], entities)
    elif scene == "jg":
        processed_data = _process_jg(receive_msg['data'], entities)
    else:
        logger.warning(f"未知场景: {scene}，使用通用处理")
        processed_data = _process_generic(receive_msg['data'], entities)
    
    logger.info(f"场景 {scene} 处理完成，返回 {len(processed_data)} 条数据")
    
    return {
        "request_type": request_type,
        "scene": scene,
        "data": processed_data
    }


def _process_cwfx(raw_data: List[Dict], entities: Dict) -> List[Dict]:
    """
    处理财务分析场景数据
    字段映射：idx_name -> kpi_name, COCAZ00010013BA1001M -> kpi_value, idy_name -> industry_name
    """
    result = []
    index_dict = entities.get("kpi", {})
    
    for item in raw_data:
        new_item = {}
        
        for key, value in item.items():
            if key == "idx_name":
                new_item["kpi_name"] = value
            elif key == "COCAZ00010013BA1001M":
                new_item["kpi_value"] = value
            elif key == "idx_cd":
                # 跳过指标编码
                continue
            elif key == "idy_cd":
                # 跳过行业编码
                continue
            elif key == "idy_name":
                new_item["industry_name"] = value
            elif key == "cust_scale_name":
                new_item["cust_scale_name"] = value
            elif key == "idx_dt":
                new_item["statis_dt"] = value
            elif key == "RANK":
                new_item["rank"] = value
            else:
                # 保持原字段
                new_item[key] = value
        
        # 过滤：必须有指标名且指标值不为null
        if "kpi_name" in new_item and "kpi_value" in new_item and new_item["kpi_value"] != "null":
            result.append(new_item)
    
    return result


def _process_cwfxkq(raw_data: List[Dict], entities: Dict) -> List[Dict]:
    """
    处理财务分析客群场景数据
    字段映射：index_name -> kpi_name, COCAZ00010856BA1001D -> kpi_value
    """
    result = []
    
    for item in raw_data:
        new_item = {}
        
        for key, value in item.items():
            if key == "index_name":
                new_item["kpi_name"] = value
            elif key == "COCAZ00010856BA1001D":
                new_item["kpi_value"] = value
            elif key == "index_id":
                # 跳过指标ID
                continue
            elif key == "indus_type" or key == "indus_type_name":
                if key == "indus_type_name":
                    new_item["industry_name"] = value
            elif key == "cust_scale_name":
                new_item["cust_scale_name"] = value
            elif key == "idx_dt":
                new_item["statis_dt"] = value
            elif key == "RANK":
                new_item["rank"] = value
            else:
                new_item[key] = value
        
        # 过滤：必须有指标名且指标值不为null
        if "kpi_name" in new_item and "kpi_value" in new_item and new_item["kpi_value"] != "null":
            result.append(new_item)
    
    return result


def _process_tj_ty(raw_data: List[Dict], entities: Dict) -> List[Dict]:
    """
    处理统计同业场景数据
    特点：指标ID作为key存在
    """
    result = []
    index_dict = entities.get("kpi", {})
    
    for item in raw_data:
        new_item = {}
        has_kpi_value = False
        
        for key, value in item.items():
            # 如果key是指标ID，通过index_dict反查指标名
            if key in index_dict.values():
                # 找到指标名
                for index_name, index_id in index_dict.items():
                    if index_id == key:
                        new_item["kpi_name"] = index_name
                        new_item["kpi_value"] = value
                        has_kpi_value = True
                        break
            elif key == "ORG":
                new_item["org_name"] = value
            elif key == "AREA":
                new_item["area_name"] = value
            elif key == "PROVINCE":
                new_item["province_name"] = value
            elif key == "BRANCH":
                new_item["branch"] = value
            elif key in ["DATE_DT", "DATA_DT"]:
                new_item["statis_dt"] = value[:10] if len(value) >= 10 else value
            elif key == "RANK":
                new_item["rank"] = value
            elif key == "kpi_value":
                new_item["kpi_value"] = value
                has_kpi_value = True
            elif key == "kpi_id":
                # 通过kpi_id反查指标名
                for index_name, index_id in index_dict.items():
                    if index_id == value:
                        new_item["kpi_name"] = index_name
                        has_kpi_value = True
                        break
            else:
                new_item[key] = value
        
        # 过滤：必须有指标值
        if has_kpi_value:
            result.append(new_item)
    
    return result


def _process_ncma(raw_data: List[Dict], entities: Dict) -> List[Dict]:
    """
    处理管会场景数据
    字段映射：kpi_id需要反查成指标名
    """
    result = []
    index_dict = entities.get("kpi", {})
    
    for item in raw_data:
        new_item = {}
        
        for key, value in item.items():
            # 值是指标ID，需要反查
            if value in index_dict.values():
                for index_name, index_id in index_dict.items():
                    if index_id == value:
                        new_item["kpi_name"] = index_name
                        break
            elif key == "kpi_value":
                new_item["kpi_value"] = value
            elif key == "subtract":
                new_item["index_substract"] = value
            elif key == "increase":
                new_item["index_increase"] = f"{float(value) * 100:.2f}%" if value else value
            elif key == "org_id":
                new_item["org_id"] = value
            elif key == "org_name":
                new_item["org_name"] = value
            elif key == "index_name":
                new_item["kpi_name"] = value
            elif key == "statis_dt":
                new_item["statis_dt"] = value
            elif key == "org_lev_cd":
                new_item["org_level"] = value
            elif key == "area_name":
                new_item["area_name"] = value
            elif key == "area_id":
                new_item["area_id"] = value
            elif key == "rank":
                new_item["rank"] = value
            elif key == "rate_increase":
                new_item["rate_increase"] = f"{float(value) * 100:.2f}%" if value else value
            else:
                new_item[key] = value
        
        # 过滤：必须有指标名且指标值不为null
        if "kpi_name" in new_item and "kpi_value" in new_item and new_item["kpi_value"] != "null":
            result.append(new_item)
    
    return result


def _process_jg(raw_data: List[Dict], entities: Dict) -> List[Dict]:
    """
    处理监管场景数据
    """
    result = []
    index_dict = entities.get("kpi", {})
    
    for item in raw_data:
        new_item = {}
        has_kpi_value = False
        
        for key, value in item.items():
            # 如果key是指标ID，反查指标名
            if key in index_dict.values():
                for index_name, index_id in index_dict.items():
                    if index_id == key:
                        new_item["kpi_name"] = index_name
                        new_item["kpi_value"] = value
                        has_kpi_value = True
                        break
            elif key == "BRANCH":
                new_item["branch"] = value
            elif key in ["DATE_DT", "DATA_DT"]:
                new_item["statis_dt"] = value[:10] if len(value) >= 10 else value
            elif key == "kpi_value":
                new_item["kpi_value"] = value
                has_kpi_value = True
            elif key == "kpi_id":
                # 通过kpi_id反查指标名
                for index_name, index_id in index_dict.items():
                    if index_id == value:
                        new_item["kpi_name"] = index_name
                        has_kpi_value = True
                        break
            else:
                new_item[key] = value
        
        # 过滤：必须有指标值
        if has_kpi_value:
            result.append(new_item)
    
    return result


def _process_generic(raw_data: List[Dict], entities: Dict) -> List[Dict]:
    """
    通用处理：直接返回原始数据
    """
    return raw_data

