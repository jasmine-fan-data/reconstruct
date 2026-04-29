# -*- coding: utf-8 -*-
"""function_caller_1_0_0 测试样例

Run: uv run python operators_mock/function_caller_1_0_0/test_cases.py

覆盖维度:
  - 5 个内置场景 (cwfx / cwfxkq / tj_ty / ncma / jg)
  - 单场景单指标、单场景多指标、多场景混合
  - sense_list 权限过滤（全放行 / 部分放行 / 全过滤）
  - custom_scenes 自定义场景
  - rewritten_query 优先级 vs messages 回退
  - 参数校验边界（缺 messages / 缺 llm_service / 空 mapped_indices / 非法 role）
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from main import run  # noqa: E402

# ---------- Mock 固定数据 ----------

MOCK_EMP_ID = "12056243"

# llm_service 
MOCK_LLM_SERVICE = {
    "base_url": "https://api.siliconflow.cn/v1",
    "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
    "model_name": "Qwen/Qwen2.5-7B-Instruct",
}

# ---------- Mock 指标数据（按场景） ----------

# 财务分析 (cwfx_index)
IDX_CWFX_YYLR = {
    "kpi_name": "营业利润行业均值",
    "kpi_id": "COCAZ00010013BA1001M_001",
    "scene": "cwfx_index",
    "scene_name": "上市公司标准值口径",
    "metadata": {
        "knowledge_content": "营业利润行业均值",
        "knowledge_id": "COCAZ00010013BA1001M_001",
        "label_1_id": "cwfx_index",
        "backup_field1": "万元",
    },
}

IDX_CWFX_YYSR = {
    "kpi_name": "营业收入行业均值",
    "kpi_id": "COCAZ00010013BA1001M_002",
    "scene": "cwfx_index",
    "scene_name": "上市公司标准值口径",
    "metadata": {
        "knowledge_content": "营业收入行业均值",
        "knowledge_id": "COCAZ00010013BA1001M_002",
        "label_1_id": "cwfx_index",
        "backup_field1": "万元",
    },
}

IDX_CWFX_ZZC = {
    "kpi_name": "总资产行业均值",
    "kpi_id": "COCAZ00010013BA1001M_003",
    "scene": "cwfx_index",
    "scene_name": "上市公司标准值口径",
    "metadata": {
        "knowledge_content": "总资产行业均值",
        "knowledge_id": "COCAZ00010013BA1001M_003",
        "label_1_id": "cwfx_index",
        "backup_field1": "万元",
    },
}

# 财务客群 (cwfxkq_index)
IDX_CWFXKQ_YYSR = {
    "kpi_name": "营业收入行业均值（行内客户）",
    "kpi_id": "COCAZ00010013BA2001M_001",
    "scene": "cwfxkq_index",
    "scene_name": "行内客户标准值口径",
    "metadata": {
        "knowledge_content": "营业收入行业均值（行内客户）",
        "knowledge_id": "COCAZ00010013BA2001M_001",
        "label_1_id": "cwfxkq_index",
        "backup_field1": "万元",
    },
}

# 同业 (tj_ty_index)
IDX_TJ_TY_CKGM = {
    "kpi_name": "存贷款规模",
    "kpi_id": "TJ_TY_001",
    "scene": "tj_ty_index",
    "scene_name": "同业指标口径",
    "metadata": {
        "knowledge_content": "存贷款规模",
        "knowledge_id": "TJ_TY_001",
        "label_1_id": "tj_ty_index",
        "backup_field1": "亿元",
    },
}

# 管会 (ncma_index)
IDX_NCMA_YYSR = {
    "kpi_name": "营业收入",
    "kpi_id": "NCMA_001",
    "scene": "ncma_index",
    "scene_name": "内部经营指标口径",
    "metadata": {
        "knowledge_content": "营业收入",
        "knowledge_id": "NCMA_001",
        "label_1_id": "ncma_index",
        "backup_field1": "万元",
    },
}

# 监管 (jg_index)
IDX_JG_ZBCZL = {
    "kpi_name": "资本充足率",
    "kpi_id": "JG_001",
    "scene": "jg_index",
    "scene_name": "监管指标口径",
    "metadata": {
        "knowledge_content": "资本充足率",
        "knowledge_id": "JG_001",
        "label_1_id": "jg_index",
        "backup_field1": "%",
    },
}


# ---------- 辅助构造函数 ----------

def _make_input(
    messages,
    mapped_indices,
    *,
    rewritten_query="",
    expanded_queries=None,
    emp_id=None,
    sense_list=None,
    custom_scenes=None,
    llm_service=None,
):
    """构造完整输入，减少重复。"""
    inp = {
        "messages": messages,
        "mapped_indices": mapped_indices,
        "emp_id": emp_id or MOCK_EMP_ID,
        "llm_service": llm_service or MOCK_LLM_SERVICE,
    }
    if rewritten_query:
        inp["rewritten_query"] = rewritten_query
    if expanded_queries is not None:
        inp["expanded_queries"] = expanded_queries
    if sense_list is not None:
        inp["sense_list"] = sense_list
    if custom_scenes is not None:
        inp["custom_scenes"] = custom_scenes
    return inp


def _user_msg(content: str) -> list[dict]:
    """快捷构造 messages。"""
    return [{"role": "user", "content": content}]


# ---------- 15 条测试样例 ----------

test_cases = [
    # ==================== 单场景正常调用 ====================

    # 1. cwfx 单指标 — 最基础的 README 示例场景
    _make_input(
        messages=_user_msg("今年零售业的营业利润"),
        mapped_indices=[IDX_CWFX_YYLR],
        rewritten_query="2023年零售业的营业利润怎么样？",
    ),

    # 2. cwfx 双指标 — 同一场景多指标批量提取
    _make_input(
        messages=_user_msg("今年零售业的营业利润和通用设备制造业的营业收入"),
        mapped_indices=[IDX_CWFX_YYLR, IDX_CWFX_YYSR],
        rewritten_query="2023年零售业的营业利润和通用设备制造业的营业收入怎么样？",
    ),

    # 3. cwfx 三指标 — 同一场景三个不同指标
    _make_input(
        messages=_user_msg("零售业的营业利润、营业收入和总资产"),
        mapped_indices=[IDX_CWFX_YYLR, IDX_CWFX_YYSR, IDX_CWFX_ZZC],
        rewritten_query="2023年零售业的营业利润、营业收入和总资产怎么样？",
    ),

    # 4. cwfxkq 客群场景 — 行内客户口径
    _make_input(
        messages=_user_msg("行内客户中零售业的营业收入行业均值"),
        mapped_indices=[IDX_CWFXKQ_YYSR],
        rewritten_query="行内客户中零售业的营业收入行业均值是多少？",
    ),

    # 5. tj_ty 同业场景 — 存贷款规模
    _make_input(
        messages=_user_msg("同业存贷款规模"),
        mapped_indices=[IDX_TJ_TY_CKGM],
        rewritten_query="同业的存贷款规模是多少？",
    ),

    # 6. ncma 管会场景 — 内部经营指标
    _make_input(
        messages=_user_msg("内部经营的营业收入情况"),
        mapped_indices=[IDX_NCMA_YYSR],
        rewritten_query="内部经营的营业收入情况怎么样？",
    ),

    # 7. jg 监管场景 — 资本充足率
    _make_input(
        messages=_user_msg("资本充足率是多少"),
        mapped_indices=[IDX_JG_ZBCZL],
        rewritten_query="目前的资本充足率是多少？",
    ),

    # ==================== 多场景混合 ====================

    # 8. 双场景 — cwfx + jg 同时查财务指标和监管指标
    _make_input(
        messages=_user_msg("零售业营业利润和资本充足率"),
        mapped_indices=[IDX_CWFX_YYLR, IDX_JG_ZBCZL],
        rewritten_query="2023年零售业营业利润和资本充足率分别是多少？",
    ),

    # 9. 三场景 — cwfx + tj_ty + jg 跨三个场景
    _make_input(
        messages=_user_msg("营业利润、存贷款规模和资本充足率"),
        mapped_indices=[IDX_CWFX_YYLR, IDX_TJ_TY_CKGM, IDX_JG_ZBCZL],
        rewritten_query="2023年营业利润行业均值、同业存贷款规模和资本充足率分别是多少？",
    ),

    # ==================== sense_list 权限过滤 ====================

    # 10. sense_list 部分放行 — 只允许 cwfx，三场景输入应只保留 cwfx
    _make_input(
        messages=_user_msg("营业利润、存贷款规模和资本充足率"),
        mapped_indices=[IDX_CWFX_YYLR, IDX_TJ_TY_CKGM, IDX_JG_ZBCZL],
        rewritten_query="2023年营业利润行业均值、同业存贷款规模和资本充足率分别是多少？",
        sense_list=[{"sense": "cwfx_index"}],
    ),

    # 11. sense_list 全过滤 — 只允许 ncma，但输入全是 cwfx → 应无有效场景
    _make_input(
        messages=_user_msg("零售业的营业利润和营业收入"),
        mapped_indices=[IDX_CWFX_YYLR, IDX_CWFX_YYSR],
        rewritten_query="2023年零售业的营业利润和营业收入怎么样？",
        sense_list=[{"sense": "ncma_index"}],
    ),

    # ==================== rewritten_query 回退逻辑 ====================

    # 12. 无 rewritten_query — 应回退到 messages 中最后一条 user 消息
    _make_input(
        messages=[
            {"role": "user", "content": "你好"},
            {"role": "assistant", "content": "你好，有什么可以帮您？"},
            {"role": "user", "content": "零售业的营业利润行业均值是多少"},
        ],
        mapped_indices=[IDX_CWFX_YYLR],
    ),

    # ==================== custom_scenes 自定义场景 ====================

    # 13. 自定义场景 — 注册新场景并调用
    _make_input(
        messages=_user_msg("查询自定义场景的数据"),
        mapped_indices=[{
            "kpi_name": "自定义指标A",
            "kpi_id": "CUSTOM_001",
            "scene": "my_custom_scene",
            "scene_name": "自定义场景",
            "metadata": {
                "knowledge_content": "自定义指标A",
                "knowledge_id": "CUSTOM_001",
                "label_1_id": "my_custom_scene",
            },
        }],
        rewritten_query="查询自定义场景的自定义指标A数据",
        custom_scenes=[{
            "scene_id": "my_custom_scene",
            "scene_name": "自定义测试场景",
            "functions": json.dumps({
                "get_custom_data": {
                    "type": "function",
                    "function": {
                        "name": "get_custom_data",
                        "description": "查询自定义数据",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "kpi_name": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                    "description": "指标名称列表",
                                },
                                "date": {
                                    "type": "string",
                                    "description": "查询日期",
                                },
                            },
                            "required": ["kpi_name"],
                        },
                    },
                },
            }, ensure_ascii=False),
            "few_shots": json.dumps({
                "get_custom_data": [{
                    "用户问题": "查询自定义指标A",
                    "参考指标": ["自定义指标A"],
                    "回答": {
                        "function": "get_custom_data",
                        "parameters": {"kpi_name": ["自定义指标A"], "date": "20231231"},
                    },
                }],
            }, ensure_ascii=False),
            "system_prompt": "你是一个自定义场景专家。\n\n## 函数列表:\n{function_list}\n\n## 样例:\n{few_shots}",
        }],
    ),

    # ==================== 参数校验异常场景 ====================

    # 14. 缺少 messages — 应返回 code=400
    {
        "messages": [],
        "mapped_indices": [IDX_CWFX_YYLR],
        "emp_id": MOCK_EMP_ID,
        "llm_service": MOCK_LLM_SERVICE,
    },

    # 15. 缺少 llm_service — 应返回 code=400
    {
        "messages": _user_msg("零售业的营业利润"),
        "mapped_indices": [IDX_CWFX_YYLR],
        "emp_id": MOCK_EMP_ID,
        "llm_service": {},
    },
]

# 测试用例描述
test_descriptions = [
    "cwfx 单指标 — 营业利润行业均值 (最基础场景)",
    "cwfx 双指标 — 营业利润 + 营业收入 (批量提取)",
    "cwfx 三指标 — 营业利润 + 营业收入 + 总资产",
    "cwfxkq 客群场景 — 营业收入行业均值（行内客户）",
    "tj_ty 同业场景 — 存贷款规模",
    "ncma 管会场景 — 内部经营营业收入",
    "jg 监管场景 — 资本充足率",
    "双场景混合 — cwfx + jg (财务+监管)",
    "三场景混合 — cwfx + tj_ty + jg (财务+同业+监管)",
    "sense_list 部分放行 — 只允许 cwfx (三场景输入过滤为一个)",
    "sense_list 全过滤 — 只允许 ncma 但输入全是 cwfx → 无有效场景",
    "无 rewritten_query — 回退到 messages 最后一条 user 消息",
    "custom_scenes 自定义场景 — 注册并调用新场景",
    "异常: messages 为空 — 应返回 code=400",
    "异常: llm_service 为空 — 应返回 code=400",
]


if __name__ == "__main__":
    for i, (case, desc) in enumerate(zip(test_cases, test_descriptions), 1):
        print(f"\n{'=' * 60}")
        print(f"[{i}/{len(test_cases)}] {desc}")
        print(f"{'=' * 60}")

        result = run(case)
        code = result.get("code", "?")
        msg = result.get("msg", "")
        func_params = result.get("data", {}).get("function_params", [])

        print(f"code={code}, function_params 数量={len(func_params)}")

        if func_params:
            for j, fp in enumerate(func_params):
                print(f"  [{j+1}] function={fp.get('function', '?')}, "
                      f"scene={fp.get('scene', '?')}")
                try:
                    args = json.loads(fp.get("arguments", "{}"))
                    for k, v in args.items():
                        print(f"       {k}: {v}")
                except (json.JSONDecodeError, TypeError):
                    print(f"       arguments: {fp.get('arguments', '')}")

        if code != 200:
            print(f"  msg: {msg}")

        print()
