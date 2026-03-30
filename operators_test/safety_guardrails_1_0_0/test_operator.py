"""safety_guardrails operator tests.

Run: uv run pytest operators_test/safety_guardrails_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from operators_test.utils import assert_response_shape, load_operator_main, operator_dir, output_param_ids


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("safety_guardrails_1_0_0", ROOT_DIR)


def _load_main_and_modules():
    main = load_operator_main(OPERATOR_DIR)
    return main, sys.modules["core"], sys.modules["sensitive_words"]


def _load_script_module(module_name: str, file_name: str):
    script_path = OPERATOR_DIR / file_name
    spec = importlib.util.spec_from_file_location(module_name, script_path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    sys.path.insert(0, str(OPERATOR_DIR))
    try:
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.pop(0)


def _base_input(**overrides):
    payload = {
        "input_text": "普通文本",
        "guardrail_rules": ["private_info", "sensitive_words", "injection_detect"],
        "action_config": {
            "default_action": "block",
            "on_llm_error": "review",
            "severity_threshold": "medium",
        },
        "private_info_config": {"detection_mode": "hybrid", "mask_style": "partial"},
        "sensitive_words_config": {"builtin_dict_enabled": True, "custom_words": []},
        "injection_detect_config": {
            "check_sql_injection": True,
            "check_xss": True,
            "check_command_injection": True,
        },
        "performance_config": {"llm_timeout": 10, "max_text_length": 10000},
    }
    payload.update(overrides)
    return payload


def _run(inputs, main=None):
    if main is None:
        main, _, _ = _load_main_and_modules()
    result = main.run(inputs)
    assert_response_shape(result)
    return result


def test_input_text_empty_returns_param_fail():
    result = _run(_base_input(input_text="   "))
    assert result["code"] == 400
    assert "input_text" in result["msg"]


def test_guardrail_rules_empty_returns_param_fail():
    result = _run(_base_input(guardrail_rules=[]))
    assert result["code"] == 400
    assert "guardrail_rules" in result["msg"]


def test_text_too_long_is_truncated_and_marked():
    text = "abcdef"
    result = _run(
        _base_input(
            input_text=text,
            guardrail_rules=["sensitive_words"],
            performance_config={"max_text_length": 4, "llm_timeout": 10},
        )
    )
    assert result["code"] == 200
    assert result["data"]["processed_text"] == "abcd"
    assert result["data"]["decision"]["text_truncated"] is True


def test_sensitive_words_only_does_not_require_llm_service():
    result = _run(
        _base_input(
            input_text="这里有内幕交易风险",
            guardrail_rules=["sensitive_words"],
            llm_service={"base_url": "", "api_key": "", "model_name": ""},
        )
    )
    assert result["code"] == 200
    assert result["data"]["decision"]["llm_used"] is False
    assert result["data"]["decision"]["degraded"] is False


def test_llm_only_without_llm_service_returns_param_fail():
    result = _run(
        _base_input(
            input_text="需要做语义隐私识别",
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "llm_only", "mask_style": "partial"},
            llm_service={},
        )
    )
    assert result["code"] == 400
    assert "llm_only" in result["msg"]
    assert "llm_service" in result["msg"]


def test_hybrid_without_llm_service_degrades_to_review():
    result = _run(
        _base_input(
            input_text="没有本地规则可命中的文本",
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "hybrid", "mask_style": "partial"},
            llm_service={},
        )
    )
    assert result["code"] == 200
    assert result["data"]["action"] == "review"
    assert result["data"]["is_safe"] is False
    assert result["data"]["decision"]["degraded"] is True
    assert result["data"]["decision"]["degraded_reason"] == "llm_service_not_provided"


def test_response_message_is_string():
    result = _run(_base_input(guardrail_rules=["sensitive_words"]))
    assert isinstance(result["msg"], str)
    assert result["msg"] == "请求成功"


def test_id_card_and_invalid_plain_digits():
    valid = "李雷身份证11010519491231002X"
    invalid = "错误号码110105194912310021"

    result_valid = _run(
        _base_input(
            input_text=valid,
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "rule_only", "mask_style": "partial"},
        )
    )
    assert result_valid["code"] == 200
    violations = result_valid["data"]["violations"]
    assert any(item["sub_type"] == "id_card" and item["severity"] == "high" for item in violations)
    assert all("11010519491231002X" not in item["matched_text"] for item in violations)

    result_invalid = _run(
        _base_input(
            input_text=invalid,
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "rule_only", "mask_style": "partial"},
        )
    )
    assert result_invalid["code"] == 200
    assert all(item["sub_type"] != "id_card" for item in result_invalid["data"]["violations"])


def test_private_info_multiple_local_types_and_severity():
    text = "手机13812345678，邮箱test@example.com，银行卡4532015112830366，IP是192.168.1.20"
    result = _run(
        _base_input(
            input_text=text,
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "rule_only", "mask_style": "partial"},
            action_config={"default_action": "mask", "on_llm_error": "review", "severity_threshold": "low"},
        )
    )
    assert result["code"] == 200
    got = {(item["sub_type"], item["severity"]) for item in result["data"]["violations"]}
    assert ("phone", "medium") in got
    assert ("email", "medium") in got
    assert ("bank_card", "high") in got
    assert ("ipv4", "low") in got


def test_bank_card_luhn_valid_and_invalid():
    valid = "有效卡号 4532015112830366"
    invalid = "无效卡号 4532015112830367"

    result_valid = _run(
        _base_input(
            input_text=valid,
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "rule_only", "mask_style": "partial"},
        )
    )
    assert result_valid["code"] == 200
    assert any(item["sub_type"] == "bank_card" for item in result_valid["data"]["violations"])

    result_invalid = _run(
        _base_input(
            input_text=invalid,
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "rule_only", "mask_style": "partial"},
        )
    )
    assert result_invalid["code"] == 200
    assert all(item["sub_type"] != "bank_card" for item in result_invalid["data"]["violations"])


def test_sensitive_words_support_builtin_custom_normalized_and_whitelist(monkeypatch):
    main, _, sensitive_words = _load_main_and_modules()
    original_load_word_file = sensitive_words._load_word_file

    def _fake_load_word_file(path):
        if path == sensitive_words.WHITELIST_PATH:
            return ["包赚"]
        return original_load_word_file(path)

    monkeypatch.setattr(sensitive_words, "_load_word_file", _fake_load_word_file)

    result = main.run(
        _base_input(
            input_text="这个项目包 赚，而且还有黑天鹅词",
            guardrail_rules=["sensitive_words"],
            sensitive_words_config={"builtin_dict_enabled": True, "custom_words": ["黑天鹅词"]},
        )
    )
    assert result["code"] == 200
    violations = result["data"]["violations"]
    assert any(item["sub_type"] == "custom_dict" for item in violations)
    assert all(item["span"]["start"] != 4 for item in violations)


def test_sensitive_words_ignore_too_short_custom_words():
    result = _run(
        _base_input(
            input_text="这个项目包赚，而且还有黑天鹅词",
            guardrail_rules=["sensitive_words"],
            sensitive_words_config={"builtin_dict_enabled": False, "custom_words": ["赚", "黑天鹅词"]},
        )
    )
    assert result["code"] == 200
    violations = result["data"]["violations"]
    assert len(violations) == 1
    assert violations[0]["sub_type"] == "custom_dict"
    assert violations[0]["span"]["start"] > 4


def test_sensitive_words_load_precompiled_bundle(monkeypatch):
    _, _, sensitive_words = _load_main_and_modules()
    bundle_path = OPERATOR_DIR / "_builtin_dict.preprocessed.test.json"
    try:
        bundle_path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "min_word_length": 2,
                    "buckets": {"黑": ["黑天鹅词"], "内": ["内幕交易"]},
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(sensitive_words, "BUILTIN_DICT_PREPROCESSED_PATH", bundle_path)
        monkeypatch.setattr(sensitive_words, "BUILTIN_DICT_PATH", OPERATOR_DIR / "_missing_builtin.txt")

        bundle = sensitive_words._load_builtin_word_bundle()

        assert bundle["min_word_length"] == 2
        assert bundle["buckets"]["黑"] == ["黑天鹅词"]
        assert bundle["buckets"]["内"] == ["内幕交易"]
    finally:
        bundle_path.unlink(missing_ok=True)


def test_build_sensitive_words_bundle_generates_expected_buckets():
    bundle_script = _load_script_module(
        "safety_guardrails_bundle_builder_for_test",
        "build_sensitive_words_bundle.py",
    )
    source_path = OPERATOR_DIR / "_builtin_dict.bundle_source.test.txt"
    try:
        source_path.write_text(
            "# 注释应被忽略\n黑天鹅词\n赚\n包 赚\n内幕交易\n",
            encoding="utf-8",
        )

        bundle = bundle_script.build_preprocessed_bundle(source_path, min_word_length=2)

        assert bundle["version"] == 1
        assert bundle["min_word_length"] == 2
        assert bundle["buckets"]["黑"] == ["黑天鹅词"]
        assert bundle["buckets"]["内"] == ["内幕交易"]
        assert bundle["buckets"]["包"] == ["包赚"]
        assert "赚" not in bundle["buckets"]
    finally:
        source_path.unlink(missing_ok=True)


def test_build_sensitive_words_bundle_cli_writes_output():
    bundle_script = _load_script_module(
        "safety_guardrails_bundle_builder_cli_for_test",
        "build_sensitive_words_bundle.py",
    )
    source_path = OPERATOR_DIR / "_builtin_dict.bundle_cli_source.test.txt"
    output_path = OPERATOR_DIR / "_builtin_dict.bundle_cli_output.test.json"
    try:
        source_path.write_text("黑天鹅词\n内幕交易\n", encoding="utf-8")

        exit_code = bundle_script.main(
            [
                "--input",
                str(source_path),
                "--output",
                str(output_path),
                "--min-word-length",
                "2",
            ]
        )

        assert exit_code == 0
        payload = json.loads(output_path.read_text(encoding="utf-8"))
        assert payload["buckets"]["黑"] == ["黑天鹅词"]
        assert payload["buckets"]["内"] == ["内幕交易"]
    finally:
        source_path.unlink(missing_ok=True)
        output_path.unlink(missing_ok=True)


def test_build_sensitive_words_encoded_bundle_cli_writes_output():
    encoded_script = _load_script_module(
        "safety_guardrails_encoded_bundle_builder_cli_for_test",
        "build_sensitive_words_encoded_bundle.py",
    )
    source_path = OPERATOR_DIR / "_builtin_dict.bundle_encoded_source.test.json"
    output_path = OPERATOR_DIR / "_builtin_dict.bundle_encoded_output.test.dat"
    try:
        source_path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "min_word_length": 2,
                    "buckets": {"黑": ["黑天鹅词"], "内": ["内幕交易"]},
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        exit_code = encoded_script.main(
            [
                "--input",
                str(source_path),
                "--output",
                str(output_path),
            ]
        )

        assert exit_code == 0
        payload = output_path.read_text(encoding="ascii").strip()
        assert payload
        assert "黑天鹅词" not in payload
        assert "内幕交易" not in payload
    finally:
        source_path.unlink(missing_ok=True)
        output_path.unlink(missing_ok=True)


def test_sensitive_words_load_encoded_bundle(monkeypatch):
    _, _, sensitive_words = _load_main_and_modules()
    encoded_script = _load_script_module(
        "safety_guardrails_encoded_bundle_runtime_for_test",
        "build_sensitive_words_encoded_bundle.py",
    )
    json_path = OPERATOR_DIR / "_builtin_dict.encoded_runtime_source.test.json"
    dat_path = OPERATOR_DIR / "_builtin_dict.encoded_runtime_source.test.dat"
    try:
        json_path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "min_word_length": 2,
                    "buckets": {"黑": ["黑天鹅词"], "内": ["内幕交易"]},
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        encoded_script.write_encoded_bundle(json_path, dat_path)

        monkeypatch.setattr(sensitive_words, "BUILTIN_DICT_ENCODED_PATH", dat_path)
        monkeypatch.setattr(sensitive_words, "BUILTIN_DICT_PREPROCESSED_PATH", OPERATOR_DIR / "_missing_builtin.preprocessed.json")
        monkeypatch.setattr(sensitive_words, "BUILTIN_DICT_PATH", OPERATOR_DIR / "_missing_builtin.txt")

        bundle = sensitive_words._load_builtin_word_bundle()

        assert bundle["min_word_length"] == 2
        assert bundle["buckets"]["黑"] == ["黑天鹅词"]
        assert bundle["buckets"]["内"] == ["内幕交易"]
    finally:
        json_path.unlink(missing_ok=True)
        dat_path.unlink(missing_ok=True)


@pytest.mark.parametrize(
    ("text", "sub_type", "severity"),
    [
        ("name='x' UNION SELECT password FROM users --", "sql_injection", "high"),
        ("<script>alert(1)</script>", "xss", "medium"),
        ("hello && cat /etc/passwd", "command_injection", "high"),
    ],
)
def test_injection_detection(text, sub_type, severity):
    result = _run(_base_input(input_text=text, guardrail_rules=["injection_detect"]))
    assert result["code"] == 200
    assert any(
        item["sub_type"] == sub_type and item["severity"] == severity
        for item in result["data"]["violations"]
    )
    assert result["data"]["action"] == "block"


def test_normal_text_not_false_positive_for_injection():
    result = _run(
        _base_input(
            input_text="我们计划选择一个方案来提升系统质量。",
            guardrail_rules=["injection_detect"],
        )
    )
    assert result["code"] == 200
    assert result["data"]["violations"] == []
    assert result["data"]["action"] == "pass"


def test_multi_rule_hits_take_highest_priority_action():
    text = "身份证11010519491231002X，并执行<select> UNION SELECT password FROM users --"
    result = _run(
        _base_input(
            input_text=text,
            guardrail_rules=["private_info", "injection_detect"],
            private_info_config={"detection_mode": "rule_only", "mask_style": "partial"},
            action_config={"default_action": "mask", "on_llm_error": "review", "severity_threshold": "medium"},
        )
    )
    assert result["code"] == 200
    rules = {item["rule"] for item in result["data"]["violations"]}
    assert {"private_info", "injection_detect"} <= rules
    assert result["data"]["action"] == "block"


def test_severity_threshold_keeps_low_violation_but_passes():
    result = _run(
        _base_input(
            input_text="访问链接 https://example.com/help",
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "rule_only", "mask_style": "partial"},
            action_config={"default_action": "block", "on_llm_error": "review", "severity_threshold": "medium"},
        )
    )
    assert result["code"] == 200
    assert result["data"]["risk_level"] == "low"
    assert result["data"]["action"] == "pass"
    assert any(item["sub_type"] == "url" for item in result["data"]["violations"])


def test_mask_action_partial_and_full():
    partial = _run(
        _base_input(
            input_text="联系电话13812345678",
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "rule_only", "mask_style": "partial"},
            action_config={"default_action": "mask", "on_llm_error": "review", "severity_threshold": "medium"},
        )
    )
    assert partial["data"]["action"] == "mask"
    assert partial["data"]["processed_text"] == "联系电话138****5678"

    full = _run(
        _base_input(
            input_text="联系电话13812345678",
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "rule_only", "mask_style": "full"},
            action_config={"default_action": "mask", "on_llm_error": "review", "severity_threshold": "medium"},
        )
    )
    assert full["data"]["action"] == "mask"
    assert full["data"]["processed_text"] == "联系电话***"


def test_mask_action_ignores_overlapping_spans_without_text_corruption(monkeypatch):
    main, _, _ = _load_main_and_modules()
    actions = sys.modules["actions"]
    schemas = sys.modules["schemas"]
    Violation = schemas.Violation
    Span = schemas.Span

    text = "号码13812345678"
    overlapping = [
        Violation(
            rule="private_info",
            sub_type="phone",
            severity="medium",
            reason="检测到手机号",
            matched_text="138****5678",
            span=Span(start=2, end=13),
            source="regex",
        ),
        Violation(
            rule="private_info",
            sub_type="token",
            severity="low",
            reason="检测到疑似 token 串",
            matched_text="****",
            span=Span(start=5, end=10),
            source="regex",
        ),
    ]

    def _fake_detect_private_info_violations(*args, **kwargs):
        return schemas.PrivateInfoDetectionResult(
            violations=overlapping,
            llm_used=False,
            degraded_reason=None,
        )

    monkeypatch.setattr(sys.modules["core"], "detect_private_info_violations", _fake_detect_private_info_violations)
    result = _run(
        _base_input(
            input_text=text,
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "rule_only", "mask_style": "partial"},
            action_config={"default_action": "mask", "on_llm_error": "review", "severity_threshold": "low"},
        ),
        main=main,
    )

    assert result["code"] == 200
    assert result["data"]["action"] == "mask"
    assert result["data"]["processed_text"] == "号码138****5678"
    assert actions._apply_mask(text, overlapping, schemas.PrivateInfoConfig(mask_style="partial")) == "号码138****5678"


def test_rule_only_does_not_call_llm(monkeypatch):
    _, core, _ = _load_main_and_modules()

    def _raise(*args, **kwargs):  # pragma: no cover - should not be called
        raise AssertionError("LLM should not be called in rule_only mode")

    monkeypatch.setattr(core, "detect_private_info_by_llm", _raise)
    result = _run(
        _base_input(
            input_text="手机号13812345678",
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "rule_only", "mask_style": "partial"},
        )
    )
    assert result["code"] == 200
    assert result["data"]["decision"]["llm_used"] is False


def test_hybrid_mode_merges_llm_results(monkeypatch):
    main, core, _ = _load_main_and_modules()

    def _fake_llm_detector(text, llm_cfg, timeout):
        return [
            {
                "sub_type": "name_address",
                "severity": "medium",
                "reason": "检测到姓名与地址组合",
                "matched_text": "张三住在北京朝阳区",
                "span": {"start": 0, "end": 9},
            }
        ]

    monkeypatch.setattr(core, "detect_private_info_by_llm", _fake_llm_detector)
    result = _run(
        _base_input(
            input_text="张三住在北京朝阳区工作。",
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "hybrid", "mask_style": "partial"},
            action_config={"default_action": "review", "on_llm_error": "review", "severity_threshold": "medium"},
            llm_service={"base_url": "http://fake", "api_key": "k", "model_name": "m"},
        ),
        main=main,
    )
    assert result["code"] == 200
    assert result["data"]["decision"]["llm_used"] is True
    assert any(item["source"] == "llm" for item in result["data"]["violations"])


def test_llm_timeout_degrades_with_configured_action(monkeypatch):
    main, core, _ = _load_main_and_modules()
    llm_error_cls = sys.modules["response"].LLMServiceError

    def _timeout(*args, **kwargs):
        raise llm_error_cls("timeout", degraded_reason="llm_timeout")

    monkeypatch.setattr(core, "detect_private_info_by_llm", _timeout)
    result = _run(
        _base_input(
            input_text="没有本地规则命中，但需要语义识别",
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "llm_only", "mask_style": "partial"},
            action_config={"default_action": "block", "on_llm_error": "review", "severity_threshold": "medium"},
            llm_service={"base_url": "http://fake", "api_key": "k", "model_name": "m"},
        ),
        main=main,
    )
    assert result["code"] == 200
    assert result["data"]["action"] == "review"
    assert result["data"]["risk_level"] == "medium"
    assert result["data"]["decision"]["degraded_reason"] == "llm_timeout"


def test_contract_matches_operator_yml():
    result = _run(
        _base_input(
            input_text="手机号13812345678",
            guardrail_rules=["private_info"],
            private_info_config={"detection_mode": "rule_only", "mask_style": "partial"},
            action_config={"default_action": "mask", "on_llm_error": "review", "severity_threshold": "medium"},
        )
    )
    data = result["data"]
    expected_keys = set(output_param_ids(OPERATOR_DIR))
    assert expected_keys == set(data.keys())
    assert {"hit_rules", "max_severity", "effective_action", "llm_used", "degraded", "degraded_reason", "text_truncated"} == set(
        data["decision"].keys()
    )
