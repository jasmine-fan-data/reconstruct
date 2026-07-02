# -*- coding: utf-8 -*-
"""生成敏感词预处理词表文件。

用法：
1. 在当前算子目录下执行：
   `uv run python build_sensitive_words_bundle.py`
2. 指定输入、输出文件：
   `uv run python build_sensitive_words_bundle.py --input builtin_dict.txt --output builtin_dict.preprocessed.json`
3. 指定最小保留词长：
   `uv run python build_sensitive_words_bundle.py --input customer_words.txt --output customer_words.preprocessed.json --min-word-length 2`
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sensitive_words import (
    BUILTIN_DICT_PATH,
    BUILTIN_DICT_PREPROCESSED_PATH,
    MIN_SENSITIVE_WORD_LENGTH,
    _build_word_bundle,
    _load_word_file,
)


def build_preprocessed_bundle(source_path: Path, min_word_length: int) -> dict:
    """从原始词表文件构建预处理后的分桶结构。"""
    words = _load_word_file(Path(source_path))
    return _build_word_bundle(words, min_word_length=min_word_length)


def write_preprocessed_bundle(source_path: Path, output_path: Path, min_word_length: int) -> dict:
    """读取原始词表并写出预处理 JSON 文件。"""
    source_path = Path(source_path)
    output_path = Path(output_path)

    if not source_path.exists():
        raise FileNotFoundError(f"词表文件不存在: {source_path}")
    if min_word_length <= 0:
        raise ValueError("min_word_length 必须大于 0")

    bundle = build_preprocessed_bundle(source_path, min_word_length=min_word_length)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return bundle


def _build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器。"""
    parser = argparse.ArgumentParser(description="生成安全护栏算子的敏感词预处理 JSON 文件")
    parser.add_argument(
        "--input",
        default=str(BUILTIN_DICT_PATH),
        help="原始敏感词表文件路径，默认使用当前目录下的 builtin_dict.txt",
    )
    parser.add_argument(
        "--output",
        default=str(BUILTIN_DICT_PREPROCESSED_PATH),
        help="输出的预处理 JSON 文件路径，默认使用当前目录下的 builtin_dict.preprocessed.json",
    )
    parser.add_argument(
        "--min-word-length",
        type=int,
        default=MIN_SENSITIVE_WORD_LENGTH,
        help=f"归一化后保留的最小词长，默认值为 {MIN_SENSITIVE_WORD_LENGTH}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """命令行入口。"""
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        bundle = write_preprocessed_bundle(
            source_path=Path(args.input),
            output_path=Path(args.output),
            min_word_length=args.min_word_length,
        )
    except Exception as exc:
        print(f"[error] 生成敏感词预处理文件失败: {exc}", file=sys.stderr)
        return 1

    bucket_count = len(bundle.get("buckets", {}))
    word_count = sum(len(words) for words in bundle.get("buckets", {}).values())
    print(f"[ok] 已生成预处理词表: {args.output}")
    print(f"[info] 词桶数量: {bucket_count}")
    print(f"[info] 词条数量: {word_count}")
    print(f"[info] 最小词长: {bundle.get('min_word_length')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
