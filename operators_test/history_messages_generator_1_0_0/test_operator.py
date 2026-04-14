# -*- coding: utf-8 -*-
"""history_messages_generator automated tests.

Run: uv run pytest operators_test/history_messages_generator_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import json
from pathlib import Path

from operators_test.utils import (
    assert_response_shape,
    load_operator_main,
    operator_dir,
    output_param_ids,
)


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("history_messages_generator_1_0_0", ROOT_DIR)


def _run(inputs):
    main = load_operator_main(OPERATOR_DIR)
    return main.run(inputs)


class TestOpenAIFormat:
    def test_openai_passthrough(self):
        raw = json.dumps(
            [
                {"role": "user", "content": "你好"},
                {"role": "assistant", "content": "你好！"},
            ],
            ensure_ascii=False,
        )
        r = _run({"raw_messages": raw, "source_format": "openai"})
        assert r["code"] == 200
        assert r["data"]["messages"] == [
            {"role": "user", "content": "你好"},
            {"role": "assistant", "content": "你好！"},
        ]
        assert r["data"]["original_turns"] == 1
        assert r["data"]["total_turns"] == 1

    def test_openai_with_system_prompt_and_query(self):
        raw = json.dumps(
            [
                {"role": "user", "content": "Q1"},
                {"role": "assistant", "content": "A1"},
            ],
            ensure_ascii=False,
        )
        r = _run(
            {
                "raw_messages": raw,
                "source_format": "openai",
                "system_prompt": "Sys",
                "query": "Q2",
            }
        )
        assert r["code"] == 200
        assert r["data"]["messages"][0] == {"role": "system", "content": "Sys"}
        assert r["data"]["messages"][-1] == {"role": "user", "content": "Q2"}

    def test_openai_missing_role(self):
        raw = json.dumps([{"content": "你好"}], ensure_ascii=False)
        r = _run({"raw_messages": raw, "source_format": "openai"})
        assert r["code"] == 400
        assert "role" in r["msg"]

    def test_openai_empty_content_filtered(self):
        raw = json.dumps(
            [
                {"role": "user", "content": ""},
                {"role": "assistant", "content": "A1"},
            ],
            ensure_ascii=False,
        )
        r = _run({"raw_messages": raw, "source_format": "openai"})
        assert r["code"] == 200
        assert r["data"]["messages"] == [{"role": "assistant", "content": "A1"}]
        assert r["data"]["original_turns"] == 0


class TestPlatformFormat:
    def test_platform_plain_answer(self):
        raw = json.dumps(
            [
                {"query": "你好", "answer": "你好！"},
            ],
            ensure_ascii=False,
        )
        r = _run({"raw_messages": raw, "source_format": "platform"})
        assert r["code"] == 200
        assert r["data"]["messages"] == [
            {"role": "user", "content": "你好"},
            {"role": "assistant", "content": "你好！"},
        ]

    def test_platform_json_answer_with_llm_answer(self):
        raw = json.dumps(
            [
                {"query": "Q1", "answer": '{"llm_answer": "A1"}'},
            ],
            ensure_ascii=False,
        )
        r = _run({"raw_messages": raw, "source_format": "platform"})
        assert r["code"] == 200
        assert r["data"]["messages"][1] == {"role": "assistant", "content": "A1"}

    def test_platform_json_answer_without_llm_answer_fallback(self):
        raw = json.dumps(
            [
                {"query": "Q1", "answer": '{"other_key": "A1"}'},
            ],
            ensure_ascii=False,
        )
        r = _run({"raw_messages": raw, "source_format": "platform"})
        assert r["code"] == 200
        # fallback to whole JSON string
        assert r["data"]["messages"][1]["content"] == '{"other_key": "A1"}'

    def test_platform_missing_query(self):
        raw = json.dumps([{"answer": "A1"}], ensure_ascii=False)
        r = _run({"raw_messages": raw, "source_format": "platform"})
        assert r["code"] == 400
        assert "query" in r["msg"]


class TestCustomFormat:
    def test_custom_basic_with_list_mapping(self):
        raw = json.dumps(
            [
                {"sender": "customer", "text": "你好"},
                {"sender": "agent", "text": "你好！"},
            ],
            ensure_ascii=False,
        )
        mapping = {
            "role_field": "sender",
            "content_field": "text",
            "role_values": [
                {"before": "customer", "after": "user"},
                {"before": "agent", "after": "assistant"},
            ],
        }
        r = _run(
            {
                "raw_messages": raw,
                "source_format": "custom",
                "field_mapping": mapping,
            }
        )
        assert r["code"] == 200
        assert r["data"]["messages"] == [
            {"role": "user", "content": "你好"},
            {"role": "assistant", "content": "你好！"},
        ]

    def test_custom_basic_with_string_list_mapping(self):
        raw = json.dumps(
            [
                {"sender": "customer", "text": "你好"},
                {"sender": "agent", "text": "你好！"},
            ],
            ensure_ascii=False,
        )
        mapping = json.dumps(
            {
                "role_field": "sender",
                "content_field": "text",
                "role_values": [
                    {"before": "customer", "after": "user"},
                    {"before": "agent", "after": "assistant"},
                ],
            },
            ensure_ascii=False,
        )
        r = _run(
            {
                "raw_messages": raw,
                "source_format": "custom",
                "field_mapping": mapping,
            }
        )
        assert r["code"] == 200
        assert r["data"]["messages"] == [
            {"role": "user", "content": "你好"},
            {"role": "assistant", "content": "你好！"},
        ]

    def test_custom_missing_field_mapping(self):
        raw = json.dumps([{"sender": "customer", "text": "你好"}], ensure_ascii=False)
        r = _run({"raw_messages": raw, "source_format": "custom"})
        assert r["code"] == 400
        assert "field_mapping" in r["msg"]

    def test_custom_invalid_role_mapping(self):
        raw = json.dumps([{"sender": "bot", "text": "你好"}], ensure_ascii=False)
        mapping = {
            "role_field": "sender",
            "content_field": "text",
            "role_values": [{"before": "customer", "after": "user"}],
        }
        r = _run(
            {
                "raw_messages": raw,
                "source_format": "custom",
                "field_mapping": mapping,
            }
        )
        assert r["code"] == 400
        assert "角色值" in r["msg"] or "映射" in r["msg"]

    def test_custom_invalid_field_mapping_json(self):
        raw = json.dumps([{"sender": "customer", "text": "你好"}], ensure_ascii=False)
        r = _run(
            {
                "raw_messages": raw,
                "source_format": "custom",
                "field_mapping": "{bad json",
            }
        )
        assert r["code"] == 400
        assert "JSON" in r["msg"]


class TestTruncation:
    def test_truncate_by_max_turns(self):
        raw = json.dumps(
            [{"query": f"Q{i}", "answer": f"A{i}"} for i in range(1, 5)],
            ensure_ascii=False,
        )
        r = _run(
            {
                "raw_messages": raw,
                "source_format": "platform",
                "max_turns": 2,
            }
        )
        assert r["code"] == 200
        assert r["data"]["original_turns"] == 4
        assert r["data"]["total_turns"] == 2
        msgs = r["data"]["messages"]
        # Should keep last 2 pairs: Q3/A3, Q4/A4
        assert msgs[0] == {"role": "user", "content": "Q3"}
        assert msgs[1] == {"role": "assistant", "content": "A3"}
        assert msgs[2] == {"role": "user", "content": "Q4"}
        assert msgs[3] == {"role": "assistant", "content": "A4"}

    def test_max_turns_does_not_count_appended_query(self):
        raw = json.dumps(
            [{"query": f"Q{i}", "answer": f"A{i}"} for i in range(1, 5)],
            ensure_ascii=False,
        )
        r = _run(
            {
                "raw_messages": raw,
                "source_format": "platform",
                "max_turns": 1,
                "query": "现在问什么？",
            }
        )
        assert r["code"] == 200
        assert r["data"]["total_turns"] == 1
        assert r["data"]["messages"][-1] == {
            "role": "user",
            "content": "现在问什么？",
        }

    def test_truncate_keeps_unpaired_tail(self):
        """截断时保留非成对的尾部消息（如末尾的 system 消息）。"""
        raw = json.dumps(
            [
                {"role": "user", "content": "Q1"},
                {"role": "assistant", "content": "A1"},
                {"role": "user", "content": "Q2"},
                {"role": "assistant", "content": "A2"},
                {"role": "system", "content": "sys_msg"},
            ],
            ensure_ascii=False,
        )
        r = _run(
            {
                "raw_messages": raw,
                "source_format": "openai",
                "max_turns": 1,
            }
        )
        assert r["code"] == 200
        msgs = r["data"]["messages"]
        # 保留最后 1 对 Q2/A2 和末尾的 system
        assert {"role": "user", "content": "Q2"} in msgs
        assert {"role": "assistant", "content": "A2"} in msgs
        assert {"role": "system", "content": "sys_msg"} in msgs
        assert {"role": "user", "content": "Q1"} not in msgs

    def test_truncate_keeps_system_before_retained_turn(self):
        """被保留轮次前连续出现的 system 消息应一并保留。"""
        raw = json.dumps(
            [
                {"role": "system", "content": "S1"},
                {"role": "user", "content": "Q1"},
                {"role": "assistant", "content": "A1"},
                {"role": "system", "content": "S2"},
                {"role": "user", "content": "Q2"},
                {"role": "assistant", "content": "A2"},
            ],
            ensure_ascii=False,
        )
        r = _run(
            {
                "raw_messages": raw,
                "source_format": "openai",
                "max_turns": 1,
            }
        )
        assert r["code"] == 200
        assert r["data"]["messages"] == [
            {"role": "system", "content": "S2"},
            {"role": "user", "content": "Q2"},
            {"role": "assistant", "content": "A2"},
        ]


class TestQueryAppend:
    def test_rewritten_query_takes_priority(self):
        r = _run(
            {
                "raw_messages": "[]",
                "source_format": "openai",
                "query": "Q",
                "rewritten_query": "RQ",
            }
        )
        assert r["code"] == 200
        assert r["data"]["messages"][-1] == {"role": "user", "content": "RQ"}

    def test_no_query_appended_when_both_empty(self):
        r = _run({"raw_messages": "[]", "source_format": "openai"})
        assert r["code"] == 200
        assert r["data"]["messages"] == []


class TestParamValidation:
    def test_inputs_not_dict(self):
        r = _run("not a dict")
        assert r["code"] == 400

    def test_raw_messages_empty(self):
        r = _run({"raw_messages": "", "source_format": "openai"})
        assert r["code"] == 400
        assert "raw_messages" in r["msg"]

    def test_raw_messages_invalid_json(self):
        r = _run({"raw_messages": "{bad", "source_format": "openai"})
        assert r["code"] == 400
        assert "JSON" in r["msg"]

    def test_raw_messages_not_array(self):
        r = _run({"raw_messages": '{"a":1}', "source_format": "openai"})
        assert r["code"] == 400

    def test_source_format_invalid(self):
        r = _run({"raw_messages": "[]", "source_format": "unknown"})
        assert r["code"] == 400
        assert "source_format" in r["msg"]

    def test_max_turns_invalid_type(self):
        r = _run(
            {
                "raw_messages": "[]",
                "source_format": "openai",
                "max_turns": "abc",
            }
        )
        assert r["code"] == 400
        assert "max_turns" in r["msg"]

    def test_max_turns_must_be_positive(self):
        r = _run(
            {
                "raw_messages": "[]",
                "source_format": "openai",
                "max_turns": 0,
            }
        )
        assert r["code"] == 400
        assert "1 到 100" in r["msg"]

    def test_max_turns_must_not_exceed_upper_bound(self):
        r = _run(
            {
                "raw_messages": "[]",
                "source_format": "openai",
                "max_turns": 101,
            }
        )
        assert r["code"] == 400
        assert "1 到 100" in r["msg"]


class TestSpecCompliance:
    def test_output_keys_match_operator_yml(self):
        r = _run({"raw_messages": "[]", "source_format": "openai"})
        assert r["code"] == 200
        assert sorted(r["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))

    def test_response_has_code_msg_data(self):
        r = _run({"raw_messages": "[]", "source_format": "openai"})
        assert_response_shape(r)

    def test_error_response_has_code_msg_data(self):
        r = _run(None)
        assert_response_shape(r)
