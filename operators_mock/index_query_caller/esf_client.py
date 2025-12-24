# -*- coding: utf-8 -*-

"""
ESF接口客户端封装 - Mock实现
支持MDI和安鲸（GGXX）两种接口
"""

import json
import time
from .log import logger
from .response import ESFStatusCode


class ESFClient:
    """ESF接口客户端（Mock实现）"""
    
    def __init__(self, call_esf_url):
        """
        初始化ESF客户端
        
        Args:
            call_esf_url: ESF边车地址
        """
        self.call_esf_url = call_esf_url
    
    def call_mdi_api(self, api_params, emp_id, mdi_service):
        """
        调用MDI接口
        
        Args:
            api_params: MDI接口参数
            emp_id: 员工ID
            mdi_service: MDI服务配置
        
        Returns:
            tuple: (response_data, status_code)
        """
        logger.info(f"[MDI Mock] 调用MDI接口，mdiId: {api_params.get('mdiId')}, emp_id: {emp_id}")
        logger.debug(f"[MDI Mock] 参数: {json.dumps(api_params, ensure_ascii=False)}")
        
        # 生成全局序列号
        global_seq_no = f"{emp_id}_{int(time.time() * 1000)}"
        
        # Mock: 根据不同场景返回模拟数据
        mdi_id = api_params.get("mdiId", "")
        where_param = api_params.get("whereParam", "")
        
        # 解析条件
        try:
            conditions = json.loads(where_param) if where_param else {}
        except:
            conditions = {}
        
        # 生成模拟数据
        mock_data = self._generate_mdi_mock_data(mdi_id, conditions, api_params)
        
        # 模拟不同的返回场景
        if not mock_data:
            return {
                "msg": "未查询到数据",
                "code": "201",
                "data": []
            }, ESFStatusCode.DATA_MISSING
        
        # 正常返回
        return {
            "msg": "success",
            "code": "200",
            "data": mock_data
        }, ESFStatusCode.SUCCESS
    
    def call_ggxx_api(self, api_params, emp_id, ggxx_service):
        """
        调用安鲸（公共信息）接口
        
        Args:
            api_params: 安鲸接口参数
            emp_id: 员工ID
            ggxx_service: 安鲸服务配置
        
        Returns:
            tuple: (response_data, status_code)
        """
        logger.info(f"[GGXX Mock] 调用安鲸接口，indexId: {api_params.get('indexId')}, emp_id: {emp_id}")
        logger.debug(f"[GGXX Mock] 参数: {json.dumps(api_params, ensure_ascii=False)}")
        
        # 生成全局序列号
        global_seq_no = f"{emp_id}_{int(time.time() * 1000)}"
        
        # Mock: 生成安鲸接口模拟数据
        index_id = api_params.get("indexId", "")
        query_conditions = api_params.get("queryConditions", {})
        
        # 生成模拟数据
        mock_data = self._generate_ggxx_mock_data(index_id, query_conditions)
        
        # 模拟不同的返回场景
        if not mock_data:
            return {
                "msg": "未查询到数据",
                "code": "201",
                "data": []
            }, ESFStatusCode.DATA_MISSING
        
        # 正常返回
        return {
            "msg": "success",
            "code": "200",
            "data": mock_data
        }, ESFStatusCode.SUCCESS
    
    def _generate_mdi_mock_data(self, mdi_id, conditions, api_params):
        """
        生成MDI接口模拟数据
        
        Args:
            mdi_id: MDI ID
            conditions: 查询条件
            api_params: API参数
        
        Returns:
            list: 模拟数据列表
        """
        idx_cd = conditions.get("idx_cd", [""])[0] if conditions.get("idx_cd") else ""
        idx_dt = conditions.get("idx_dt", ["2023-12-31"])[0] if conditions.get("idx_dt") else "2023-12-31"
        
        # 根据selectWD确定需要返回的字段
        select_wd = api_params.get("selectWD", "")
        
        # 构建基础数据
        data_item = {
            "idx_name": f"测试指标_{idx_cd}",
            "idx_cd": idx_cd,
            "idx_dt": idx_dt
        }
        
        # 根据selectWD添加对应字段
        if "idy_name" in select_wd:
            idy_cd = conditions.get("idy_cd", ["HY001"])[0] if conditions.get("idy_cd") else "HY001"
            data_item["idy_name"] = "测试行业"
            data_item["idy_cd"] = idy_cd
        
        if "cust_scale_name" in select_wd:
            cust_scale = conditions.get("cust_scale_name", ["小型"])[0] if conditions.get("cust_scale_name") else "小型"
            data_item["cust_scale_name"] = cust_scale
        
        if "kq_name" in select_wd:
            kq_cd = conditions.get("kq_cd", ["KQ001"])[0] if conditions.get("kq_cd") else "KQ001"
            data_item["kq_name"] = "测试客群"
            data_item["kq_cd"] = kq_cd
        
        if "bank_name" in select_wd:
            bank_cd = conditions.get("bank_cd", ["BANK001"])[0] if conditions.get("bank_cd") else "BANK001"
            data_item["bank_name"] = "测试银行"
            data_item["bank_cd"] = bank_cd
        
        if "branch_name" in select_wd:
            branch_cd = conditions.get("branch_cd", ["BR001"])[0] if conditions.get("branch_cd") else "BR001"
            data_item["branch_name"] = "测试分行"
            data_item["branch_cd"] = branch_cd
        
        if "report_type" in select_wd:
            report_type = conditions.get("report_type", ["月报"])[0] if conditions.get("report_type") else "月报"
            data_item["report_type"] = report_type
        
        # 添加指标值
        data_item[mdi_id] = "1234567.89"
        
        return [data_item]
    
    def _generate_ggxx_mock_data(self, index_id, query_conditions):
        """
        生成安鲸接口模拟数据
        
        Args:
            index_id: 指标ID
            query_conditions: 查询条件
        
        Returns:
            list: 模拟数据列表
        """
        idx_cd = query_conditions.get("idx_cd", index_id)
        idx_dt = query_conditions.get("idx_dt", "2023-12-31")
        branch_cd = query_conditions.get("branch_cd", "BR001")
        
        return [{
            "idx_name": f"管会指标_{idx_cd}",
            "idx_cd": idx_cd,
            "branch_name": "测试分行",
            "branch_cd": branch_cd,
            "idx_dt": idx_dt,
            index_id: "5678.90"
        }]

