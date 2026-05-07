"""index_query_caller_1_0_0 单元测试。

Run: uv run pytest operators_test/index_query_caller_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from operators_test.utils import load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("index_query_caller_1_0_0", ROOT_DIR)


def _load_modules():
    main = load_operator_main(OPERATOR_DIR)
    import core  # type: ignore

    return main, core


def _base_input() -> dict:
    return {
        "api_requests": [
            {
                "function": "get_index_cwfxkq",
                "request_type": "mdi",
                "api_params": json.dumps({
                    "mdiId": "COCAZ00010013BA1001M",
                    "whereParam": {
                        "idx_cd": ["COCAZ00010013BA1001M_001"],
                        "idx_dt": ["2023-12-31"],
                    },
                }, ensure_ascii=False),
                "scene": "cwfx",
            }
        ],
        "entities_mapping": json.dumps({
            "kpi": {"COCAZ00010013BA1001M_001": "流动资产周转率客群均值"}
        }, ensure_ascii=False),
        "emp_id": "12056243",
        "mdi_service": {
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
            "source_sys_id": "03650004",
            "consumer_id": "05600004",
            "rule_name": "get_mdi_index",
            "token": "mdi_token_xxxx",
        },
        "ggxx_service": {
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021485",
            "source_sys_id": "03650005",
            "consumer_id": "05600005",
            "rule_name": "get_ggxx_index",
            "token": "ggxx_token_yyyy",
        },
        "call_esf_url": "http://localhost:8080",
        "max_retry": 3,
        "enable_fallback": True,
    }


# ---------------------------------------------------------------------------
# operator.yml
# ---------------------------------------------------------------------------

def test_operator_yml_outputs_match_runtime_payload():
    output_ids = output_param_ids(OPERATOR_DIR)
    assert output_ids == ["query_result"]


# ---------------------------------------------------------------------------
# main.py entry-level parameter validation
# ---------------------------------------------------------------------------

class TestRunParamValidation:
    """run() 入口层参数校验。"""

    def test_empty_api_requests(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["api_requests"] = []
        result = main.run(inp)
        assert result["code"] == 400
        assert "api_requests" in result["msg"]

    def test_api_requests_not_list(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["api_requests"] = "not a list"
        result = main.run(inp)
        assert result["code"] == 401
        assert "api_requests" in result["msg"]

    def test_empty_emp_id(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["emp_id"] = ""
        result = main.run(inp)
        assert result["code"] == 400
        assert "emp_id" in result["msg"]

    def test_missing_mdi_service(self):
        main, _core = _load_modules()
        inp = _base_input()
        del inp["mdi_service"]
        result = main.run(inp)
        assert result["code"] == 400
        assert "mdi_service" in result["msg"]

    def test_mdi_service_not_dict(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["mdi_service"] = "not a dict"
        result = main.run(inp)
        assert result["code"] == 401
        assert "mdi_service" in result["msg"]

    def test_missing_ggxx_service(self):
        main, _core = _load_modules()
        inp = _base_input()
        del inp["ggxx_service"]
        result = main.run(inp)
        assert result["code"] == 400
        assert "ggxx_service" in result["msg"]

    def test_ggxx_service_not_dict(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["ggxx_service"] = ["not", "a", "dict"]
        result = main.run(inp)
        assert result["code"] == 401
        assert "ggxx_service" in result["msg"]

    def test_empty_call_esf_url(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["call_esf_url"] = ""
        result = main.run(inp)
        assert result["code"] == 400
        assert "call_esf_url" in result["msg"]

    def test_call_esf_url_not_string(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["call_esf_url"] = 123
        result = main.run(inp)
        assert result["code"] in (400, 401)

    def test_max_retry_not_int(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["max_retry"] = "3"
        result = main.run(inp)
        assert result["code"] == 401
        assert "max_retry" in result["msg"]

    def test_max_retry_bool_rejected(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["max_retry"] = True
        result = main.run(inp)
        assert result["code"] == 401

    def test_max_retry_below_range(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["max_retry"] = 0
        result = main.run(inp)
        assert result["code"] == 402
        assert "max_retry" in result["msg"]

    def test_max_retry_above_range(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["max_retry"] = 10
        result = main.run(inp)
        assert result["code"] == 402
        assert "max_retry" in result["msg"]

    def test_enable_fallback_not_bool(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["enable_fallback"] = "true"
        result = main.run(inp)
        assert result["code"] == 401
        assert "enable_fallback" in result["msg"]

    def test_entities_mapping_not_string(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["entities_mapping"] = {"kpi": {}}
        result = main.run(inp)
        assert result["code"] == 401
        assert "entities_mapping" in result["msg"]

    def test_entities_mapping_invalid_json(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["entities_mapping"] = "{not a valid json"
        result = main.run(inp)
        assert result["code"] == 403
        assert "entities_mapping" in result["msg"]

    def test_entities_mapping_empty_string_ok(self):
        main, _core = _load_modules()
        inp = _base_input()
        inp["entities_mapping"] = ""
        result = main.run(inp)
        # 空字符串视为缺省，应通过参数校验进入业务流程
        assert result["code"] != 401
        assert result["code"] != 403


# ---------------------------------------------------------------------------
# run() business exception mapping
# ---------------------------------------------------------------------------

class TestRunExceptionMapping:
    """run() 异常映射到响应码。"""

    def test_index_query_error_returns_500(self, monkeypatch):
        main, core = _load_modules()

        def _raise(*args, **kwargs):
            raise core.IndexQueryError("ESF客户端初始化失败: boom")

        monkeypatch.setattr(main, "call_index_queries", _raise)
        result = main.run(_base_input())
        assert result["code"] == 500
        assert "boom" in result["msg"]

    def test_unknown_exception_returns_999(self, monkeypatch):
        main, _core = _load_modules()

        def _raise(*args, **kwargs):
            raise RuntimeError("kaboom")

        monkeypatch.setattr(main, "call_index_queries", _raise)
        result = main.run(_base_input())
        assert result["code"] == 999

    def test_business_fail_with_error_messages(self, monkeypatch):
        main, _core = _load_modules()

        monkeypatch.setattr(
            main,
            "call_index_queries",
            lambda **kwargs: {
                "query_result": [{"request_type": "mdi", "scene": "cwfx", "data": "[]"}],
                "error_messages": ["场景 cwfx: 数据为空"],
            },
        )
        result = main.run(_base_input())
        assert result["code"] == 500
        assert "数据为空" in result["msg"]
        assert result["data"]["query_result"][0]["scene"] == "cwfx"

    def test_success_when_no_error_messages(self, monkeypatch):
        main, _core = _load_modules()

        monkeypatch.setattr(
            main,
            "call_index_queries",
            lambda **kwargs: {
                "query_result": [{"request_type": "mdi", "scene": "cwfx", "data": "[]"}],
                "error_messages": [],
            },
        )
        result = main.run(_base_input())
        assert result["code"] == 200
        assert result["data"]["query_result"][0]["scene"] == "cwfx"


# ---------------------------------------------------------------------------
# core helper functions
# ---------------------------------------------------------------------------

class TestEnsureServiceDict:

    def test_dict_passthrough(self):
        _main, core = _load_modules()
        cfg = {"api_url": "x", "token": "t"}
        assert core._ensure_service_dict(cfg, "mdi_service") is cfg

    def test_json_string_parsed(self):
        _main, core = _load_modules()
        s = json.dumps({"api_url": "x", "token": "t"}, ensure_ascii=False)
        assert core._ensure_service_dict(s, "mdi_service") == {"api_url": "x", "token": "t"}

    def test_invalid_json_raises(self):
        _main, core = _load_modules()
        with pytest.raises(core.IndexQueryError, match="mdi_service"):
            core._ensure_service_dict("{not json", "mdi_service")

    def test_other_returns_empty(self):
        _main, core = _load_modules()
        assert core._ensure_service_dict(None, "mdi_service") == {}
        assert core._ensure_service_dict(123, "mdi_service") == {}


class TestMaybeParseJsonDict:

    def test_dict_passthrough(self):
        _main, core = _load_modules()
        d = {"a": 1}
        assert core._maybe_parse_json_dict(d) is d

    def test_json_dict_string(self):
        _main, core = _load_modules()
        assert core._maybe_parse_json_dict('{"a": 1}') == {"a": 1}

    def test_invalid_json_returns_none(self):
        _main, core = _load_modules()
        assert core._maybe_parse_json_dict("{bad") is None

    def test_plain_string_returns_none(self):
        _main, core = _load_modules()
        assert core._maybe_parse_json_dict("just_a_token") is None

    def test_non_str_non_dict_returns_none(self):
        _main, core = _load_modules()
        assert core._maybe_parse_json_dict(None) is None
        assert core._maybe_parse_json_dict(42) is None


class TestResolveGgxxService:
    """根据 function_name 解析 GGXX 的 token / rule_name。"""

    def test_plain_string_token_used(self):
        _main, core = _load_modules()
        result = core._resolve_ggxx_service(
            "get_index",
            {"api_url": "x", "token": "tok123", "rule_name": "rule123"},
        )
        assert result["token"] == "tok123"
        assert result["rule_name"] == "rule123"

    def test_dict_lookup_by_function(self):
        _main, core = _load_modules()
        token_map = json.dumps(
            {"token_get_branch": "branch_tok"}, ensure_ascii=False
        )
        rule_map = json.dumps(
            {"rule_name_get_branch": "branch_rule"}, ensure_ascii=False
        )
        result = core._resolve_ggxx_service(
            "get_branch", {"api_url": "x", "token": token_map, "rule_name": rule_map}
        )
        assert result["token"] == "branch_tok"
        assert result["rule_name"] == "branch_rule"

    def test_unknown_function_uses_default_get_index(self):
        _main, core = _load_modules()
        result = core._resolve_ggxx_service(
            "totally_unknown_fn", {"api_url": "x", "token": "", "rule_name": ""}
        )
        # 使用 _DEFAULT_GGXX_FUNCTION 的默认值
        assert result["token"] == "1AD6F4C5-3768-11EF-9AC5-00505690E45A"
        assert result["rule_name"] == "MService2406190001"


class TestExtractIdxDt:

    def test_dict_with_idx_dt(self):
        _main, core = _load_modules()
        assert core._extract_idx_dt({"idx_dt": ["2023-12-31"]}) == "2023-12-31"

    def test_json_string(self):
        _main, core = _load_modules()
        assert core._extract_idx_dt('{"idx_dt": ["2022-06-30"]}') == "2022-06-30"

    def test_no_idx_dt(self):
        _main, core = _load_modules()
        assert core._extract_idx_dt({"other": "x"}) == ""

    def test_invalid_string(self):
        _main, core = _load_modules()
        assert core._extract_idx_dt("not json") == ""

    def test_empty(self):
        _main, core = _load_modules()
        assert core._extract_idx_dt("") == ""
        assert core._extract_idx_dt(None) == ""


class TestWithUpdatedIdxDt:

    def test_dict_where_param(self):
        _main, core = _load_modules()
        result = core._with_updated_idx_dt(
            {"whereParam": {"idx_cd": ["a"], "idx_dt": ["2023-12-31"]}},
            "2022-12-31",
        )
        assert result["whereParam"]["idx_dt"] == ["2022-12-31"]
        assert result["whereParam"]["idx_cd"] == ["a"]

    def test_string_where_param(self):
        _main, core = _load_modules()
        result = core._with_updated_idx_dt(
            {"whereParam": '{"idx_dt": ["2023-12-31"]}'},
            "2022-12-31",
        )
        # 字符串入参回写仍是字符串
        assert isinstance(result["whereParam"], str)
        parsed = json.loads(result["whereParam"])
        assert parsed["idx_dt"] == ["2022-12-31"]

    def test_missing_where_param(self):
        _main, core = _load_modules()
        result = core._with_updated_idx_dt({}, "2022-12-31")
        assert result["whereParam"] == {"idx_dt": ["2022-12-31"]}


class TestDateRollback:

    def test_dash_format(self):
        _main, core = _load_modules()
        assert core._date_rollback("2023-12-31", years=1) == "2022-12-31"

    def test_compact_format(self):
        _main, core = _load_modules()
        assert core._date_rollback("20231231", years=2) == "20211231"

    def test_invalid_returns_original(self):
        _main, core = _load_modules()
        assert core._date_rollback("not-a-date") == "not-a-date"

    def test_empty_returns_empty(self):
        _main, core = _load_modules()
        assert core._date_rollback("") == ""


class TestParseApiParams:

    def test_dict_passthrough(self):
        _main, core = _load_modules()
        d = {"a": 1}
        result, err = core._parse_api_params(d)
        assert result is d
        assert err is None

    def test_json_string_parsed(self):
        _main, core = _load_modules()
        result, err = core._parse_api_params('{"a": 1}')
        assert result == {"a": 1}
        assert err is None

    def test_invalid_json_returns_error(self):
        _main, core = _load_modules()
        result, err = core._parse_api_params("{bad json")
        assert result is None
        assert err is not None and "JSON解析失败" in err

    def test_empty_returns_empty_dict(self):
        _main, core = _load_modules()
        result, err = core._parse_api_params("")
        assert result == {}
        assert err is None


class TestGroupAndSerialize:

    def test_same_scene_aggregated(self):
        _main, core = _load_modules()
        out = core._group_and_serialize([
            {"request_type": "mdi", "scene": "cwfx", "data": [{"y": 2022}]},
            {"request_type": "mdi", "scene": "cwfx", "data": [{"y": 2023}]},
        ])
        assert len(out) == 1
        assert out[0]["scene"] == "cwfx"
        assert json.loads(out[0]["data"]) == [{"y": 2022}, {"y": 2023}]

    def test_different_scenes_separated(self):
        _main, core = _load_modules()
        out = core._group_and_serialize([
            {"request_type": "mdi", "scene": "cwfx", "data": [{"a": 1}]},
            {"request_type": "ggxx", "scene": "ncma", "data": [{"b": 2}]},
        ])
        scenes = sorted(item["scene"] for item in out)
        assert scenes == ["cwfx", "ncma"]

    def test_dict_data_appended(self):
        _main, core = _load_modules()
        out = core._group_and_serialize([
            {"request_type": "mdi", "scene": "cwfx", "data": {"x": 1}},
        ])
        assert json.loads(out[0]["data"]) == [{"x": 1}]

    def test_empty_input_returns_empty_list(self):
        _main, core = _load_modules()
        assert core._group_and_serialize([]) == []


# ---------------------------------------------------------------------------
# call_index_queries — partial-failure isolation
# ---------------------------------------------------------------------------

class TestCallIndexQueriesPartialFailure:
    """单个请求处理异常不应影响其他请求。"""

    def test_one_request_exception_isolated(self, monkeypatch):
        _main, core = _load_modules()

        call_count = {"n": 0}
        original = core._process_request

        def _flaky(api_request, **kwargs):
            call_count["n"] += 1
            if api_request.get("scene") == "cwfx":
                raise RuntimeError("boom on cwfx")
            return original(api_request, **kwargs)

        monkeypatch.setattr(core, "_process_request", _flaky)

        result = core.call_index_queries(
            api_requests=[
                {
                    "function": "get_index_cwfxkq",
                    "request_type": "mdi",
                    "api_params": "{}",
                    "scene": "cwfx",
                },
                {
                    "function": "get_index",
                    "request_type": "ggxx",
                    "api_params": "{}",
                    "scene": "ncma",
                },
            ],
            entities={},
            emp_id="emp1",
            mdi_service={"api_url": "x"},
            ggxx_service={"api_url": "x"},
            call_esf_url="http://localhost",
            max_retry=1,
            enable_fallback=True,
        )

        # 两个请求都被处理；cwfx 异常被隔离为 error_message
        assert call_count["n"] == 2
        scenes = {item["scene"] for item in result["query_result"]}
        assert "cwfx" in scenes and "ncma" in scenes
        assert any("cwfx" in m for m in result["error_messages"])
