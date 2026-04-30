"""result_formatter_1_0_0 单元测试。

Run: uv run pytest operators_test/result_formatter_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest

from operators_test.utils import load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("result_formatter_1_0_0", ROOT_DIR)


def _load_modules():
    main = load_operator_main(OPERATOR_DIR)
    import core  # type: ignore

    return main, core


def _llm() -> dict:
    return {
        "base_url": "https://api.example.com/v1",
        "api_key": "sk-test",
        "model_name": "Qwen/Qwen3-14B",
    }


def _base_input() -> dict:
    return {
        "messages": [{"role": "user", "content": "2023年浦发银行的资本充足率"}],
        "rewritten_query": "",
        "query_result": [
            {
                "request_type": "mdi",
                "scene": "jg_index",
                "data": "[{\"BRANCH\":\"浦发银行\",\"DATE_DT\":\"2023-12-31\","
                        "\"kpi_id\":\"资本充足率\",\"kpi_value\":0.00158}]",
            }
        ],
        "llm_service": _llm(),
    }


def _stub_llm(monkeypatch, core, content: str = "已为您查询。"):
    """统一 stub _call_llm 防止真实 LLM 调用，返回 OpenAI 兼容响应。"""

    def _fake(_llm_service, _messages, tables_content):
        return {
            "id": f"chatcmpl-{uuid.uuid4()}",
            "object": "chat.completion",
            "model": _llm_service.get("model_name", "test"),
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": content, "reference": []},
                "finish_reason": "stop",
            }],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            "_observed_tables": tables_content,
        }

    monkeypatch.setattr(core, "_call_llm", _fake)


# ---------------------------------------------------------------------------
# operator.yml
# ---------------------------------------------------------------------------

def test_operator_yml_top_level_outputs():
    output_ids = output_param_ids(OPERATOR_DIR)
    assert output_ids == ["id", "object", "model", "choices", "usage"]


# ---------------------------------------------------------------------------
# main.py 入口参数校验
# ---------------------------------------------------------------------------

class TestRunParamValidation:

    def test_messages_missing(self, monkeypatch):
        main, core = _load_modules()
        _stub_llm(monkeypatch, core)
        inp = _base_input()
        del inp["messages"]
        result = main.run(inp)
        assert result["code"] == 400
        assert "messages" in result["msg"]

    def test_messages_empty(self, monkeypatch):
        main, core = _load_modules()
        _stub_llm(monkeypatch, core)
        inp = _base_input()
        inp["messages"] = []
        result = main.run(inp)
        assert result["code"] == 400

    def test_messages_not_list(self, monkeypatch):
        main, core = _load_modules()
        _stub_llm(monkeypatch, core)
        inp = _base_input()
        inp["messages"] = "not a list"
        result = main.run(inp)
        assert result["code"] == 400

    def test_query_result_not_list(self, monkeypatch):
        main, core = _load_modules()
        _stub_llm(monkeypatch, core)
        inp = _base_input()
        inp["query_result"] = "not a list"
        result = main.run(inp)
        assert result["code"] == 400
        assert "query_result" in result["msg"]

    def test_llm_service_missing(self, monkeypatch):
        main, core = _load_modules()
        _stub_llm(monkeypatch, core)
        inp = _base_input()
        del inp["llm_service"]
        result = main.run(inp)
        assert result["code"] == 400
        assert "llm_service" in result["msg"]

    def test_llm_service_missing_base_url(self, monkeypatch):
        main, core = _load_modules()
        _stub_llm(monkeypatch, core)
        inp = _base_input()
        inp["llm_service"] = {"api_key": "k", "model_name": "m"}
        result = main.run(inp)
        assert result["code"] == 400
        assert "base_url" in result["msg"]

    def test_llm_service_missing_api_key(self, monkeypatch):
        main, core = _load_modules()
        _stub_llm(monkeypatch, core)
        inp = _base_input()
        inp["llm_service"] = {"base_url": "http://x", "model_name": "m"}
        result = main.run(inp)
        assert result["code"] == 400
        assert "api_key" in result["msg"]


# ---------------------------------------------------------------------------
# 默认数据形状
# ---------------------------------------------------------------------------

class TestDefaultData:

    def test_default_data_shape(self):
        main, _core = _load_modules()
        data = main._default_data()
        assert data["object"] == "chat.completion"
        assert "id" in data and data["id"].startswith("chatcmpl-")
        assert isinstance(data["choices"], list) and len(data["choices"]) == 1
        msg = data["choices"][0]["message"]
        assert msg["role"] == "assistant"
        assert msg["reference"] == []
        assert msg["content"] == ""
        assert data["usage"] == {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    def test_default_data_with_error(self):
        main, _core = _load_modules()
        data = main._default_data(model_name="qwen", error_msg="boom")
        assert data["model"] == "qwen"
        assert "boom" in data["choices"][0]["message"]["content"]


# ---------------------------------------------------------------------------
# core._coerce_data_list — list / JSON 字符串 / 异常输入
# ---------------------------------------------------------------------------

class TestCoerceDataList:

    def test_list_passthrough(self):
        _main, core = _load_modules()
        data = [{"a": 1}]
        assert core._coerce_data_list(data) is data

    def test_json_string_parsed(self):
        _main, core = _load_modules()
        out = core._coerce_data_list('[{"a": 1}]')
        assert out == [{"a": 1}]

    def test_invalid_json_returns_none(self):
        _main, core = _load_modules()
        assert core._coerce_data_list("not-json") is None

    def test_empty_string_returns_none(self):
        _main, core = _load_modules()
        assert core._coerce_data_list("") is None

    def test_non_list_json_returns_none(self):
        _main, core = _load_modules()
        assert core._coerce_data_list('{"a": 1}') is None


# ---------------------------------------------------------------------------
# core._format_value — 日期 / 百分比 / 金额 / 客群规模空值
# ---------------------------------------------------------------------------

class TestFormatValue:

    def test_date_truncation(self):
        _main, core = _load_modules()
        assert core._format_value("jg_index", "DATE_DT", "2023-12-31 23:59:59") == "2023-12-31"

    def test_date_short_passthrough(self):
        _main, core = _load_modules()
        assert core._format_value("jg_index", "DATE_DT", "2023-12-31") == "2023-12-31"

    def test_percent_increase(self):
        _main, core = _load_modules()
        assert core._format_value("ncma_index", "increase", 0.0421) == "4.21%"

    def test_percent_rate_increase(self):
        _main, core = _load_modules()
        assert core._format_value("ncma_index", "rate_increase", 0.05) == "5.00%"

    def test_jg_index_kpi_value_scaled(self):
        _main, core = _load_modules()
        # 0.00158 * 10000 = 15.80
        assert core._format_value("jg_index", "kpi_value", 0.00158) == "15.80"

    def test_jg_index_kpi_value_thousands(self):
        _main, core = _load_modules()
        assert core._format_value("jg_index", "kpi_value", 12.3456) == "123,456.00"

    def test_cwfxkq_empty_cust_scale_to_slash(self):
        _main, core = _load_modules()
        assert core._format_value("cwfxkq_index", "cust_scale_name", "") == "/"

    def test_cwfxkq_non_empty_cust_scale(self):
        _main, core = _load_modules()
        assert core._format_value("cwfxkq_index", "cust_scale_name", "小型") == "小型"

    def test_none_value_passthrough(self):
        _main, core = _load_modules()
        assert core._format_value("jg_index", "kpi_value", None) is None


# ---------------------------------------------------------------------------
# core._convert_keys_to_chinese — 列名映射 / __ignore__ / 未知场景直通
# ---------------------------------------------------------------------------

class TestConvertKeysToChinese:

    def test_cwfx_index_keys_translated(self):
        _main, core = _load_modules()
        out = core._convert_keys_to_chinese(
            [{"idx_name": "资产收益率", "idy_name": "零售业",
              "COCAZ00010013BA1001M": 12.5, "idx_dt": "2023-12-31", "RANK": 1,
              "idx_cd": "should_drop", "idy_cd": "should_drop"}],
            scene="cwfx_index",
        )
        assert out[0] == {"指标名": "资产收益率", "指标值": 12.5, "行业名": "零售业",
                          "数据日期": "2023-12-31", "排名": 1}

    def test_jg_index_kpi_value_formatted(self):
        _main, core = _load_modules()
        out = core._convert_keys_to_chinese(
            [{"BRANCH": "浦发银行", "DATE_DT": "2023-12-31",
              "kpi_id": "资本充足率", "kpi_value": 0.00158}],
            scene="jg_index",
        )
        assert out[0]["指标值"] == "15.80"
        assert out[0]["指标名"] == "资本充足率"
        assert out[0]["分行"] == "浦发银行"

    def test_unknown_scene_keys_passthrough(self):
        _main, core = _load_modules()
        out = core._convert_keys_to_chinese(
            [{"name": "x", "value": 1}],
            scene="custom_unknown_scene",
        )
        assert out == [{"name": "x", "value": 1}]

    def test_empty_list_returns_empty(self):
        _main, core = _load_modules()
        assert core._convert_keys_to_chinese([], scene="jg_index") == []


# ---------------------------------------------------------------------------
# core._to_markdown_table
# ---------------------------------------------------------------------------

class TestToMarkdownTable:

    def test_empty_returns_empty_string(self):
        _main, core = _load_modules()
        assert core._to_markdown_table([]) == ""

    def test_renders_header_separator_rows(self):
        _main, core = _load_modules()
        md = core._to_markdown_table([{"a": 1, "b": "x"}])
        lines = md.splitlines()
        assert lines[0] == "| a | b |"
        assert lines[1] == "| --- | --- |"
        assert lines[2] == "| 1 | x |"

    def test_none_value_renders_blank(self):
        _main, core = _load_modules()
        md = core._to_markdown_table([{"a": None}])
        assert md.splitlines()[2] == "|  |"


# ---------------------------------------------------------------------------
# core._build_tables_content — 双返回值 / msg 过滤 / 未知 scene 标题
# ---------------------------------------------------------------------------

class TestBuildTablesContent:

    def test_returns_tuple_of_two_strings(self):
        _main, core = _load_modules()
        full, answer = core._build_tables_content([
            {"scene": "jg_index", "data": [{"BRANCH": "浦发", "DATE_DT": "2023-12-31",
                                             "kpi_id": "资本充足率", "kpi_value": 0.00158}]},
        ])
        assert isinstance(full, str) and isinstance(answer, str)
        assert "监管指标口径" in full
        assert "监管指标口径" in answer

    def test_msg_only_excluded_from_answer(self):
        _main, core = _load_modules()
        full, answer = core._build_tables_content([
            {"scene": "jg_index", "data": [{"msg": "完全无权限"}]},
        ])
        # 完整内容仍包含 msg 行，答案区为空（被过滤掉）
        assert "msg" in full or "完全无权限" in full
        assert answer == ""

    def test_mixed_msg_and_data_answer_excludes_msg(self):
        _main, core = _load_modules()
        full, answer = core._build_tables_content([
            {"scene": "jg_index", "data": [
                {"BRANCH": "浦发", "DATE_DT": "2023-12-31", "kpi_id": "资本充足率",
                 "kpi_value": 0.00158},
                {"msg": "该日期暂无数据"},
            ]},
        ])
        assert "完全无权限" not in answer
        assert "该日期暂无数据" not in answer
        assert "浦发" in answer

    def test_unknown_scene_label(self):
        _main, core = _load_modules()
        full, _ = core._build_tables_content([
            {"scene": "custom_unknown_scene", "data": [{"a": 1}]},
        ])
        assert "未知场景(custom_unknown_scene)" in full

    def test_skips_item_without_scene(self):
        _main, core = _load_modules()
        full, _ = core._build_tables_content([
            {"scene": "", "data": [{"a": 1}]},
            {"scene": "jg_index", "data": [{"BRANCH": "浦发", "DATE_DT": "2023-12-31",
                                             "kpi_id": "x", "kpi_value": 1}]},
        ])
        assert "监管指标口径" in full

    def test_skips_item_with_invalid_data(self):
        _main, core = _load_modules()
        full, answer = core._build_tables_content([
            {"scene": "jg_index", "data": "not-json"},
        ])
        assert full == "" and answer == ""


# ---------------------------------------------------------------------------
# core._build_chat_url
# ---------------------------------------------------------------------------

class TestBuildChatUrl:

    def test_appends_chat_completions(self):
        _main, core = _load_modules()
        assert core._build_chat_url("https://api.x.com/v1") == "https://api.x.com/v1/chat/completions"

    def test_strips_trailing_slash(self):
        _main, core = _load_modules()
        assert core._build_chat_url("https://api.x.com/v1/") == "https://api.x.com/v1/chat/completions"

    def test_keeps_existing_chat_completions(self):
        _main, core = _load_modules()
        url = "https://api.x.com/v1/chat/completions"
        assert core._build_chat_url(url) == url


# ---------------------------------------------------------------------------
# generate_answer_with_tables — 端到端（stubbed LLM）
# ---------------------------------------------------------------------------

class TestGenerateAnswerWithTables:

    def test_appends_tables_to_llm_content(self, monkeypatch):
        _main, core = _load_modules()
        _stub_llm(monkeypatch, core, content="资本充足率为 15.80。")
        result = core.generate_answer_with_tables(
            messages=[{"role": "user", "content": "查一下"}],
            query_result=[{
                "request_type": "mdi", "scene": "jg_index",
                "data": [{"BRANCH": "浦发", "DATE_DT": "2023-12-31",
                          "kpi_id": "资本充足率", "kpi_value": 0.00158}],
            }],
            llm_service=_llm(),
        )
        content = result["choices"][0]["message"]["content"]
        assert "资本充足率为 15.80" in content
        assert "监管指标口径" in content
        assert result["choices"][0]["message"]["reference"] == []

    def test_empty_tables_returns_fallback(self, monkeypatch):
        _main, core = _load_modules()
        _stub_llm(monkeypatch, core)
        result = core.generate_answer_with_tables(
            messages=[{"role": "user", "content": "x"}],
            query_result=[],
            llm_service=_llm(),
        )
        assert "未能生成回答" in result["choices"][0]["message"]["content"]

    def test_llm_error_propagates(self, monkeypatch):
        _main, core = _load_modules()

        def _raise(*_a, **_kw):
            raise core.LLMServiceError("upstream fail")

        monkeypatch.setattr(core, "_call_llm", _raise)
        with pytest.raises(core.LLMServiceError):
            core.generate_answer_with_tables(
                messages=[{"role": "user", "content": "x"}],
                query_result=[{
                    "request_type": "mdi", "scene": "jg_index",
                    "data": [{"BRANCH": "浦发", "DATE_DT": "2023-12-31",
                              "kpi_id": "x", "kpi_value": 1}],
                }],
                llm_service=_llm(),
            )


# ---------------------------------------------------------------------------
# main.run — 端到端响应码（stubbed LLM）
# ---------------------------------------------------------------------------

class TestRunHappyAndErrors:

    def test_success_returns_200_and_appends_table(self, monkeypatch):
        main, core = _load_modules()
        _stub_llm(monkeypatch, core, content="OK。")
        result = main.run(_base_input())
        assert result["code"] == 200
        content = result["data"]["choices"][0]["message"]["content"]
        assert "OK。" in content
        assert "监管指标口径" in content

    def test_empty_query_result_returns_200_with_fallback_message(self, monkeypatch):
        main, core = _load_modules()
        _stub_llm(monkeypatch, core)
        inp = _base_input()
        inp["query_result"] = []
        result = main.run(inp)
        assert result["code"] == 200
        assert "未能生成回答" in result["data"]["choices"][0]["message"]["content"]

    def test_llm_service_error_maps_to_500(self, monkeypatch):
        main, core = _load_modules()

        def _raise(*_a, **_kw):
            raise core.LLMServiceError("timeout")

        monkeypatch.setattr(core, "_call_llm", _raise)
        result = main.run(_base_input())
        assert result["code"] == 500
        assert "timeout" in result["msg"]
        assert "timeout" in result["data"]["choices"][0]["message"]["content"]

    def test_unexpected_exception_maps_to_500(self, monkeypatch):
        main, core = _load_modules()

        def _raise(*_a, **_kw):
            raise RuntimeError("boom")

        monkeypatch.setattr(core, "_call_llm", _raise)
        result = main.run(_base_input())
        assert result["code"] == 500
        assert "boom" in result["msg"]
