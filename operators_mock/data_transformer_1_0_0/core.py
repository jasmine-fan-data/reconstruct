# -*- coding: utf-8 -*-
"""
数据转换算子核心逻辑。

支持格式互转（str/JSON/XML/CSV）与编码转换（Base64/URL），全部使用 Python 标准库。
"""

import base64
import csv
import io
import json
import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, List
from urllib.parse import quote, unquote

SUPPORTED_TRANSFORM_TYPES = frozenset({
    "str_to_json",
    "json_to_str",
    "json_to_xml",
    "xml_to_json",
    "json_to_csv",
    "csv_to_json",
    "base64_encode",
    "base64_decode",
    "url_encode",
    "url_decode",
})


def _str_to_json(input_data: str, config: Dict[str, Any]) -> str:
    """解析 JSON 字符串并重新序列化（校验与规范化）。"""
    data = json.loads(input_data)
    indent = config.get("indent", None)
    if indent is not None and not isinstance(indent, int):
        indent = 2
    ensure_ascii = config.get("ensure_ascii", False)
    sort_keys = config.get("sort_keys", False)
    return json.dumps(data, ensure_ascii=ensure_ascii, sort_keys=sort_keys, indent=indent)


def _json_to_str(input_data: str, config: Dict[str, Any]) -> str:
    """将 JSON 字符串格式化为带缩进/排序的字符串。"""
    obj = json.loads(input_data)
    indent = config.get("indent", 2)
    ensure_ascii = config.get("ensure_ascii", False)
    sort_keys = config.get("sort_keys", False)
    return json.dumps(obj, ensure_ascii=ensure_ascii, sort_keys=sort_keys, indent=indent)


def _dict_to_xml_element(parent: ET.Element, key: str, value: Any, item_element: str) -> None:
    """递归将 dict/list 写入 ElementTree。"""
    if isinstance(value, dict):
        child = ET.SubElement(parent, key)
        for k, v in value.items():
            _dict_to_xml_element(child, k, v, item_element)
    elif isinstance(value, list):
        child = ET.SubElement(parent, key)
        for item in value:
            _dict_to_xml_element(child, item_element, item, item_element)
    elif value is not None:
        elem = ET.SubElement(parent, key)
        elem.text = str(value)
    else:
        ET.SubElement(parent, key)


def _json_to_xml(input_data: str, config: Dict[str, Any]) -> str:
    """JSON 字符串转 XML 字符串。"""
    data = json.loads(input_data)
    root_element = config.get("root_element", "root")
    item_element = config.get("item_element", "item")

    root = ET.Element(root_element)
    if isinstance(data, dict):
        for k, v in data.items():
            _dict_to_xml_element(root, k, v, item_element)
    elif isinstance(data, list):
        for item in data:
            _dict_to_xml_element(root, item_element, item, item_element)
    else:
        root.text = str(data)

    return _element_to_xml_string(root)


def _element_to_xml_string(elem: ET.Element) -> str:
    """将 Element 转为 XML 字符串（无声明）。"""
    rough = ET.tostring(elem, encoding="unicode", method="xml")
    return rough


def _xml_to_json_simple(elem: ET.Element) -> Any:
    """简单规则：有子元素则转为 dict（子 tag 为 key），无子元素则取 text。"""
    if len(elem) == 0:
        return (elem.text or "").strip()
    d: Dict[str, Any] = {}
    for c in elem:
        if not isinstance(c.tag, str) or c.tag.startswith("{"):
            continue
        tag = re.sub(r"^{[^}]+}", "", c.tag) or "item"
        val = _xml_to_json_simple(c)
        if tag in d:
            if not isinstance(d[tag], list):
                d[tag] = [d[tag]]
            d[tag].append(val)
        else:
            d[tag] = val
    return d


