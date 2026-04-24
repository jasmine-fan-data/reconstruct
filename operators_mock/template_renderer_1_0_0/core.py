# -*- coding: utf-8 -*-

import re
from typing import List, Dict, Any


def extract_placeholders(template_text: str) -> List[str]:
    """按首次出现顺序提取模板中的唯一占位符名称。

    Args:
        template_text: 包含 {{placeholder}} 语法的模板文本。

    Returns:
        去重后的占位符名称列表。
    """
    pattern = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")
    seen = set()
    result = []
    for match in pattern.finditer(template_text):
        name = match.group(1)
        if name not in seen:
            seen.add(name)
            result.append(name)
    return result


def render_template(
    template_text: str,
    template_data: Dict[str, Any],
    missing_field_strategy: str,
) -> Dict[str, Any]:
    """使用 template_data 替换模板占位符。

    Args:
        template_text: 包含 {{placeholder}} 语法的模板文本。
        template_data: 占位符名称到替换值的映射。
        missing_field_strategy: 缺失字段处理方式。

    Returns:
        渲染结果，包含 rendered_text、matched_fields、missing_fields。

    Raises:
        ValueError: missing_field_strategy 为 fail 且存在缺失字段时抛出。
    """
    placeholders = extract_placeholders(template_text)

    if not placeholders:
        return {
            "rendered_text": template_text,
            "matched_fields": [],
            "missing_fields": [],
        }

    matched_fields = []
    missing_fields = []
    rendered_text = template_text

    for field in placeholders:
        if field in template_data:
            matched_fields.append(field)
            value = str(template_data[field])
            rendered_text = rendered_text.replace(f"{{{{{field}}}}}", value)
        else:
            missing_fields.append(field)
            if missing_field_strategy == "fail":
                raise ValueError(f"模板缺失字段: {field}")
            elif missing_field_strategy == "empty_string":
                rendered_text = rendered_text.replace(f"{{{{{field}}}}}", "")
            # "keep_placeholder": leave as-is

    return {
        "rendered_text": rendered_text,
        "matched_fields": matched_fields,
        "missing_fields": missing_fields,
    }
