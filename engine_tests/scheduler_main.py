# -*- coding: utf-8 -*-

import asyncio
import json
from pathlib import Path
from scheduler.main import run

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


if __name__ == "__main__":

    # 1. 读取配置文件
    config_file = Path("engine_tests/test_knowledge_template_v1.json")
    with open(config_file, 'r', encoding='utf-8') as f:
        config_data = json.load(f)

    # 2. 直接调用run函数
    result = asyncio.run(run(config_data, "."))

    # 3. 输出结果
    print(json.dumps(result, ensure_ascii=False, indent=2))