# -*- coding: utf-8 -*-

import hashlib
from pathlib import Path


class HashUtils:
    """哈希工具类"""

    @staticmethod
    def calculate_file_md5(file_path: Path) -> str:
        """
        计算文件的MD5哈希值

        Args:
            file_path: 文件路径

        Returns:
            文件的MD5哈希值
        """
        md5_hash = hashlib.md5()

        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                md5_hash.update(chunk)

        return md5_hash.hexdigest()

    @staticmethod
    def verify_file_md5(file_path: Path, expected_md5: str) -> bool:
        """
        验证文件的MD5哈希值

        Args:
            file_path: 文件路径
            expected_md5: 预期的MD5哈希值

        Returns:
            MD5哈希值是否匹配
        """
        if not file_path.exists():
            return False

        actual_md5 = HashUtils.calculate_file_md5(file_path)
        return actual_md5 == expected_md5.lower()

    @staticmethod
    def hash_string(text: str) -> str:
        """
        计算字符串的MD5哈希值

        Args:
            text: 输入字符串

        Returns:
            字符串的MD5哈希值
        """
        return hashlib.md5(text.encode('utf-8')).hexdigest()