def _xml_to_json(input_data: str, config: Dict[str, Any]) -> str:
    """XML 字符串转 JSON 字符串。"""
    root = ET.fromstring(input_data)
    obj = _xml_to_json_simple(root)
    indent = config.get("indent", 2)
    ensure_ascii = config.get("ensure_ascii", False)
    return json.dumps(obj, ensure_ascii=ensure_ascii, indent=indent)


def _json_to_csv(input_data: str, config: Dict[str, Any]) -> str:
    """JSON 数组（元素为对象）转 CSV 字符串。"""
    data = json.loads(input_data)
    if not isinstance(data, list):
        data = [data]
    if not data:
        return ""
    delimiter = config.get("delimiter", ",")
    include_header = config.get("include_header", True)
    if config.get("fields"):
        fields = config["fields"]
    else:
        all_keys: List[str] = []
        for row in data:
            if isinstance(row, dict):
                for k in row:
                    if k not in all_keys:
                        all_keys.append(k)
        fields = all_keys

    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=fields, delimiter=delimiter, extrasaction="ignore")
    if include_header:
        writer.writeheader()
    for row in data:
        if isinstance(row, dict):
            writer.writerow(row)
        else:
            writer.writerow({fields[0]: row} if fields else {})
    return out.getvalue().rstrip("\r\n")


def _csv_to_json(input_data: str, config: Dict[str, Any]) -> str:
    """CSV 字符串转 JSON 数组。"""
    delimiter = config.get("delimiter", ",")
    has_header = config.get("has_header", True)
    reader = csv.reader(io.StringIO(input_data), delimiter=delimiter)
    rows = list(reader)
    if not rows:
        return "[]"
    if has_header:
        headers = rows[0]
        data = [dict(zip(headers, row)) for row in rows[1:]]
    else:
        data = [row for row in rows]
    indent = config.get("indent", 2)
    return json.dumps(data, ensure_ascii=False, indent=indent)


def _base64_encode(input_data: str, config: Dict[str, Any]) -> str:
    """字符串 Base64 编码。"""
    encoding = config.get("encoding", "utf-8")
    raw = input_data.encode(encoding)
    return base64.b64encode(raw).decode("ascii")


def _base64_decode(input_data: str, config: Dict[str, Any]) -> str:
    """Base64 解码为字符串。"""
    encoding = config.get("encoding", "utf-8")
    raw = base64.b64decode(input_data)
    return raw.decode(encoding)


def _url_encode(input_data: str, config: Dict[str, Any]) -> str:
    """URL 编码。"""
    encoding = config.get("encoding", "utf-8")
    safe = config.get("safe", "")
    return quote(input_data, safe=safe, encoding=encoding)


def _url_decode(input_data: str, config: Dict[str, Any]) -> str:
    """URL 解码。"""
    encoding = config.get("encoding", "utf-8")
    return unquote(input_data, encoding=encoding)


_DISPATCHER = {
    "str_to_json": _str_to_json,
    "json_to_str": _json_to_str,
    "json_to_xml": _json_to_xml,
    "xml_to_json": _xml_to_json,
    "json_to_csv": _json_to_csv,
    "csv_to_json": _csv_to_json,
    "base64_encode": _base64_encode,
    "base64_decode": _base64_decode,
    "url_encode": _url_encode,
    "url_decode": _url_decode,
}


def transform(input_data: str, transform_type: str, config: Dict[str, Any] | None = None) -> str:
    """
    根据 transform_type 执行对应数据转换。

    Args:
        input_data: 待转换的输入字符串。
        transform_type: 转换类型，见 SUPPORTED_TRANSFORM_TYPES。
        config: 类型相关配置，可为空字典。

    Returns:
        转换后的字符串。

    Raises:
        ValueError: transform_type 不支持时。
    """
    if transform_type not in SUPPORTED_TRANSFORM_TYPES:
        raise ValueError(f"不支持的 transform_type: {transform_type}，支持: {sorted(SUPPORTED_TRANSFORM_TYPES)}")
    cfg = config or {}
    return _DISPATCHER[transform_type](input_data, cfg)
