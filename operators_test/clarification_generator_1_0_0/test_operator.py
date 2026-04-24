"""clarification_generator_1_0_0 单元测试。

Run: uv run pytest operators_test/clarification_generator_1_0_0/test_operator.py -v
"""

import json
import os
import sys
from unittest.mock import MagicMock, patch

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "operators_mock", "clarification_generator_1_0_0"),
)

from core import (
    _build_rules_description,
    apply_clarification_rules,
    build_clarification_prompt,
    call_llm,
    generate_clarification,
    parse_llm_response,
)
from main import _validate_inputs, run


def _llm_service():
    return {
        "base_url": "http://fake/v1/chat/completions",
        "api_key": "sk-test",
        "model_name": "test-model",
    }


def _mock_llm_response(content_text):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"choices": [{"message": {"content": content_text}}]}
    return mock_resp


# === Tests for build_clarification_prompt ===


def test_build_prompt_includes_question_and_messages():
    prompt = build_clarification_prompt(
        question="那个指标是多少？",
        messages=[{"role": "user", "content": "你好"}],
        rules_description="- missing_time_range: 请问您想查询哪个时间段的数据？",
    )
    assert "那个指标是多少？" in prompt
    assert "你好" in prompt
    assert "missing_time_range" in prompt


# === Tests for call_llm ===


def test_call_llm_returns_raw_text():
    with patch("core.requests.post", return_value=_mock_llm_response('{"need_clarify": true}')):
        result = call_llm(
            _llm_service(),
            [{"role": "system", "content": "sys"}, {"role": "user", "content": "test prompt"}],
        )
    assert result == '{"need_clarify": true}'


# === Tests for parse_llm_response ===


def test_parse_llm_response_accepts_code_block():
    raw = '```json\n{"need_clarify": true, "missing_types": ["missing_time_range"], "question": "请问时间？"}\n```'
    result = parse_llm_response(raw)
    assert result["need_clarify"] is True
    assert result["missing_types"] == ["missing_time_range"]
    assert result["question"] == "请问时间？"


def test_parse_llm_response_rejects_invalid_json():
    assert parse_llm_response("not json") is None
    assert parse_llm_response('{"need_clarify": true}') is None  # missing required keys


def test_parse_llm_response_rejects_inconsistent():
    assert parse_llm_response('{"need_clarify": true, "missing_types": [], "question": ""}') is None


# === Tests for apply_clarification_rules ===


def test_apply_rules_uses_default_rule():
    result = apply_clarification_rules(
        missing_types=["missing_time_range"],
        custom_rules=[],
        enable_fallback=True,
        llm_question="LLM generated question",
    )
    assert result == "请问您想查询哪个时间段的数据？"


def test_apply_rules_uses_custom_rule_override():
    result = apply_clarification_rules(
        missing_types=["missing_time_range"],
        custom_rules=[{"type": "missing_time_range", "template": "Custom time question?"}],
        enable_fallback=True,
        llm_question="LLM generated",
    )
    assert result == "Custom time question?"


def test_apply_rules_fallback_to_llm_question():
    result = apply_clarification_rules(
        missing_types=["custom_unknown_type"],
        custom_rules=[],
        enable_fallback=True,
        llm_question="LLM fallback question",
    )
    assert result == "LLM fallback question"


def test_apply_rules_empty_when_no_fallback():
    result = apply_clarification_rules(
        missing_types=["custom_unknown_type"],
        custom_rules=[],
        enable_fallback=False,
        llm_question="LLM fallback question",
    )
    assert result == ""


def test_apply_rules_merge_multiple_types():
    """多类型时优先使用 LLM 自然合并的追问，而非空格拼接模板。"""
    result = apply_clarification_rules(
        missing_types=["missing_metric_name", "missing_time_range"],
        custom_rules=[],
        enable_fallback=True,
        llm_question="请问您想查询哪个指标、哪个时间段的数据？",
    )
    assert result == "请问您想查询哪个指标、哪个时间段的数据？"


def test_apply_rules_partial_match_with_fallback():
    """部分类型有规则、部分无规则，兜底开启时使用 LLM 追问。"""
    result = apply_clarification_rules(
        missing_types=["missing_time_range", "custom_unknown_type"],
        custom_rules=[],
        enable_fallback=True,
        llm_question="LLM merged question",
    )
    assert result == "LLM merged question"


