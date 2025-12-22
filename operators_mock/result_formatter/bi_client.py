# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List
from log import logger


def generate_bi_link(data: List[Dict[str, Any]], 
                     graph_type: str, 
                     bi_config: Dict[str, Any], 
                     emp_id: str,
                     query: str = "") -> str:
    """
    生成BI可视化链接（Mock实现）
    
    流程：
    1. 构建BI查询参数（包含指标ID、时间、维度等）
    2. 调用BI平台鉴权接口获取token（Mock返回固定token）
    3. 拼接BI链接：{host}/view?token={token}&work_id={work_id}&query={query}
    
    参数说明：
    - data: 数据列表
    - graph_type: 图表类型（柱状图、折线图等）
    - bi_config: BI配置信息
      {
          "work_id": "1",
          "host": "https://bi.example.com",
          "auth_url": "https://bi.example.com/api/auth",
          "key": "bi_api_key_xxxx"
      }
    - emp_id: 员工ID
    - query: 用户问题
    
    返回：
    BI链接URL
    """
    # 如果没有配置BI或数据为空，返回空字符串
    if not bi_config or not data:
        logger.info("BI配置为空或数据为空，跳过BI链接生成")
        return ""
    
    host = bi_config.get("host", "")
    work_id = bi_config.get("work_id", "")
    
    if not host or not work_id:
        logger.warning("BI配置缺少必要字段(host/work_id)，跳过BI链接生成")
        return ""
    
    # Mock：构建BI查询参数
    try:
        # 提取指标ID
        kpi_ids = []
        for row in data:
            if "idx_cd" in row:
                kpi_id = row["idx_cd"]
                if kpi_id and kpi_id not in kpi_ids:
                    kpi_ids.append(kpi_id)
        
        # 提取维度
        dimensions = []
        if data and len(data) > 0:
            first_row = data[0]
            if "idy_name" in first_row or "idy_cd" in first_row:
                dimensions.append("idy_name")
            if "kq_name" in first_row or "kq_cd" in first_row:
                dimensions.append("kq_name")
            if "idx_dt" in first_row:
                dimensions.append("idx_dt")
        
        # 构建查询参数
        bi_query = {
            "kpi_ids": kpi_ids,
            "dimensions": dimensions,
            "chart_type": _get_chart_type(graph_type),
            "title": query or "数据查询结果",
            "emp_id": emp_id
        }
        
        # Mock：生成token（实际应该调用BI平台鉴权接口）
        mock_token = _mock_generate_token(bi_config, emp_id)
        
        # 拼接BI链接
        query_param = json.dumps(bi_query, ensure_ascii=False)
        bi_link = f"{host}/view?token={mock_token}&work_id={work_id}&query={query_param}"
        
        logger.info(f"BI链接生成成功: {bi_link[:100]}...")
        return bi_link
        
    except Exception as e:
        logger.exception(f"BI链接生成失败: {e}")
        return ""


def _get_chart_type(graph_type: str) -> str:
    """
    图表类型映射
    
    将中文图表类型映射为BI系统识别的类型
    """
    chart_type_mapping = {
        "柱状图": "bar",
        "折线图": "line",
        "饼图": "pie",
        "条形图": "bar_horizontal",
        "散点图": "scatter",
        "表格": "table"
    }
    
    return chart_type_mapping.get(graph_type, "bar")


def _mock_generate_token(bi_config: Dict[str, Any], emp_id: str) -> str:
    """
    Mock生成BI token
    
    实际实现应该：
    1. 调用 bi_config["auth_url"] 鉴权接口
    2. 传入 bi_config["key"] 和 emp_id
    3. 返回真实的 token
    
    Mock版本直接返回固定token
    """
    # Mock实现：返回固定token
    return f"mock_token_{emp_id}"


