# -*- coding: utf-8 -*-
"""parameter_normalizer_1_0_0 测试样例

Run: uv run python operators_mock/parameter_normalizer_1_0_0/test_cases.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from main import run  # noqa: E402

# ---------- Mock 固定数据（满足 README 必填字段） ----------

EMP_ID = "12056243"

VECTOR_STORE = {
    "TRS_DATABASE_HOSTS": "http://21.64.192.161:5555;http://21.64.192.114:5555;http://21.64.192.80:5555;http://21.64.192.60:5555;http://21.64.192.27:5555;http://21.64.192.52:5555",
    "TRS_DATABASE_DB": "idx",
    "TRS_DATABASE_LICENSE": "Tq43M5w5iW+QmcQzrO6XydI5c2zuJ7PRLRCHtKK5LBcmFGBG3fey9H7VRHnYkTEjF08x1omcHtweQNhLnL8P7qVk3ZBK3HZsy4YzL8OCm0NVoYXlO/N57mbOtK7/Jlsh"
}

EMBEDDING_SERVICE = {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "urn:/AIIfcCptyGtwStmSvc",
    "ApiName": "bge-m3-fengxian-new"
}

DEFAULT_INDEX_CONFIG = [
    {"index_name": "llm_3a40ff357a024b7e9896e1a5c51cafbd", "top_k": 5},
]


def _make_metadata(unit: str = "元") -> dict:
    """生成 mapped_indices.metadata 通用元数据。"""
    return {
        "statis_dt": "20250711",
        "knowledge_type": "INDEX",
        "doc_id": "MOCK_DOC_ID",
        "doc_name": "Mock 元数据",
        "is_valid": "1",
        "label_1_name": "Mock 场景",
        "label_1_id": "mock_scene",
        "label_2_name": "Mock 类别",
        "label_2_id": "MOCK",
        "label_3_name": "None",
        "label_3_id": "None",
        "label_4_name": "None",
        "label_4_id": "None",
        "knowledge_id": "mock_kid",
        "knowledge_content": "mock content",
        "knowledge_sup": "mock sup",
        "knowledge_scope": "None",
        "search_method": "MDI",
        "data_source": "财报分析",
        "dep_name": "总行数管",
        "backup_field1": unit,
        "backup_field2": "None",
        "backup_field3": "None",
        "backup_field4": "None",
        "backup_field5": "None",
    }


def _mapped(kpi_name: str, kpi_id: str, scene: str = "cwfx_index", unit: str = "元") -> dict:
    """构造单个 mapped_indices 元素。"""
    return {
        "kpi_name": kpi_name,
        "kpi_id": kpi_id,
        "scene": scene,
        "scene_name": "Mock 口径",
        "score": 0.95,
        "metadata": _make_metadata(unit),
    }


def _make_input(
    function_params,
    mapped_indices,
    *,
    emp_id=None,
    vector_store=None,
    index_config=None,
    embedding_service=None,
):
    """构造完整输入，减少重复。"""
    return {
        "function_params": function_params,
        "mapped_indices": mapped_indices,
        "emp_id": emp_id if emp_id is not None else EMP_ID,
        "vector_store": vector_store if vector_store is not None else VECTOR_STORE,
        "index_config": index_config if index_config is not None else DEFAULT_INDEX_CONFIG,
        "embedding_service": embedding_service if embedding_service is not None else EMBEDDING_SERVICE,
    }


def _fp(function: str, scene: str, args: dict) -> dict:
    """构造单个 function_params 元素，arguments 序列化为 JSON 字符串。"""
    return {
        "function": function,
        "arguments": json.dumps(args, ensure_ascii=False),
        "scene": scene,
    }


# ---------- 15 条测试样例 ----------

test_cases = [
    # ==================== 单场景正常路径 ====================

    # 1. README 示例 — 财务分析客群（cwfxkq_index）
    _make_input(
        function_params=[
            _fp("get_index_cwfxkq", "cwfxkq_index", {
                "kpi_name": ["流动资产周转率客群均值"],
                "hy_name": ["通用设备制造业"],
                "cust_scale_name": ["中型", "小型"],
                "statis_dt": "20231231",
                "index_value_n": "",
                "orderBy": "",
                "limit": "",
                "meter": "无",
            }),
        ],
        mapped_indices=[_mapped("流动资产周转率客群均值", "gd3c1762d0", "cwfxkq_index")],
    ),

    # 2. 财务分析行业（cwfx_index）— 多行业多指标
    _make_input(
        function_params=[
            _fp("get_index_cwfx", "cwfx_index", {
                "kpi_name": ["营业利润", "营业收入"],
                "hy_name": ["通用设备制造业", "汽车制造业"],
                "statis_dt": "20231231",
                "orderBy": "",
                "limit": "",
            }),
        ],
        mapped_indices=[
            _mapped("营业利润", "kpi_yyyl_001", "cwfx_index", "万元"),
            _mapped("营业收入", "kpi_yysr_001", "cwfx_index", "万元"),
        ],
    ),

    # 3. 同业银行（tj_ty_index）— 多银行 + 分行
    _make_input(
        function_params=[
            _fp("get_index_tj_ty", "tj_ty_index", {
                "kpi_name": ["存贷款规模"],
                "bank_name": ["工商银行", "建设银行", "农业银行"],
                "branch_name": ["上海分行"],
                "statis_dt": "20240331",
                "orderBy": "",
                "limit": "10",
            }),
        ],
        mapped_indices=[_mapped("存贷款规模", "kpi_cdkgm_001", "tj_ty_index", "亿元")],
    ),

    # 4. 内部经营 ncma_index — 走 ggxx 接口
    _make_input(
        function_params=[
            _fp("get_index_ncma", "ncma_index", {
                "kpi_name": ["营业收入"],
                "branch_name": ["浦东支行"],
                "department": ["公司金融部"],
                "statis_dt": "20240630",
                "limit": "50",
            }),
        ],
        mapped_indices=[_mapped("营业收入", "kpi_yysr_002", "ncma_index", "万元")],
    ),

    # 5. 监管报送（jg_index）— 含 report_type
    _make_input(
        function_params=[
            _fp("get_index_jg", "jg_index", {
                "kpi_name": ["资本充足率"],
                "report_type": "monthly",
                "statis_dt": "20240131",
            }),
        ],
        mapped_indices=[_mapped("资本充足率", "kpi_zbczl_001", "jg_index", "%")],
    ),

    # ==================== 多场景批量 ====================

    # 6. 多场景批量混合 — cwfx + cwfxkq + tj_ty 同时调用
    _make_input(
        function_params=[
            _fp("get_index_cwfx", "cwfx_index", {
                "kpi_name": ["净利润"],
                "hy_name": ["医药制造业"],
                "statis_dt": "20231231",
            }),
            _fp("get_index_cwfxkq", "cwfxkq_index", {
                "kpi_name": ["流动资产周转率客群均值"],
                "cust_scale_name": ["大型"],
                "statis_dt": "20231231",
            }),
            _fp("get_index_tj_ty", "tj_ty_index", {
                "kpi_name": ["存贷款规模"],
                "bank_name": ["招商银行"],
                "statis_dt": "20231231",
            }),
        ],
        mapped_indices=[
            _mapped("净利润", "kpi_jlr_001", "cwfx_index"),
            _mapped("流动资产周转率客群均值", "gd3c1762d0", "cwfxkq_index"),
            _mapped("存贷款规模", "kpi_cdkgm_001", "tj_ty_index"),
        ],
    ),

    # 7. 同场景多函数（同 cwfx_index 多个查询拼装）
    _make_input(
        function_params=[
            _fp("get_index_cwfx", "cwfx_index", {
                "kpi_name": ["营业利润行业均值"],
                "hy_name": ["通用设备制造业"],
                "statis_dt": "20221231",
            }),
            _fp("get_index_cwfx", "cwfx_index", {
                "kpi_name": ["营业利润行业均值"],
                "hy_name": ["汽车制造业"],
                "statis_dt": "20231231",
            }),
        ],
        mapped_indices=[_mapped("营业利润行业均值", "kpi_yylyhy_001", "cwfx_index")],
    ),

    # ==================== 参数格式兼容 ====================

    # 8. arguments 中的 hy_name / kpi_name 使用逗号分隔字符串而非 list
    _make_input(
        function_params=[
            _fp("get_index_cwfx", "cwfx_index", {
                "kpi_name": "营业利润,营业收入",
                "hy_name": "通用设备制造业,医药制造业",
                "statis_dt": "20231231",
            }),
        ],
        mapped_indices=[
            _mapped("营业利润", "kpi_yyyl_001", "cwfx_index"),
            _mapped("营业收入", "kpi_yysr_001", "cwfx_index"),
        ],
    ),

    # 9. mapped_indices 未覆盖 — 走 fallback 生成 KPI_xxxx Mock ID
    _make_input(
        function_params=[
            _fp("get_index_cwfxkq", "cwfxkq_index", {
                "kpi_name": ["不良贷款率"],
                "cust_scale_name": ["小微"],
                "statis_dt": "20240630",
            }),
        ],
        mapped_indices=[_mapped("某占位指标", "kpi_placeholder_001", "cwfx_index")],
    ),

    # ==================== 日期标准化 ====================

    # 10. 日期非法 — 9月31日触发自动修正为 9月30日
    _make_input(
        function_params=[
            _fp("get_index_cwfx", "cwfx_index", {
                "kpi_name": ["营业利润"],
                "hy_name": ["通用设备制造业"],
                "statis_dt": "20230931",
            }),
        ],
        mapped_indices=[_mapped("营业利润", "kpi_yyyl_001", "cwfx_index")],
    ),

    # 11. 日期为空 — 应回退到上月末
    _make_input(
        function_params=[
            _fp("get_index_cwfx", "cwfx_index", {
                "kpi_name": ["净利润"],
                "hy_name": ["医药制造业"],
                "statis_dt": "",
            }),
        ],
        mapped_indices=[_mapped("净利润", "kpi_jlr_001", "cwfx_index")],
    ),

    # 12. 日期含逗号多日期 — 应仅保留合法日期，非法 13 月被剔除
    _make_input(
        function_params=[
            _fp("get_index_cwfxkq", "cwfxkq_index", {
                "kpi_name": ["流动资产周转率客群均值"],
                "cust_scale_name": ["中型"],
                "statis_dt": "20231231,20231301",
            }),
        ],
        mapped_indices=[_mapped("流动资产周转率客群均值", "gd3c1762d0", "cwfxkq_index")],
    ),

    # ==================== 异常 / 边界 ====================

    # 13. function_params 为空 — 触发 PARAM_FAIL
    _make_input(
        function_params=[],
        mapped_indices=[_mapped("营业利润", "kpi_yyyl_001", "cwfx_index")],
    ),

    # 14. emp_id 为空 — 触发 PARAM_FAIL
    _make_input(
        function_params=[
            _fp("get_index_cwfx", "cwfx_index", {
                "kpi_name": ["营业利润"],
                "hy_name": ["通用设备制造业"],
                "statis_dt": "20231231",
            }),
        ],
        mapped_indices=[_mapped("营业利润", "kpi_yyyl_001", "cwfx_index")],
        emp_id="",
    ),

    # 15. arguments 是非法 JSON 字符串 — _parse_arguments 容错回落，args 视为空
    _make_input(
        function_params=[
            {
                "function": "get_index_cwfx",
                "arguments": "{not a valid json",
                "scene": "cwfx_index",
            },
        ],
        mapped_indices=[_mapped("营业利润", "kpi_yyyl_001", "cwfx_index")],
    ),
]

# 测试用例描述（用于输出展示）
test_descriptions = [
    "cwfxkq_index 财务分析客群（README 示例） — kpi+hy+客群+日期",
    "cwfx_index 财务分析行业 — 多指标多行业",
    "tj_ty_index 同业银行 — 多银行 + 分行",
    "ncma_index 内部经营 — 走 ggxx 接口",
    "jg_index 监管报送 — 含 report_type",
    "多场景批量混合 — cwfx+cwfxkq+tj_ty",
    "同场景多函数 — cwfx_index 同指标跨年/跨行业",
    "arguments 兼容性 — kpi_name/hy_name 使用逗号分隔字符串",
    "fallback 路径 — mapped_indices 未覆盖触发 Mock ID 生成",
    "日期非法修正 — 9月31日 → 9月30日",
    "日期为空 — 自动回退上月末",
    "日期含逗号多日期 — 剔除非法 13 月，保留合法日期",
    "异常：function_params 为空 — 触发 PARAM_FAIL",
    "异常：emp_id 为空 — 触发 PARAM_FAIL",
    "边界：arguments 非法 JSON — 容错回落为空 args",
]


if __name__ == "__main__":
    for i, (case, desc) in enumerate(zip(test_cases, test_descriptions), 1):
        print(f"\n{'=' * 60}")
        print(f"[{i}/{len(test_cases)}] {desc}")
        print(f"{'=' * 60}")

        result = run(case)
        code = result.get("code", "?")
        data = result.get("data", {}) or {}
        api_requests = data.get("api_requests", [])
        entities_mapping = data.get("entities_mapping", "")

        print(f"code={code}, api_requests 数量={len(api_requests)}")

        if code != 200:
            print(f"  msg: {result.get('msg', '')}")
            continue

        for j, req in enumerate(api_requests):
            print(f"  [{j+1}] function={req.get('function')}, "
                  f"scene={req.get('scene')}, request_type={req.get('request_type')}")
            try:
                api_params = json.loads(req.get("api_params", "{}"))
                # 简化输出 whereParam（也是 JSON 字符串）
                if isinstance(api_params.get("whereParam"), str):
                    try:
                        api_params["whereParam"] = json.loads(api_params["whereParam"])
                    except json.JSONDecodeError:
                        pass
                print(f"      api_params: {json.dumps(api_params, ensure_ascii=False)}")
            except json.JSONDecodeError:
                print(f"      api_params(raw): {req.get('api_params')}")

        if entities_mapping:
            try:
                em = json.loads(entities_mapping)
                summary = {k: len(v) for k, v in em.items() if v}
                if summary:
                    print(f"  entities_mapping 实体数: {summary}")
            except json.JSONDecodeError:
                pass