def test_apply_rules_partial_match_no_fallback():
    """部分类型有规则、部分无规则，兜底关闭时仅拼接有规则的类型。"""
    result = apply_clarification_rules(
        missing_types=["missing_time_range", "custom_unknown_type"],
        custom_rules=[],
        enable_fallback=False,
        llm_question="LLM merged question",
    )
    assert "请问您想查询哪个时间段的数据？" in result
    assert "LLM merged question" not in result


# === Tests for generate_clarification ===


def test_generate_clarification_applies_default_rule():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {
                            "need_clarify": True,
                            "missing_types": ["missing_time_range"],
                            "question": "请问时间？",
                        }
                    )
                }
            }
        ]
    }
    with patch("core.requests.post", return_value=mock_resp):
        result = generate_clarification(
            question="那个指标是多少？",
            messages=[],
            llm_service=_llm_service(),
            custom_rules=[],
            enable_fallback=True,
        )
    assert result["need_clarify"] is True
    assert result["question"] == "请问您想查询哪个时间段的数据？"
    assert result["missing_types"] == [{"type": "missing_time_range"}]


def test_generate_clarification_returns_no_clarify():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {
                            "need_clarify": False,
                            "missing_types": [],
                            "question": "",
                        }
                    )
                }
            }
        ]
    }
    with patch("core.requests.post", return_value=mock_resp):
        result = generate_clarification(
            question="2024年营收是多少？",
            messages=[],
            llm_service=_llm_service(),
            custom_rules=[],
            enable_fallback=True,
        )
    assert result["need_clarify"] is False
    assert result["question"] == ""


# === Tests for _validate_inputs ===


def test_validate_rejects_missing_question():
    ok, msg = _validate_inputs({"llm_service": _llm_service()})
    assert ok is False
    assert "question" in msg


def test_validate_rejects_missing_llm_service():
    ok, msg = _validate_inputs({"question": "测试"})
    assert ok is False
    assert "llm_service" in msg


def test_validate_accepts_valid_input():
    ok, msg = _validate_inputs({"question": "测试", "llm_service": _llm_service()})
    assert ok is True
    assert msg == ""


# === Tests for run ===


def test_run_missing_question_returns_param_fail():
    result = run({"llm_service": _llm_service()})
    assert result["code"] == 400
    assert "question" in result["msg"]


def test_run_missing_llm_service_returns_param_fail():
    result = run({"question": "测试"})
    assert result["code"] == 400
    assert "llm_service" in result["msg"]


def test_run_llm_failure_returns_business_fail():
    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.text = "Internal Server Error"
    with patch("core.requests.post", return_value=mock_resp):
        result = run({"question": "测试", "llm_service": _llm_service()})
    assert result["code"] == 500
    assert result["data"]["need_clarify"] is False


# === Tests for _build_rules_description ===


def test_build_rules_description_includes_defaults():
    desc = _build_rules_description(custom_rules=[])
    assert "missing_time_range" in desc
    assert "missing_metric_name" in desc
    assert "custom" in desc


def test_build_rules_description_custom_overrides_default():
    custom = [{"type": "missing_time_range", "template": "Custom time?"}]
    desc = _build_rules_description(custom_rules=custom)
    assert "Custom time?" in desc
    # 默认模板被覆盖，不应出现
    assert "请问您想查询哪个时间段的数据？" not in desc


def test_build_rules_description_ignores_invalid_rules():
    """缺少 type 或 template 的自定义规则应被忽略。"""
    custom = [
        {"type": "x", "template": "T"},
        {"type": "", "template": "T"},
        {"template": "T"},
        {"type": "y"},
    ]
    desc = _build_rules_description(custom_rules=custom)
    assert "- x: T" in desc
    # 缺少 template 的规则 type="y" 不应作为规则出现
    assert "- y:" not in desc


# === Tests for parse_llm_response embedded JSON ===


