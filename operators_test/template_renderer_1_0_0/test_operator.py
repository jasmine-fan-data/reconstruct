# -*- coding: utf-8 -*-

import json
import os
import sys

import pytest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "operators_mock", "template_renderer_1_0_0"),
)

from core import extract_placeholders, render_template
from main import run
from response import ResponseCode
from scripts.check_operators_spec import validate_operator_package


class TestExtractPlaceholders:
    """Tests for extract_placeholders function."""

    def test_basic_extraction(self):
        """Extract multiple distinct placeholders in order."""
        template = "Hello {{name}}, your score is {{score}}."
        result = extract_placeholders(template)
        assert result == ["name", "score"]

    def test_duplicate_placeholders(self):
        """Deduplicate placeholders, preserving first-occurrence order."""
        template = "{{name}} and {{name}} again"
        result = extract_placeholders(template)
        assert result == ["name"]

    def test_no_placeholders(self):
        """Return empty list when no placeholders present."""
        template = "Hello world"
        result = extract_placeholders(template)
        assert result == []

    def test_invalid_placeholder_rejected(self):
        """Reject placeholders starting with digit or containing invalid chars."""
        template = "{{123abc}} {{a-b}}"
        result = extract_placeholders(template)
        assert result == []


class TestRenderTemplate:
    """Tests for render_template function."""

    def test_successful_render(self):
        """All placeholders matched — return rendered text and matched fields."""
        template = "Hello {{name}}"
        data = {"name": "World"}
        result = render_template(template, data, "keep_placeholder")
        assert result == {
            "rendered_text": "Hello World",
            "matched_fields": ["name"],
            "missing_fields": [],
        }

    def test_missing_field_keep_placeholder(self):
        """Missing fields left as-is when strategy is keep_placeholder."""
        template = "Hello {{name}}, from {{city}}"
        data = {"name": "Alice"}
        result = render_template(template, data, "keep_placeholder")
        assert result == {
            "rendered_text": "Hello Alice, from {{city}}",
            "matched_fields": ["name"],
            "missing_fields": ["city"],
        }

    def test_missing_field_empty_string(self):
        """Missing fields replaced with empty string when strategy is empty_string."""
        template = "Hello {{name}}, from {{city}}"
        data = {"name": "Alice"}
        result = render_template(template, data, "empty_string")
        assert result == {
            "rendered_text": "Hello Alice, from ",
            "matched_fields": ["name"],
            "missing_fields": ["city"],
        }

    def test_missing_field_fail(self):
        """Raise a plain error when strategy is fail and field is missing."""
        template = "Hello {{name}}"
        data = {}
        with pytest.raises(ValueError, match="name"):
            render_template(template, data, "fail")

    def test_no_placeholders(self):
        """Template without placeholders returns original text."""
        template = "Hello world"
        data = {}
        result = render_template(template, data, "keep_placeholder")
        assert result == {
            "rendered_text": "Hello world",
            "matched_fields": [],
            "missing_fields": [],
        }

    def test_multiple_occurrences(self):
        """All occurrences of a placeholder are replaced."""
        template = "{{name}} says hello to {{name}}"
        data = {"name": "Alice"}
        result = render_template(template, data, "keep_placeholder")
        assert result == {
            "rendered_text": "Alice says hello to Alice",
            "matched_fields": ["name"],
            "missing_fields": [],
        }


class TestRun:
    """Integration tests for the run() entry point."""

    def test_run_success(self):
        """Run with valid inputs returns SUCCESS and correct rendered_text."""
        inputs = {
            "template_text": "Hello {{name}}, welcome to {{city}}!",
            "template_data": {"name": "Alice", "city": "Beijing"},
            "missing_field_strategy": "keep_placeholder",
        }
        result = run(inputs)
        assert result["code"] == ResponseCode.SUCCESS
        assert result["data"]["rendered_text"] == "Hello Alice, welcome to Beijing!"

    def test_run_accepts_template_data_json_string(self):
        """Run accepts platform-friendly JSON string template_data."""
        inputs = {
            "template_text": "Hello {{name}}, score {{score}}, active {{active}}",
            "template_data": json.dumps({"name": "Alice", "score": 98, "active": True}, ensure_ascii=False),
            "missing_field_strategy": "keep_placeholder",
        }
        result = run(inputs)
        assert result["code"] == ResponseCode.SUCCESS
        assert result["data"]["rendered_text"] == "Hello Alice, score 98, active True"

    def test_run_preserves_template_text_boundary_whitespace(self):
        """Template leading and trailing whitespace belongs to rendered text."""
        inputs = {
            "template_text": "\n  Hello {{name}}  \n",
            "template_data": {"name": "Alice"},
        }
        result = run(inputs)
        assert result["code"] == ResponseCode.SUCCESS
        assert result["data"]["rendered_text"] == "\n  Hello Alice  \n"

    def test_run_missing_template_text(self):
        """Run with empty template_text returns PARAM_FAIL."""
        inputs = {
            "template_text": "",
            "template_data": {},
        }
        result = run(inputs)
        assert result["code"] == ResponseCode.PARAM_FAIL

    def test_run_invalid_inputs_type(self):
        """Run with non-object inputs returns PARAM_FAIL instead of BUSINESS_FAIL."""
        result = run("not a dict")
        assert result["code"] == ResponseCode.PARAM_FAIL

    def test_run_invalid_template_data_type(self):
        """Run with non-dict template_data returns PARAM_FAIL."""
        inputs = {
            "template_text": "Hello {{name}}",
            "template_data": "not a dict",
        }
        result = run(inputs)
        assert result["code"] == ResponseCode.PARAM_FAIL

    def test_run_invalid_template_data_json(self):
        """Run with invalid template_data JSON returns PARAM_FAIL."""
        inputs = {
            "template_text": "Hello {{name}}",
            "template_data": "{bad json",
        }
        result = run(inputs)
        assert result["code"] == ResponseCode.PARAM_FAIL

    def test_run_template_data_json_array_rejected(self):
        """Run requires JSON template_data to be an object."""
        inputs = {
            "template_text": "Hello {{name}}",
            "template_data": '["name"]',
        }
        result = run(inputs)
        assert result["code"] == ResponseCode.PARAM_FAIL

    def test_run_invalid_strategy(self):
        """Run with invalid missing_field_strategy returns PARAM_FAIL."""
        inputs = {
            "template_text": "Hello {{name}}",
            "template_data": {"name": "Alice"},
            "missing_field_strategy": "invalid",
        }
        result = run(inputs)
        assert result["code"] == ResponseCode.PARAM_FAIL

    def test_run_fail_strategy(self):
        """Run with strategy='fail' and missing field returns PARAM_FAIL with field name."""
        inputs = {
            "template_text": "Hello {{name}}",
            "template_data": {},
            "missing_field_strategy": "fail",
        }
        result = run(inputs)
        assert result["code"] == ResponseCode.PARAM_FAIL
        assert "name" in result["msg"]


class TestOperatorSpec:
    """Tests for operator.yml compatibility with repository rules."""

    def test_operator_yml_passes_spec_validation(self):
        """operator.yml follows the repository operator specification."""
        operator_dir = os.path.join(
            os.path.dirname(__file__),
            "..",
            "..",
            "operators_mock",
            "template_renderer_1_0_0",
        )
        assert validate_operator_package(operator_dir)
