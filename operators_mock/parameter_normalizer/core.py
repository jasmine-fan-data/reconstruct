# -*- coding: utf-8 -*-

from typing import List, Dict, Any
from .log import logger
from .normalizers import (
    normalize_date,
    map_kpi_to_id,
    map_industry_to_id,
    map_org_to_id,
    map_customer_group_to_id,
    map_bank_to_id
)


def normalize_parameters(function_params: List[Dict[str, Any]], 
                        scene: str,
                        emp_id: str,
                        kpi_name_to_id_map: Dict[str, Dict] = None,
                        vector_store: Dict = None,
                        embedding_service: Dict = None) -> List[Dict[str, Any]]:
    """
    参数标准化处理
    
    参数：
        function_params: 函数参数列表
        scene: 场景标识（cwfx/cwfxkq/tj_ty/ncma/jg）
        emp_id: 员工ID
        kpi_name_to_id_map: 指标名称到ID的映射字典（优先使用，避免重复检索）
        vector_store: 向量检索库连接信息（本Mock实现中不使用）
        embedding_service: Embedding服务连接信息（本Mock实现中不使用）
    
    返回：
        标准化后的参数列表
    """
    normalized_params = []
    
    for param in function_params:
        function_name = param.get("function", "")
        arguments = param.get("arguments", {})
        
        logger.info(f"开始标准化参数: function={function_name}, scene={scene}")
        
        # 创建标准化后的参数副本
        normalized_args = arguments.copy()
        
        # 1. 日期标准化
        if "statis_dt" in arguments:
            statis_dt = arguments.get("statis_dt", "")
            normalized_args["statis_dt"] = normalize_date(statis_dt)
        
        # 2. 指标ID映射（优先使用传入的映射字典）
        if "kpi_name" in arguments:
            kpi_name_str = arguments.get("kpi_name", "")
            if kpi_name_str:
                kpi_names = [k.strip() for k in kpi_name_str.split(',') if k.strip()]
                kpi_ids, kpi_name_list, meter_types = map_kpi_to_id(
                    kpi_names, 
                    kpi_name_to_id_map=kpi_name_to_id_map
                )
                
                # 添加指标ID字段
                normalized_args["kpi_id"] = ",".join(kpi_ids)
                normalized_args["kpi_name"] = ",".join(kpi_name_list)
                normalized_args["meter_type"] = ",".join(meter_types)
                
                # 如果没有指定meter，使用第一个指标的单位
                if not arguments.get("meter") and meter_types:
                    normalized_args["meter"] = meter_types[0]
        
        # 3. 场景特定的ID映射
        if scene == "cwfx":
            # 财务分析场景：行业ID映射
            if "hy_name" in arguments:
                hy_name_str = arguments.get("hy_name", "")
                if hy_name_str:
                    hy_names = [h.strip() for h in hy_name_str.split(',') if h.strip()]
                    hy_ids, hy_name_list = map_industry_to_id(hy_names)
                    normalized_args["hy_id"] = ",".join(hy_ids)
                    normalized_args["hy_name"] = ",".join(hy_name_list)
        
        elif scene == "cwfxkq":
            # 财务客群场景：客群ID映射和行业ID映射
            if "cust_scale_name" in arguments:
                cust_scale_name_str = arguments.get("cust_scale_name", "")
                if cust_scale_name_str:
                    cust_scale_names = [k.strip() for k in cust_scale_name_str.split(',') if k.strip()]
                    cust_scale_ids, cust_scale_name_list = map_customer_group_to_id(cust_scale_names)
                    normalized_args["cust_scale_id"] = ",".join(cust_scale_ids)
                    normalized_args["cust_scale_name"] = ",".join(cust_scale_name_list)
            
            if "hy_name" in arguments:
                hy_name_str = arguments.get("hy_name", "")
                if hy_name_str:
                    hy_names = [h.strip() for h in hy_name_str.split(',') if h.strip()]
                    hy_ids, hy_name_list = map_industry_to_id(hy_names)
                    normalized_args["hy_id"] = ",".join(hy_ids)
                    normalized_args["hy_name"] = ",".join(hy_name_list)
        
        elif scene == "tj_ty":
            # 同业场景：银行ID映射
            if "bank_name" in arguments:
                bank_name_str = arguments.get("bank_name", "")
                if bank_name_str:
                    bank_names = [b.strip() for b in bank_name_str.split(',') if b.strip()]
                    bank_ids, bank_name_list = map_bank_to_id(bank_names)
                    normalized_args["bank_id"] = ",".join(bank_ids)
                    normalized_args["bank_name"] = ",".join(bank_name_list)
            
            if "branch_name" in arguments:
                branch_name_str = arguments.get("branch_name", "")
                if branch_name_str:
                    branch_names = [b.strip() for b in branch_name_str.split(',') if b.strip()]
                    branch_ids, branch_name_list = map_org_to_id(branch_names)
                    normalized_args["branch_id"] = ",".join(branch_ids)
                    normalized_args["branch_name"] = ",".join(branch_name_list)
        
        elif scene == "ncma":
            # 管会场景：机构ID映射
            if "branch_name" in arguments:
                branch_name_str = arguments.get("branch_name", "")
                if branch_name_str:
                    branch_names = [b.strip() for b in branch_name_str.split(',') if b.strip()]
                    branch_ids, branch_name_list = map_org_to_id(branch_names)
                    normalized_args["branch_id"] = ",".join(branch_ids)
                    normalized_args["branch_name"] = ",".join(branch_name_list)
            
            if "department" in arguments:
                dept_name_str = arguments.get("department", "")
                if dept_name_str:
                    dept_names = [d.strip() for d in dept_name_str.split(',') if d.strip()]
                    dept_ids, dept_name_list = map_org_to_id(dept_names)
                    normalized_args["department_id"] = ",".join(dept_ids)
                    normalized_args["department"] = ",".join(dept_name_list)
        
        elif scene == "jg":
            # 监管场景：暂无特殊映射需求
            pass
        
        # 4. 构建标准化后的参数
        normalized_param = {
            "function": function_name,
            "arguments": normalized_args
        }
        
        normalized_params.append(normalized_param)
        
        logger.info(f"参数标准化完成: {function_name}")
    
    return normalized_params

