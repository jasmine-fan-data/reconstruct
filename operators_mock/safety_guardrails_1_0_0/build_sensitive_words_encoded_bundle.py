# -*- coding: utf-8 -*-
"""生成编码后的敏感词预处理文件。

用法：
1. 在当前算子目录下执行：
   `uv run python build_sensitive_words_encoded_bundle.py`
2. 指定输入、输出文件：
   `uv run python build_sensitive_words_encoded_bundle.py --input builtin_dict.preprocessed.json --output builtin_dict.preprocessed.dat`
3. 若客户内网已生成正式 JSON，可直接编码：
   `uv run python build_sensitive_words_encoded_bundle.py --input customer_words.preprocessed.json --output builtin_dict.preprocessed.dat`
"""

from __future__ import annotations

import argparse
import base64
import gzip
import json
import sys
from pathlib import Path

from sensitive_words import BUILTIN_DICT_ENCODED_PATH, BUILTIN_DICT_PREPROCESSED_PATH


def encode_bundle_payload(bundle: dict) -> str:
    """将预处理词表 JSON 编码为 Base85 + gzip 文本。"""
    json_payload = json.dumps(bundle, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    compressed_payload = gzip.compress(json_payload)
    return base64.b85encode(compressed_payload).decode("ascii")


def write_encoded_bundle(input_path: Path, output_path: Path) -> dict:
    """读取预处理 JSON 并写出编码后的 .dat 文件。"""
    input_path = Path(input_path)
    output_path = Path(output_path)

    if not input_path.exists():
        raise FileNotFoundError(f"预处理 JSON 文件不存在: {input_path}")

    payload = json.loads(input_path.read_text(encoding="utf-8"))
    encoded_payload = encode_bundle_payload(payload)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(encoded_payload + "\n", encoding="ascii")
    return payload


def _build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器。"""
    parser = argparse.ArgumentParser(description="生成安全护栏算子的编码敏感词词表文件")
    parser.add_argument(
        "--input",
        default=str(BUILTIN_DICT_PREPROCESSED_PATH),
        help="输入的预处理 JSON 文件路径，默认使用当前目录下的 builtin_dict.preprocessed.json",
    )
    parser.add_argument(
        "--output",
        default=str(BUILTIN_DICT_ENCODED_PATH),
        help="输出的编码 .dat 文件路径，默认使用当前目录下的 builtin_dict.preprocessed.dat",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """命令行入口。"""
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        bundle = write_encoded_bundle(args.input, args.output)
    except Exception as exc:
        print(f"[error] 生成编码敏感词词表失败: {exc}", file=sys.stderr)
        return 1

    bucket_count = len(bundle.get("buckets", {}))
    word_count = sum(len(words) for words in bundle.get("buckets", {}).values())
    print(f"[ok] 已生成编码词表: {args.output}")
    print(f"[info] 词桶数量: {bucket_count}")
    print(f"[info] 词条数量: {word_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
