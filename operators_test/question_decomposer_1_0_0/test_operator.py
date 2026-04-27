"""question_decomposer_1_0_0 单元测试。

Run: uv run pytest operators_test/question_decomposer_1_0_0/test_operator.py -v
"""

import json
import os
import sys
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "operators_mock", "question_decomposer_1_0_0"),
)

import main as operator_main
from core import build_decompose_messages, build_single_question_result, decompose_question, parse_llm_response


def _llm_service():
    return {
        "base_url": "http://fake/v1/chat/completions",
        "api_key": "sk-test",
        "model_name": "test-model",
    }


def _mock_llm_response(payload):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"choices": [{"message": {"content": json.dumps(payload, ensure_ascii=False)}}]}
    return mock_resp


def test_build_decompose_messages_contains_question_and_question_schema():
    messages = build_decompose_messages(
        question="信用卡年费怎么减免，白金卡和普卡有什么区别？",
        max_sub_questions=3,
    )
    assert messages[0]["role"] == "system"
    assert "question_type" not in messages[1]["content"]
    assert "白金卡和普卡" in messages[1]["content"]


def test_parse_llm_response_accepts_code_block():
    raw = (
        "```json\n"
        '{"need_decompose": true, "sub_questions": [{"id": "q1", "question": "白金信用卡年费如何减免？"}]}'
        "\n```"
    )
    parsed = parse_llm_response(raw)
    assert parsed["need_decompose"] is True
    assert parsed["sub_questions"][0]["id"] == "q1"


def test_parse_llm_response_rejects_invalid_json():
    assert parse_llm_response("not json") is None
    assert parse_llm_response('{"need_decompose": true}') is None


def test_build_single_question_result_contains_only_id_and_question():
    result = build_single_question_result("白金卡和普卡哪个更适合我？")
    assert result == {
        "need_decompose": False,
        "sub_questions": [
            {
                "id": "q1",
                "question": "白金卡和普卡哪个更适合我？",
            }
        ],
    }


def test_decompose_question_returns_structured_result():
    with patch(
        "core.requests.post",
        return_value=_mock_llm_response(
            {
                "need_decompose": True,
                "sub_questions": [
                    {
                        "id": "q1",
                        "question": "白金信用卡年费如何减免？",
                    },
                    {
                        "id": "q2",
                        "question": "白金信用卡和普通信用卡有哪些区别？",
                    },
                ],
            }
        ),
    ):
        result = decompose_question(
            question="白金信用卡年费怎么减免，和普通信用卡有什么区别？",
            llm_service=_llm_service(),
            max_sub_questions=3,
        )
    assert result["need_decompose"] is True
    assert len(result["sub_questions"]) == 2
    assert all("question_type" not in item for item in result["sub_questions"])


def test_decompose_question_falls_back_when_result_invalid():
    with patch(
        "core.requests.post",
        return_value=_mock_llm_response(
            {
                "need_decompose": True,
                "sub_questions": [
                    {
                        "id": "q1",
                        "question": "这个怎么办？",
                    }
                ],
            }
        ),
    ):
        result = decompose_question(
            question="信用卡年费怎么减免？",
            llm_service=_llm_service(),
            max_sub_questions=3,
        )
    assert result["need_decompose"] is False
    assert result["sub_questions"][0]["question"] == "信用卡年费怎么减免？"


def test_decompose_question_raises_on_http_failure():
    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.text = "Internal Server Error"
    with patch("core.requests.post", return_value=mock_resp):
        with pytest.raises(RuntimeError):
            decompose_question(
                question="测试问题",
                llm_service=_llm_service(),
                max_sub_questions=3,
            )


def test_validate_accepts_valid_input():
    ok, msg = operator_main._validate_inputs(
        {
            "question": "信用卡年费怎么减免？",
            "llm_service": _llm_service(),
            "max_sub_questions": 3,
        }
    )
    assert ok is True
    assert msg == ""


@pytest.mark.parametrize(
    "payload",
    [
        {"question": "", "llm_service": _llm_service()},
        {"question": "测试"},
        {"question": "测试", "llm_service": {"base_url": "http://fake", "api_key": "k"}},
    ],
)
def test_validate_rejects_required_fields(payload):
    ok, msg = operator_main._validate_inputs(payload)
    assert ok is False
    assert msg


@pytest.mark.parametrize("value", [0, 6, "bad", True])
def test_validate_rejects_invalid_max_sub_questions(value):
    ok, msg = operator_main._validate_inputs(
        {
            "question": "测试",
            "llm_service": _llm_service(),
            "max_sub_questions": value,
        }
    )
    assert ok is False
    assert "max_sub_questions" in msg


def test_run_returns_success_with_decomposed_result():
    with patch.object(
        operator_main,
        "decompose_question",
        return_value={
            "need_decompose": True,
            "sub_questions": [
                {"id": "q1", "question": "白金信用卡年费如何减免？"},
                {"id": "q2", "question": "白金信用卡和普通信用卡有哪些区别？"},
            ],
        },
    ):
        result = operator_main.run({"question": "测试问题", "llm_service": _llm_service()})
    assert result["code"] == 200
    assert result["data"]["need_decompose"] is True
    assert all("question_type" not in item for item in result["data"]["sub_questions"])


def test_run_returns_success_with_single_question_fallback():
    with patch.object(
        operator_main,
        "decompose_question",
        return_value=build_single_question_result("白金卡和普卡哪个更适合我？"),
    ):
        result = operator_main.run({"question": "白金卡和普卡哪个更适合我？", "llm_service": _llm_service()})
    assert result["code"] == 200
    assert result["data"]["need_decompose"] is False


def test_run_returns_param_fail_without_calling_core():
    with patch.object(operator_main, "decompose_question") as mock_decompose:
        result = operator_main.run({"question": "", "llm_service": _llm_service()})
    assert result["code"] == 400
    assert result["data"] == {}
    mock_decompose.assert_not_called()


def test_run_returns_business_fail_when_core_raises():
    with patch.object(operator_main, "decompose_question", side_effect=RuntimeError("LLM服务调用失败")):
        result = operator_main.run({"question": "测试问题", "llm_service": _llm_service()})
    assert result["code"] == 500
    assert result["data"] == {"need_decompose": False, "sub_questions": []}
    assert "LLM服务调用失败" in result["msg"]