def test_parse_llm_response_embedded_json():
    """JSON 嵌入在普通文本中（非 markdown code block），按花括号提取。"""
    raw = 'Some text before\n{"need_clarify": true, "missing_types": ["missing_entity"], "question": "请问哪个产品？"}\nsome text after'
    result = parse_llm_response(raw)
    assert result is not None
    assert result["need_clarify"] is True
    assert result["missing_types"] == ["missing_entity"]
    assert result["question"] == "请问哪个产品？"


# === Tests for generate_clarification edge cases ===


def test_generate_clarification_parse_failure():
    """LLM 返回无法解析的内容时抛出 RuntimeError。"""
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"choices": [{"message": {"content": "not valid json at all"}}]}
    with patch("core.requests.post", return_value=mock_resp):
        try:
            generate_clarification(
                question="测试问题",
                messages=[],
                llm_service=_llm_service(),
                custom_rules=[],
                enable_fallback=True,
            )
            assert False, "Should have raised RuntimeError"
        except RuntimeError as e:
            assert "Failed to parse LLM response" in str(e)


def test_generate_clarification_with_custom_rules():
    """自定义规则覆盖默认规则，端到端流程。"""
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "need_clarify": True,
                        "missing_types": ["missing_time_range"],
                        "question": "请问时间？",
                    })
                }
            }
        ]
    }
    with patch("core.requests.post", return_value=mock_resp):
        result = generate_clarification(
            question="那个指标是多少？",
            messages=[],
            llm_service=_llm_service(),
            custom_rules=[{"type": "missing_time_range", "template": "Custom: what time range?"}],
            enable_fallback=True,
        )
    assert result["need_clarify"] is True
    assert result["question"] == "Custom: what time range?"


def test_generate_clarification_single_type_uses_template():
    """单类型命中规则时使用模板（非多类型场景不走 LLM 兜底合并）。"""
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "need_clarify": True,
                        "missing_types": ["missing_time_range"],
                        "question": "LLM generated time question",
                    })
                }
            }
        ]
    }
    with patch("core.requests.post", return_value=mock_resp):
        result = generate_clarification(
            question="那个指标是多少？",
            messages=[],
            llm_service=_llm_service(),
            custom_rules=[],
            enable_fallback=True,
        )
    assert result["need_clarify"] is True
    # 单类型走模板匹配，不使用 LLM 输出
    assert result["question"] == "请问您想查询哪个时间段的数据？"


# === Tests for run() with richer inputs ===


def test_run_with_clarification_rules():
    """run() 传入自定义规则，规则应生效。"""
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "need_clarify": True,
                        "missing_types": ["missing_time_range"],
                        "question": "what time?",
                    })
                }
            }
        ]
    }
    custom_rules = [{"type": "missing_time_range", "template": "Custom template text"}]
    with patch("core.requests.post", return_value=mock_resp):
        result = run({
            "question": "测试",
            "llm_service": _llm_service(),
            "clarification_rules": custom_rules,
        })
    assert result["code"] == 200
    assert result["data"]["question"] == "Custom template text"


def test_run_with_enable_fallback_string_false():
    """enable_fallback_generation 传入字符串 'false' 时应正确转换为 False。"""
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "need_clarify": True,
                        "missing_types": ["custom_unknown_type"],
                        "question": "LLM fallback question",
                    })
                }
            }
        ]
    }
    with patch("core.requests.post", return_value=mock_resp):
        result = run({
            "question": "测试",
            "llm_service": _llm_service(),
            "enable_fallback_generation": "false",
        })
    assert result["code"] == 200
    # 兜底关闭 + 未知类型 → 无法匹配 → question 为空
    assert result["data"]["question"] == ""


def test_run_with_enable_fallback_string_true():
    """enable_fallback_generation 传入字符串 'true' 时应正确转换为 True。"""
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "need_clarify": True,
                        "missing_types": ["custom_unknown_type"],
                        "question": "LLM fallback question",
                    })
                }
            }
        ]
    }
    with patch("core.requests.post", return_value=mock_resp):
        result = run({
            "question": "测试",
            "llm_service": _llm_service(),
            "enable_fallback_generation": "true",
        })
    assert result["code"] == 200
    # 兜底开启 + 未知类型 → 使用 LLM 追问
    assert result["data"]["question"] == "LLM fallback question"
