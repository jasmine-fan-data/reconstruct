"""result_table_formatter_1_0_0 单元测试。

Run:
    uv run pytest operators_test/result_table_formatter_1_0_0/test_operator.py -v
"""

from __future__ import annotations

from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids

ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("result_table_formatter_1_0_0", ROOT_DIR)


def _base_inputs() -> dict:
    return {
        "query_result": [
            {
                "request_type": "mdi",
                "scene": "cwfx_index",
                "data": '[{"kpi_name":"资产收益率","industry_name":"零售业","kpi_value":"12.5%","statis_dt":"2023-12-31"}]',
            }
        ],
        "output_format": "markdown",
    }


@pytest.fixture
def main_mod():
    return load_operator_main(OPERATOR_DIR)


def test_invalid_query_result_returns_400(main_mod):
    result = main_mod.run({"query_result": "bad", "output_format": "markdown"})

    assert result["code"] == 400
    assert_response_shape(result)


def test_invalid_output_format_returns_400(main_mod):
    result = main_mod.run({"query_result": [], "output_format": "csv"})

    assert result["code"] == 400
    assert_response_shape(result)


def test_markdown_output_converts_standardized_fields_for_all_scenes(main_mod):
    inputs = {
        "query_result": [
            {
                "request_type": "mdi",
                "scene": "ncma_index",
                "data": (
                    '[{"kpi_name":"营业收入","kpi_value":"100.00亿元","index_substract":"5.00亿元",'
                    '"index_increase":"12.34%","org_name":"上海分行","org_id":"310001","org_level":"2",'
                    '"area_name":"华东","area_id":"HD001","statis_dt":"2024-12-31","rank":1}]'
                ),
            },
            {
                "request_type": "mdi",
                "scene": "cwfx_index",
                "data": (
                    '[{"kpi_name":"资产收益率","industry_name":"零售业","cust_scale_name":"大型",'
                    '"kpi_value":"12.5%","statis_dt":"2023-12-31","rank":1}]'
                ),
            },
            {
                "request_type": "mdi",
                "scene": "cwfxkq_index",
                "data": (
                    '[{"kpi_name":"流动资产周转率客群均值","industry_name":"通用设备制造业","cust_scale_name":"",'
                    '"kpi_value":"2.35%","statis_dt":"2024-12-31","rank":1}]'
                ),
            },
            {
                "request_type": "mdi",
                "scene": "tj_ty_index",
                "data": (
                    '[{"kpi_name":"对标同业各行个人贷款规模市占率","org_name":"浦发银行","area_name":"长三角",'
                    '"province_name":"上海市","branch":"上海分行","statis_dt":"2024-08-31","rank":1,'
                    '"kpi_value":"8.88%"}]'
                ),
            },
            {
                "request_type": "mdi",
                "scene": "jg_index",
                "data": (
                    '[{"kpi_name":"资本充足率","branch":"浦发银行","statis_dt":"2024-12-31",'
                    '"kpi_value":"15.80"}]'
                ),
            },
        ],
        "output_format": "markdown",
    }

    result = main_mod.run(inputs)

    assert result["code"] == 200
    assert_response_shape(result)
    assert sorted(result["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))

    tables = result["data"]["formatted_output"]["tables"]
    assert len(tables) == 5
    assert result["data"]["formatted_output"]["format"] == "markdown"

    ncma_content = next(table["content"] for table in tables if table["scene"] == "ncma_index")
    assert "指标名" in ncma_content
    assert "指标差值" in ncma_content
    assert "指标增幅" in ncma_content
    assert "机构层级" in ncma_content

    cwfx_content = next(table["content"] for table in tables if table["scene"] == "cwfx_index")
    assert "指标名" in cwfx_content
    assert "行业名" in cwfx_content
    assert "客群规模" in cwfx_content
    assert "数据日期" in cwfx_content
    assert "kpi_name" not in cwfx_content
    assert "industry_name" not in cwfx_content
    assert "statis_dt" not in cwfx_content

    cwfxkq_content = next(table["content"] for table in tables if table["scene"] == "cwfxkq_index")
    assert "指标名" in cwfxkq_content
    assert "行业名" in cwfxkq_content
    assert "客群规模" in cwfxkq_content
    assert "| / |" in cwfxkq_content

    tj_ty_content = next(table["content"] for table in tables if table["scene"] == "tj_ty_index")
    assert "机构名称" in tj_ty_content
    assert "区域名称" in tj_ty_content
    assert "省份" in tj_ty_content
    assert "分行" in tj_ty_content
    assert "统计日期" in tj_ty_content
    assert "kpi_name" not in tj_ty_content
    assert "org_name" not in tj_ty_content

    jg_content = next(table["content"] for table in tables if table["scene"] == "jg_index")
    assert "指标名" in jg_content
    assert "分行" in jg_content
    assert "统计日期" in jg_content

    raw_output = result["data"]["raw_output"]
    assert "机构层级" in raw_output
    assert "客群规模" in raw_output
    assert "机构名称" in raw_output
    assert "统计日期" in raw_output


def test_html_output_supports_legacy_fields(main_mod):
    inputs = {
        "query_result": [
            {
                "request_type": "mdi",
                "scene": "cwfx_index",
                "data": (
                    '[{"idx_name":"资产收益率","idy_name":"零售业","COCAZ00010013BA1001M":12.5,'
                    '"idx_dt":"2023-12-31","RANK":1}]'
                ),
            }
        ],
        "output_format": "html",
    }

    result = main_mod.run(inputs)

    assert result["code"] == 200
    assert result["data"]["formatted_output"]["format"] == "html"
    content = result["data"]["formatted_output"]["tables"][0]["content"]
    assert "<table" in content
    assert "<th>指标名</th>" in content
    assert "<th>行业名</th>" in content
    assert "<th>指标值</th>" in content
    assert "<th>数据日期</th>" in content
