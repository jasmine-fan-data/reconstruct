# -*- coding: utf-8 -*-
"""entity_extractor_1_0_0 测试样例

Run: uv run python operators_mock/entity_extractor_1_0_0/test_cases.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from main import run  # noqa: E402

LLM_SERVICE = {
    "base_url": "https://api.siliconflow.cn/v1",
    "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
    "model_name": "Qwen/Qwen3-14B",
}

# ---------- 15 条测试样例 ----------

test_cases = [
    # 1. 单指标+具体年份+机构
    {
        "messages": [
            {"role": "user", "content": "2023年招商银行的营业收入"},
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
    # 2. 同一机构多指标
    {
        "messages": [
            {"role": "user", "content": "浦发银行的营业收入和净利润是多少"},
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
    # 3. 相对时间"上月"
    {
        "messages": [
            {"role": "user", "content": "上月我行的AUM是多少"},
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
    # 4. "去年"+行业+客群规模
    {
        "messages": [
            {"role": "user", "content": "去年零售业大型企业的存货周转率客群均值"},
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
    # 5. 上季度+区域+分行+单位亿元
    {
        "messages": [
            {"role": "user", "content": "上季度长三角地区苏州分行的营业利润，以亿元为单位"},
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
    # 6. 去年vs前年对比，statis_dt应含两个日期
    {
        "messages": [
            {"role": "user", "content": "去年和前年的营业收入分别是多少"},
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
    # 7. 省份+客群规模
    {
        "messages": [
            {"role": "user", "content": "江苏省中型企业的流动资产周转率客群均值"},
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
    # 8. 多区域+客群规模
    {
        "messages": [
            {"role": "user", "content": "东北地区和环渤海地区小型企业的不良贷款率"},
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
    # 9. 括号别名-指标拆分（个人金融资产规模 / AUM）
    {
        "messages": [
            {"role": "user", "content": "个人金融资产规模（AUM）上个月的数据怎么样"},
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
    # 10. 括号别名-机构拆分（我行 / 浦发银行）
    {
        "messages": [
            {"role": "user", "content": "我行（浦发银行）2024年第一季度的营业收入如何"},
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
    # 11. 括号是单位，不应计入kpi_name
    {
        "messages": [
            {"role": "user", "content": "浦发银行的营业收入（亿元）"},
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
    # 12. 多轮对话指代消解：第二轮"那去年的呢"，需继承上文实体
    {
        "messages": [
            {"role": "user", "content": "浦发银行上月的营业收入是多少"},
            {"role": "assistant", "content": "浦发银行上月营业收入为XXX亿元"},
            {"role": "user", "content": "那去年的呢"},
        ],
        "rewritten_query": "浦发银行去年的营业收入是多少",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
    # 13. 全维度覆盖：年+行业+双规模+区域+指标+单位
    {
        "messages": [
            {"role": "user", "content": "2023年通用设备制造业小型和中型企业在长三角地区的流动资产周转率客群均值，单位万元"},
        ],
        "rewritten_query": "2023年通用设备制造业小型和中型企业在长三角地区的流动资产周转率客群均值，单位万元",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
    # 14. 多分行+上月
    {
        "messages": [
            {"role": "user", "content": "南京分行和苏州分行上月的个人存款余额"},
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
    # 15. 无明确时间，应默认昨日
    {
        "messages": [
            {"role": "user", "content": "浦发银行的资产总额是多少"},
        ],
        "rewritten_query": "",
        "expanded_queries": [],
        "llm_service": LLM_SERVICE,
    },
]


if __name__ == "__main__":
    for i, case in enumerate(test_cases, 1):
        print(f"\n{'=' * 60}")
        print(f"[{i}/{len(test_cases)}] {case['messages'][-1]['content']}")
        print(f"{'=' * 60}")
        print(f"输入：\n{json.dumps(case, ensure_ascii=False, indent=2)}")

        result = run(case)
        print(f"输出：\n{json.dumps(result, ensure_ascii=False, indent=2)}")
        print(f"code={result['code']}")
