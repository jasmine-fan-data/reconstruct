# -*- coding: utf-8 -*-

import json
from typing import Dict, Any
from types import SimpleNamespace


class DataUtils:
    """数据处理工具类"""

    @staticmethod
    def dict_to_simplenamespace(d: Dict) -> SimpleNamespace:
        """把 dict 转成支持点号访问的对象"""
        if not isinstance(d, dict):
            return d
        return SimpleNamespace(**{k: DataUtils.dict_to_simplenamespace(v) for k, v in d.items()})

    @staticmethod
    def safe_getattr(obj: Any, attr_path: str, default=None) -> Any:
        """安全地获取嵌套属性，支持点号路径"""
        if not attr_path:
            return default

        parts = attr_path.split('.')
        current = obj

        for part in parts:
            if hasattr(current, part):
                current = getattr(current, part)
            elif isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return default

        return current

    @staticmethod
    def safe_json_dumps(data: Any, ensure_ascii: bool = False, indent: int = 2) -> str:
        """安全的JSON序列化，处理非JSON序列化对象"""

        def default_serializer(obj):
            if hasattr(obj, '__dict__'):
                return obj.__dict__
            elif hasattr(obj, 'dict'):
                return obj.dict()
            elif hasattr(obj, 'json'):
                return obj.json()
            else:
                return str(obj)

        return json.dumps(data, ensure_ascii=ensure_ascii, indent=indent, default=default_serializer)