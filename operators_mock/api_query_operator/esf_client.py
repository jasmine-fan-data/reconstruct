# -*- coding: utf-8 -*-

"""
ESF接口客户端封装
Mock实现，返回模拟数据
"""

import json
from log import logger
from response import ESFStatusCode, ESFStatusMessage


class ESFClient:
    """ESF接口客户端"""
    
    def __init__(self, esf_config):
        """
        初始化ESF客户端
        
        Args:
            esf_config: ESF配置信息，包含url_esf、sys_code、sys2_code、rule_name、token
        """
        self.url_esf = esf_config.get("url_esf", "")
        self.sys_code = esf_config.get("sys_code", "")
        self.sys2_code = esf_config.get("sys2_code", "")
        self.rule_name = esf_config.get("rule_name", "")
        self.token = esf_config.get("token", "")
    
    def call_mdi_api(self, mdi_params, emp_id, global_seq_no=""):
        """
        调用MDI接口
        
        Args:
            mdi_params: MDI接口参数
            emp_id: 员工ID
            global_seq_no: 全局序列号（用于追踪）
        
        Returns:
            tuple: (response_data, status_code)
        """
        logger.info(f"[ESF Mock] 调用MDI接口，mdiId: {mdi_params.get('mdiId')}, emp_id: {emp_id}")
        logger.debug(f"[ESF Mock] MDI参数: {json.dumps(mdi_params, ensure_ascii=False)}")
        
        # Mock数据：根据不同的mdiId返回不同的模拟数据
        mdi_id = mdi_params.get("mdiId", "")
        where_param = mdi_params.get("whereParam", "")
        
        # 模拟数据库中的指标数据
        mock_data = self._generate_mock_data(mdi_id, where_param)
        
        # 模拟不同的返回场景
        if "NO_PERMISSION" in where_param:
            # 模拟无权限
            return {
                "msg": "无权限",
                "code": "2",
                "data": []
            }, ESFStatusCode.NO_PERMISSION
        
        elif "DATA_MISSING" in where_param:
            # 模拟数据缺失
            return {
                "msg": "数据未引入",
                "code": "201",
                "data": []
            }, ESFStatusCode.DATA_MISSING
        
        elif not mock_data:
            # 模拟无数据
            return {
                "msg": "未查询到数据",
                "code": "201",
                "data": []
            }, ESFStatusCode.DATA_MISSING
        
        else:
            # 正常返回数据
            return {
                "msg": "success",
                "code": "200",
                "data": mock_data,
                "mdiIdGroup": [mdi_id]
            }, ESFStatusCode.SUCCESS
    
    def _generate_mock_data(self, mdi_id, where_param):
        """
        生成模拟数据
        
        Args:
            mdi_id: MDI ID
            where_param: 查询条件
        
        Returns:
            list: 模拟数据列表
        """
        # 解析where_param中的条件
        conditions = self._parse_where_param(where_param)
        
        # 根据不同场景生成数据
        if "cwfx" in mdi_id.lower() or mdi_id == "COCAZ00010013BA1001M":
            # 财务分析场景
            return self._generate_cwfx_data(mdi_id, conditions)
        elif "cwfxkq" in mdi_id.lower():
            # 财务客群场景
            return self._generate_cwfxkq_data(mdi_id, conditions)
        elif "tj_ty" in mdi_id.lower():
            # 同业场景
            return self._generate_tj_ty_data(mdi_id, conditions)
        elif "ncma" in mdi_id.lower():
            # 管会场景
            return self._generate_ncma_data(mdi_id, conditions)
        elif "jg" in mdi_id.lower():
            # 监管场景
            return self._generate_jg_data(mdi_id, conditions)
        else:
            # 默认财务分析数据
            return self._generate_cwfx_data(mdi_id, conditions)
    
    def _parse_where_param(self, where_param):
        """解析查询条件"""
        conditions = {}
        if not where_param:
            return conditions
        
        # 简单解析：idx_cd='xxx' AND idy_cd='yyy'
        parts = where_param.split(" AND ")
        for part in parts:
            if "=" in part:
                key_value = part.split("=")
                if len(key_value) == 2:
                    key = key_value[0].strip()
                    value = key_value[1].strip().strip("'\"")
                    conditions[key] = value
        
        return conditions
    
    def _generate_cwfx_data(self, mdi_id, conditions):
        """生成财务分析场景数据"""
        idx_cd = conditions.get("idx_cd", "COCAZ00010013BA1001M_001")
        idy_cd = conditions.get("idy_cd", "HY001")
        idx_dt = conditions.get("idx_dt", "2023-12-31")
        
        # 支持多个指标ID
        idx_cd_list = idx_cd.split(",") if "," in idx_cd else [idx_cd]
        
        data = []
        for i, idx_cd_item in enumerate(idx_cd_list):
            data.append({
                "idx_name": f"指标{i+1}",
                "idx_cd": idx_cd_item.strip(),
                "idy_name": "零售业",
                "idy_cd": idy_cd,
                "idx_dt": idx_dt,
                mdi_id: str(1234567.89 * (i + 1))
            })
        
        return data
    
    def _generate_cwfxkq_data(self, mdi_id, conditions):
        """生成财务客群场景数据"""
        return [{
            "idx_name": "客群指标",
            "idx_cd": conditions.get("idx_cd", "KQ001"),
            "kq_name": "某客群",
            "kq_cd": conditions.get("kq_cd", "KQ001"),
            "idx_dt": conditions.get("idx_dt", "2023-12-31"),
            mdi_id: "888888.88"
        }]
    
    def _generate_tj_ty_data(self, mdi_id, conditions):
        """生成同业场景数据"""
        return [{
            "idx_name": "同业指标",
            "idx_cd": conditions.get("idx_cd", "TY001"),
            "bank_name": "某银行",
            "bank_cd": conditions.get("bank_cd", "BANK001"),
            "idx_dt": conditions.get("idx_dt", "2023-12-31"),
            mdi_id: "999999.99"
        }]
    
    def _generate_ncma_data(self, mdi_id, conditions):
        """生成管会场景数据"""
        return [{
            "idx_name": "管会指标",
            "idx_cd": conditions.get("idx_cd", "NCMA001"),
            "branch_name": "某分行",
            "branch_cd": conditions.get("branch_cd", "BR001"),
            "idx_dt": conditions.get("idx_dt", "2023-12-31"),
            mdi_id: "777777.77"
        }]
    
    def _generate_jg_data(self, mdi_id, conditions):
        """生成监管场景数据"""
        return [{
            "idx_name": "监管指标",
            "idx_cd": conditions.get("idx_cd", "JG001"),
            "report_type": "某报表",
            "idx_dt": conditions.get("idx_dt", "2023-12-31"),
            mdi_id: "666666.66"
        }]

