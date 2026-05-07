# -*- coding: utf-8 -*-

import os
import shutil
import sys


if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.abspath(__file__))
    source_dir = os.path.join(base_dir, "../operators_mock")
    target_dirs = ["../operators_uat", "../operators_prod"]

    # 检查源目录是否存在
    if not os.path.isdir(source_dir):
        print(f"错误：源目录 {source_dir} 不存在！")
        sys.exit(1)

    # 遍历 source 下的一级子目录
    for item in os.listdir(source_dir):
        item_path = os.path.join(source_dir, item)
        if not os.path.isdir(item_path):
            continue  # 跳过文件

        # 检查源 README.md 是否存在
        src_readme = os.path.join(item_path, "README.md")
        if not os.path.isfile(src_readme):
            print(f"警告：{item} 目录下没有 README.md，跳过")
            continue

        # 对每个目标环境进行复制
        for target in target_dirs:
            target_path = os.path.join(base_dir, target, item)
            target_readme = os.path.join(target_path, "README.md")

            # 检查目标目录是否存在
            if not os.path.isdir(target_path):
                print(f"警告：目标目录 {target_path} 不存在，跳过 {item} 到 {target}")
                continue

            try:
                shutil.copy2(src_readme, target_readme)
                print(f"已复制：{src_readme} -> {target_readme}")
            except Exception as e:
                print(f"复制失败：{src_readme} -> {target_readme}，错误：{e}")