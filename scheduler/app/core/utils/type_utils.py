# -*- coding: utf-8 -*-

from typing import Union


class TypeUtils:
    """类型转换工具类"""

    @staticmethod
    def str_to_bool(value: Union[str, bool, int]) -> bool:
        """
        将各种格式的布尔值转换为Python布尔值
        支持: true, True, "true", "True", "1", 1, "yes", "on" 等
        """
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            return bool(value)
        if isinstance(value, str):
            value_lower = value.strip().lower()
            if value_lower in ('true', '1', 'yes', 'on', 't', 'y'):
                return True
            elif value_lower in ('false', '0', 'no', 'off', 'f', 'n'):
                return False
        return bool(value)

    @staticmethod
    def normalize_bool_string(value: str) -> str:
        """将各种布尔值字符串统一为 'true' 或 'false'"""
        if TypeUtils.str_to_bool(value):
            return 'true'
        return 'false'