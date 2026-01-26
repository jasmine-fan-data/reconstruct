# -*- coding: utf-8 -*-

import re
from urllib.parse import urlparse
from loguru import logger


def parse_endpoint_url(endpoint: str) -> tuple:
    """
    解析端点URL

    Args:
        endpoint: 端点URL

    Returns:
        (clean_endpoint, bucket_name) 元组
    """

    original_endpoint = endpoint

    if not endpoint.startswith(('http://', 'https://')):
        endpoint = f'http://{endpoint}'

    try:
        parsed = urlparse(endpoint)
        clean_endpoint = parsed.netloc

        if parsed.port:
            clean_endpoint = f"{parsed.hostname}:{parsed.port}"
        else:
            clean_endpoint = parsed.hostname

        bucket_from_path = None
        if parsed.path and parsed.path != '/':
            path_parts = parsed.path.strip('/').split('/')
            if path_parts:
                bucket_candidate = path_parts[0]
                if re.match(r'^[a-z0-9][a-z0-9\.\-]{1,61}[a-z0-9]$', bucket_candidate):
                    bucket_from_path = bucket_candidate
                    logger.debug(f"从端点路径中发现存储桶名: {bucket_from_path}")

        return clean_endpoint, bucket_from_path

    except Exception as e:
        logger.warning(f"解析端点URL失败 {original_endpoint}: {e}")
        return original_endpoint, None