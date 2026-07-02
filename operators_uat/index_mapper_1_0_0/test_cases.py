# -*- coding: utf-8 -*-
"""index_mapper_1_0_0 测试样例

Run: uv run python operators_mock/index_mapper_1_0_0/test_cases.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from main import run  # noqa: E402

# ---------- Mock 固定数据（在 mock 环境下用不到，仅满足校验） ----------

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

RERANK_SERVICE = {
    "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
    "SourceSysId": "05600004",
    "ConsumerId": "10890001",
    "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
    "ServiceAction": "urn:/AIIfcCptyGtwStmSvc",
    "ApiName": "bge-rerank-fengxian-new"
}

DEFAULT_INDEX_CONFIG = [
    {"index_name": "llm_3a40ff357a024b7e9896e1a5c51cafbd", "top_k": 10},
]


def _make_input(
    kpi_names,
    *,
    index_config=None,
    rerank_num=None,
    retrieval_score=None,
    emp_id=None,
    vector_store=None,
    embedding_service=None,
    rerank_service=None,
):
    """构造完整输入，减少重复。"""
    inp = {
        "kpi_name": kpi_names,
        "emp_id": emp_id or EMP_ID,
        "vector_store": vector_store or VECTOR_STORE,
        "embedding_service": embedding_service or EMBEDDING_SERVICE,
        "rerank_service": rerank_service or RERANK_SERVICE,
        "index_config": index_config or DEFAULT_INDEX_CONFIG,
    }
    if rerank_num is not None:
        inp["rerank_num"] = rerank_num
    if retrieval_score is not None:
        inp["retrieval_score"] = retrieval_score
    return inp


# ---------- 15 条测试样例 ----------

test_cases = [
    # ==================== 正常映射场景 ====================

    # 1. 单个指标 — 精确匹配预定义知识库 (cwfx_index 场景)
    _make_input([{"item": "营业利润行业均值"}]),

    # 2. 两个指标 — README 示例输入，验证多指标批量映射
    _make_input([{"item": "营业利润"}, {"item": "营业收入"}]),

    # 3. 单个指标 — 匹配"净利润" (cwfx_index 利润类)
    _make_input([{"item": "净利润"}]),

    # 4. 单个指标 — 匹配"总资产" (cwfx_index 资产类)
    _make_input([{"item": "总资产"}]),

    # 5. 跨场景指标 — "资本充足率" (jg_index 监管指标)
    _make_input([{"item": "资本充足率"}]),

    # 6. 跨场景指标 — "存贷款规模" (tj_ty_index 同业指标)
    _make_input([{"item": "存贷款规模"}]),

    # 7. 内部经营指标 — "营业收入" 可匹配 ncma_index 场景
    _make_input(
        [{"item": "营业收入"}],
        index_config=[{"index_name": "llm_3a40ff357a024b7e9896e1a5c51cafbd", "top_k": 3}],
    ),

    # 8. 多指标覆盖多场景 — 同时查"净利润"+"资本充足率"+"存贷款规模"
    _make_input([
        {"item": "净利润"},
        {"item": "资本充足率"},
        {"item": "存贷款规模"},
    ]),

    # 9. 未预定义的指标
    _make_input([{"item": "不良贷款率"}]),

    # 10. 客群指标 — 匹配"营业收入行业均值（行内客户）" (cwfxkq_index)
    _make_input([{"item": "营业收入行业均值（行内客户）"}]),

    # ==================== 参数变化场景 ====================

    # 11. 调低 retrieval_score 阈值 — 更多低分结果通过过滤
    _make_input(
        [{"item": "流动资产周转率"}],
        retrieval_score=0.3,
    ),

    # 12. 调高 retrieval_score 阈值 — 可能过滤掉所有结果
    _make_input(
        [{"item": "流动资产周转率"}],
        retrieval_score=0.99,
    ),

    # 13. 调小 rerank_num — 只取 top 1
    _make_input(
        [{"item": "营业利润"}, {"item": "营业收入"}],
        rerank_num=1,
    ),

    # 14. kpi_name 使用纯字符串而非 dict 格式 — 验证兼容性
    _make_input(["营业利润行业均值", "总资产"]),

    # ==================== 异常/边界场景 ====================

    # 15. kpi_name 中混入空字符串 — 应自动跳过，仅处理有效项
    _make_input([{"item": "营业利润行业均值"}, {"item": ""}, {"item": "  "}]),
]

# 测试用例描述（用于输出展示）
test_descriptions = [
    "单指标精确匹配 — 营业利润行业均值",
    "双指标批量映射 — 营业利润 + 营业收入",
    "利润类指标 — 净利润",
    "资产类指标 — 总资产",
    "监管指标场景 — 资本充足率 (jg_index)",
    "同业指标场景 — 存贷款规模 (tj_ty_index)",
    "指定单索引 — 营业收入 (ncma_index)",
    "多指标跨场景 — 净利润+资本充足率+存贷款规模",
    "未预定义指标 — 不良贷款率 ",
    "客群指标精确匹配 — 营业收入行业均值（行内客户）",
    "低阈值 retrieval_score=0.3 — 更多结果通过",
    "高阈值 retrieval_score=0.99 — 可能无结果",
    "rerank_num=1 — 每个指标只取 top1",
    "纯字符串 kpi_name — 兼容非 dict 格式",
    "混入空字符串 — 跳过无效项仅处理有效指标",
]


if __name__ == "__main__":
    for i, (case, desc) in enumerate(zip(test_cases, test_descriptions), 1):
        print(f"\n{'=' * 60}")
        print(f"[{i}/{len(test_cases)}] {desc}")
        print(f"{'=' * 60}")

        result = run(case)
        code = result.get("code", "?")
        mapped = result.get("data", {}).get("mapped_indices", [])
        print(f"code={code}, mapped_indices 数量={len(mapped)}")
        for j, m in enumerate(mapped):
            print(f"  [{j+1}] kpi_name={m['kpi_name']}, kpi_id={m['kpi_id']}, "
                  f"scene={m['scene']}, score={m['score']:.4f}")

        if code != 200:
            print(f"  msg: {result.get('msg', '')}")
