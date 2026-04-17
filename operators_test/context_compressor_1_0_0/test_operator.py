# -*- coding: utf-8 -*-
"""context_compressor automated tests.

Run: uv run pytest operators_test/context_compressor_1_0_0/test_operator.py -v
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from unittest import mock

from operators_test.utils import (
    assert_response_shape,
    load_operator_main,
    operator_dir,
    output_param_ids,
)


ROOT_DIR = Path(__file__).resolve().parents[2]
OPERATOR_DIR = operator_dir("context_compressor_1_0_0", ROOT_DIR)


def _run(inputs):
    main = load_operator_main(OPERATOR_DIR)
    return main.run(inputs)


class TestTruncate:
    def test_truncate_keeps_recent_messages(self):
        inputs = {
            "messages": [
                {"role": "user", "content": "Q1"},
                {"role": "assistant", "content": "A1"},
                {"role": "user", "content": "Q2"},
                {"role": "assistant", "content": "A2"},
            ],
            "strategy": "truncate",
            "max_tokens": 2,
        }
        r = _run(inputs)
        assert r["code"] == 200
        assert r["data"]["strategy"] == "truncate"
        assert r["data"]["original_tokens"] == 4
        assert r["data"]["compressed_tokens"] == 2
        assert r["data"]["messages"] == [
            {"role": "user", "content": "Q2"},
            {"role": "assistant", "content": "A2"},
        ]

    def test_truncate_prioritizes_system_messages(self):
        inputs = {
            "messages": [
                {"role": "system", "content": "Sys"},
                {"role": "user", "content": "Q1"},
                {"role": "assistant", "content": "A1"},
                {"role": "user", "content": "Q2"},
            ],
            "strategy": "truncate",
            "max_tokens": 3,
        }
        r = _run(inputs)
        assert r["code"] == 200
        assert r["data"]["messages"][0] == {"role": "system", "content": "Sys"}
        assert {"role": "user", "content": "Q2"} in r["data"]["messages"]

    def test_truncate_single_message_exceeds_limit(self):
        inputs = {
            "messages": [
                {"role": "user", "content": "这是一个很长的中文消息内容"},
            ],
            "strategy": "truncate",
            "max_tokens": 4,
        }
        r = _run(inputs)
        assert r["code"] == 200
        compressed = r["data"]["messages"][0]["content"]
        assert len(compressed) <= 4

    def test_truncate_empty_messages(self):
        inputs = {"messages": [], "strategy": "truncate", "max_tokens": 10}
        r = _run(inputs)
        assert r["code"] == 200
        assert r["data"]["messages"] == []
        assert r["data"]["original_tokens"] == 0

    def test_truncate_coerces_string_max_tokens_with_messages(self):
        inputs = {
            "messages": [
                {"role": "user", "content": "你好"},
            ],
            "strategy": "truncate",
            "max_tokens": "1",
        }
        r = _run(inputs)
        assert r["code"] == 200
        assert r["data"]["compressed_tokens"] == 1
        assert r["data"]["messages"] == [{"role": "user", "content": "你"}]

    def test_truncate_limits_system_messages_within_max_tokens(self):
        inputs = {
            "messages": [
                {"role": "system", "content": "系统提示很长"},
            ],
            "strategy": "truncate",
            "max_tokens": 2,
        }
        r = _run(inputs)
        assert r["code"] == 200
        assert r["data"]["compressed_tokens"] == 2
        assert r["data"]["messages"] == [{"role": "system", "content": "系统"}]

    def test_truncate_limits_numeric_content(self):
        inputs = {
            "messages": [
                {"role": "user", "content": "1234567890"},
            ],
            "strategy": "truncate",
            "max_tokens": 1,
        }
        r = _run(inputs)
        assert r["code"] == 200
        assert r["data"]["compressed_tokens"] == 1
        assert r["data"]["messages"] == [{"role": "user", "content": "1234567890"}]


class TestSummarize:
    @mock.patch("core.urllib.request.urlopen")
    def test_summarize_success(self, mock_urlopen):
        mock_response = mock.Mock()
        mock_response.read.return_value = json.dumps(
            {"choices": [{"message": {"content": "  用户在咨询信用卡相关事宜  "}}]}
        ).encode("utf-8")
        mock_urlopen.return_value.__enter__ = mock.Mock(return_value=mock_response)
        mock_urlopen.return_value.__exit__ = mock.Mock(return_value=False)

        inputs = {
            "messages": [
                {"role": "system", "content": "你是客服"},
                {"role": "user", "content": "你好"},
                {"role": "assistant", "content": "你好！"},
                {"role": "user", "content": "信用卡怎么提额？"},
                {"role": "assistant", "content": "可以通过手机银行申请。"},
            ],
            "strategy": "summarize",
            "max_tokens": 100,
            "reserve_turns": 1,
            "llm_service": {
                "base_url": "http://localhost/v1/chat/completions",
                "api_key": "sk-test",
                "model_name": "test-model",
            },
        }
        r = _run(inputs)
        assert r["code"] == 200
        assert r["data"]["strategy"] == "summarize"
        msgs = r["data"]["messages"]
        assert msgs[0]["role"] == "system"
        assert "前置对话摘要" in msgs[0]["content"]
        assert {"role": "user", "content": "信用卡怎么提额？"} in msgs
        assert {"role": "assistant", "content": "可以通过手机银行申请。"} in msgs

    @mock.patch("core.urllib.request.urlopen")
    def test_summarize_merges_original_system(self, mock_urlopen):
        mock_response = mock.Mock()
        mock_response.read.return_value = json.dumps({"choices": [{"message": {"content": "用户咨询信用卡"}}]}).encode(
            "utf-8"
        )
        mock_urlopen.return_value.__enter__ = mock.Mock(return_value=mock_response)
        mock_urlopen.return_value.__exit__ = mock.Mock(return_value=False)

        inputs = {
            "messages": [
                {"role": "system", "content": "原有系统提示"},
                {"role": "user", "content": "你好"},
                {"role": "assistant", "content": "你好！"},
            ],
            "strategy": "summarize",
            "max_tokens": 100,
            "llm_service": {
                "base_url": "http://localhost/v1/chat/completions",
                "api_key": "sk-test",
                "model_name": "test-model",
            },
        }
        r = _run(inputs)
        assert r["code"] == 200
        system_content = r["data"]["messages"][0]["content"]
        assert "原有系统提示" in system_content
        assert "前置对话摘要" in system_content

    @mock.patch("core.urllib.request.urlopen")
    def test_summarize_accepts_string_reserve_turns(self, mock_urlopen):
        mock_response = mock.Mock()
        mock_response.read.return_value = json.dumps({"choices": [{"message": {"content": "历史摘要"}}]}).encode(
            "utf-8"
        )
        mock_urlopen.return_value.__enter__ = mock.Mock(return_value=mock_response)
        mock_urlopen.return_value.__exit__ = mock.Mock(return_value=False)

        inputs = {
            "messages": [
                {"role": "system", "content": "系统规则"},
                {"role": "user", "content": "第一问"},
                {"role": "assistant", "content": "第一答"},
                {"role": "user", "content": "第二问"},
            ],
            "strategy": "summarize",
            "max_tokens": 100,
            "reserve_turns": "1",
            "llm_service": {
                "base_url": "http://localhost/v1/chat/completions",
                "api_key": "sk-test",
                "model_name": "test-model",
            },
        }
        r = _run(inputs)
        assert r["code"] == 200
        assert r["data"]["messages"] == [
            {"role": "system", "content": "系统规则\n前置对话摘要：历史摘要"},
            {"role": "user", "content": "第二问"},
        ]

    @mock.patch("core.urllib.request.urlopen")
    def test_summarize_with_zero_reserve_turns_compresses_all_history(self, mock_urlopen):
        mock_response = mock.Mock()
        mock_response.read.return_value = json.dumps({"choices": [{"message": {"content": "全部历史摘要"}}]}).encode(
            "utf-8"
        )
        mock_urlopen.return_value.__enter__ = mock.Mock(return_value=mock_response)
        mock_urlopen.return_value.__exit__ = mock.Mock(return_value=False)

        inputs = {
            "messages": [
                {"role": "system", "content": "系统规则"},
                {"role": "user", "content": "第一问"},
                {"role": "assistant", "content": "第一答"},
                {"role": "user", "content": "第二问"},
            ],
            "strategy": "summarize",
            "max_tokens": 100,
            "reserve_turns": 0,
            "llm_service": {
                "base_url": "http://localhost/v1/chat/completions",
                "api_key": "sk-test",
                "model_name": "test-model",
            },
        }
        r = _run(inputs)
        assert r["code"] == 200
        assert r["data"]["messages"] == [{"role": "system", "content": "系统规则\n前置对话摘要：全部历史摘要"}]

    @mock.patch("core.urllib.request.urlopen")
    def test_summarize_limits_history_before_calling_llm(self, mock_urlopen):
        captured_request = {}

        def _fake_urlopen(request, timeout=60):
            captured_request["payload"] = json.loads(request.data.decode("utf-8"))
            mock_response = mock.Mock()
            mock_response.read.return_value = json.dumps({"choices": [{"message": {"content": "历史摘要"}}]}).encode(
                "utf-8"
            )
            context = mock.Mock()
            context.__enter__ = mock.Mock(return_value=mock_response)
            context.__exit__ = mock.Mock(return_value=False)
            return context

        mock_urlopen.side_effect = _fake_urlopen

        messages = [{"role": "system", "content": "系统规则"}]
        for idx in range(300):
            messages.append({"role": "user", "content": f"第{idx}轮用户问题 " + ("A" * 20)})
            messages.append({"role": "assistant", "content": f"第{idx}轮助手回答 " + ("B" * 20)})

        inputs = {
            "messages": messages,
            "strategy": "summarize",
            "max_tokens": 100,
            "reserve_turns": 1,
            "llm_service": {
                "base_url": "http://localhost/v1/chat/completions",
                "api_key": "sk-test",
                "model_name": "test-model",
            },
        }

        r = _run(inputs)

        assert r["code"] == 200
        prompt = captured_request["payload"]["messages"][0]["content"]
        assert "第0轮用户问题" not in prompt
        assert "第299轮用户问题" not in prompt
        assert "第298轮用户问题" in prompt


class TestExtractKey:
    @mock.patch("core.urllib.request.urlopen")
    def test_extract_key_success(self, mock_urlopen):
        mock_response = mock.Mock()
        mock_response.read.return_value = json.dumps(
            {"choices": [{"message": {"content": "  用户意图：咨询信用卡提额；已知条件：无  "}}]}
        ).encode("utf-8")
        mock_urlopen.return_value.__enter__ = mock.Mock(return_value=mock_response)
        mock_urlopen.return_value.__exit__ = mock.Mock(return_value=False)

        inputs = {
            "messages": [
                {"role": "user", "content": "你好"},
                {"role": "assistant", "content": "你好！"},
                {"role": "user", "content": "信用卡怎么提额？"},
                {"role": "assistant", "content": "可以通过手机银行申请。"},
            ],
            "strategy": "extract_key",
            "max_tokens": 100,
            "reserve_turns": 1,
            "llm_service": {
                "base_url": "http://localhost/v1/chat/completions",
                "api_key": "sk-test",
                "model_name": "test-model",
            },
        }
        r = _run(inputs)
        assert r["code"] == 200
        assert r["data"]["strategy"] == "extract_key"
        msgs = r["data"]["messages"]
        assert msgs[0]["role"] == "system"
        assert "已提取的关键信息" in msgs[0]["content"]

    @mock.patch("core.urllib.request.urlopen")
    def test_extract_key_no_history_fallback_truncate(self, mock_urlopen):
        """当 messages 数量刚好等于 reserve_turns 时，没有历史可提取，直接走 truncate。"""
        mock_response = mock.Mock()
        mock_response.read.return_value = json.dumps({"choices": [{"message": {"content": " irrelevant "}}]}).encode(
            "utf-8"
        )
        mock_urlopen.return_value.__enter__ = mock.Mock(return_value=mock_response)
        mock_urlopen.return_value.__exit__ = mock.Mock(return_value=False)

        inputs = {
            "messages": [
                {"role": "user", "content": "你好"},
                {"role": "assistant", "content": "你好！"},
            ],
            "strategy": "extract_key",
            "max_tokens": 100,
            "reserve_turns": 1,
            "llm_service": {
                "base_url": "http://localhost/v1/chat/completions",
                "api_key": "sk-test",
                "model_name": "test-model",
            },
        }
        r = _run(inputs)
        assert r["code"] == 200
        assert r["data"]["strategy"] == "truncate"
        # 保留了最近 1 轮（user+assistant）
        assert len(r["data"]["messages"]) == 2


class TestParamValidation:
    def test_messages_not_list(self):
        r = _run({"messages": "not list", "strategy": "truncate"})
        assert r["code"] == 400
        assert "messages" in r["msg"]

    def test_message_missing_role(self):
        r = _run({"messages": [{"content": "hi"}], "strategy": "truncate"})
        assert r["code"] == 400
        assert "role" in r["msg"]

    def test_message_missing_content(self):
        r = _run({"messages": [{"role": "user"}], "strategy": "truncate"})
        assert r["code"] == 400
        assert "content" in r["msg"]

    def test_strategy_invalid(self):
        r = _run({"messages": [], "strategy": "unknown"})
        assert r["code"] == 400
        assert "strategy" in r["msg"]

    def test_max_tokens_out_of_range(self):
        r = _run({"messages": [], "strategy": "truncate", "max_tokens": 0})
        assert r["code"] == 400
        assert "max_tokens" in r["msg"]

    def test_max_tokens_string_coercion(self):
        r = _run({"messages": [], "strategy": "truncate", "max_tokens": "10"})
        assert r["code"] == 200
        assert r["data"]["compressed_tokens"] == 0

    def test_reserve_turns_negative(self):
        r = _run({"messages": [], "strategy": "truncate", "reserve_turns": -1})
        assert r["code"] == 400
        assert "reserve_turns" in r["msg"]

    def test_llm_service_missing_for_summarize(self):
        r = _run({"messages": [], "strategy": "summarize"})
        assert r["code"] == 400
        assert "llm_service" in r["msg"]

    def test_llm_service_missing_base_url(self):
        r = _run(
            {
                "messages": [],
                "strategy": "summarize",
                "llm_service": {"api_key": "x", "model_name": "m"},
            }
        )
        assert r["code"] == 400
        assert "base_url" in r["msg"]

    def test_inputs_not_dict(self):
        r = _run("not dict")
        assert r["code"] == 400

    def test_message_accepts_non_string_role_and_content_when_keys_exist(self):
        r = _run({"messages": [{"role": 1, "content": 12345}], "strategy": "truncate", "max_tokens": 1})
        assert r["code"] == 200
        assert r["data"]["compressed_tokens"] == 1


class TestErrorHandling:
    @mock.patch("core.urllib.request.urlopen")
    def test_summarize_llm_timeout(self, mock_urlopen):
        mock_urlopen.side_effect = Exception("Connection timeout")

        inputs = {
            "messages": [
                {"role": "user", "content": "你好"},
                {"role": "assistant", "content": "你好！"},
                {"role": "user", "content": "问题"},
            ],
            "strategy": "summarize",
            "max_tokens": 100,
            "llm_service": {
                "base_url": "http://localhost/v1/chat/completions",
                "api_key": "sk-test",
                "model_name": "test-model",
            },
        }
        r = _run(inputs)
        assert r["code"] == 500
        assert "业务处理失败" in r["msg"]

    @mock.patch("core.urllib.request.urlopen")
    def test_extract_key_llm_timeout(self, mock_urlopen):
        mock_urlopen.side_effect = Exception("Connection timeout")

        inputs = {
            "messages": [
                {"role": "user", "content": "你好"},
                {"role": "assistant", "content": "你好！"},
                {"role": "user", "content": "问题"},
            ],
            "strategy": "extract_key",
            "max_tokens": 100,
            "llm_service": {
                "base_url": "http://localhost/v1/chat/completions",
                "api_key": "sk-test",
                "model_name": "test-model",
            },
        }
        r = _run(inputs)
        assert r["code"] == 500
        assert "业务处理失败" in r["msg"]


class TestSpecCompliance:
    def test_output_keys_match_operator_yml(self):
        r = _run({"messages": [], "strategy": "truncate"})
        assert r["code"] == 200
        assert sorted(r["data"].keys()) == sorted(output_param_ids(OPERATOR_DIR))

    def test_response_has_code_msg_data(self):
        r = _run({"messages": [], "strategy": "truncate"})
        assert_response_shape(r)

    def test_error_response_has_code_msg_data(self):
        r = _run(None)
        assert_response_shape(r)


class TestLogging:
    def test_repeated_load_does_not_duplicate_handlers(self):
        logger = logging.getLogger("log")
        logger.handlers.clear()

        for _ in range(3):
            load_operator_main(OPERATOR_DIR)

        assert len(logger.handlers) == 1
