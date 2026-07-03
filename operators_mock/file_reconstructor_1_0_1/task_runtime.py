"""文件重构算子的运行时辅助逻辑。

本模块负责任务入参校验、沙箱目录创建、安全清理和运行时服务配置，
让文档重构主流程保持聚焦。
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import yaml

from log import init_logger
from obs_storage import ObsStorageClient, build_obs_uri, normalize_obs_key, parse_obs_uri

logger = init_logger(name="gen_annotate_docs", log_dir="logs")

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_ENV_VAR = "FILE_RECONSTRUCT_CONFIG_PATH"
SUPPORTED_EXTENSIONS = {".docx", ".pdf", ".txt"}
TASK_ID_PATTERN = re.compile(r"^[\w-]+$", re.UNICODE)
TASK_MARKER_FILENAME = ".file_reconstructor_task"
TASK_SANDBOX_PREFIX_LENGTH = 24
TASK_SANDBOX_HASH_LENGTH = 8
TASK_SANDBOX_RUN_ID_LENGTH = 16
WINDOWS_PATH_LIMIT = 259
MINIO_TEMP_SUFFIX_RESERVE = 44

BASE_RUNTIME_CONFIG: Dict[str, Any] = {
    "llm": {
        "timeout": 180,
    },
    "vl": {
        "timeout": 120,
        "max_concurrency": 3,
        "full_pdf_timeout": 1800,
    },
}
OBS_CONFIG_KEYS = {
    "endpoint",
    "access_key",
    "secret_key",
    "session_token",
    "region",
    "bucket",
    "temp_root",
    "keep_temp_on_failure",
    "keep_temp_on_success",
    "ssl_verify",
}
SERVICE_MAPPING = {
    "llm_service": "llm",
    "vl_service": "vl",
}


def load_project_config() -> Dict:
    """读取算子入口写入的单任务运行时配置。"""
    runtime_config_path = os.environ.get(CONFIG_ENV_VAR, "").strip()
    if not runtime_config_path:
        raise RuntimeError(f"missing required runtime config env: {CONFIG_ENV_VAR}")
    if not os.path.exists(runtime_config_path):
        raise RuntimeError(f"runtime config file not found: {runtime_config_path}")
    with open(runtime_config_path, "r", encoding="utf-8") as file:
        return yaml.safe_load(file) or {}


def load_config() -> Dict[str, Any]:
    """返回算子内置的最小运行时默认配置。"""
    return copy.deepcopy(BASE_RUNTIME_CONFIG)


def build_task_id(raw_uri: str, task_id: Optional[str] = None) -> str:
    """生成稳定任务标识，或校验显式传入的任务标识。"""
    if task_id:
        explicit_task_id = str(task_id)
        if not TASK_ID_PATTERN.fullmatch(explicit_task_id):
            raise ValueError(
                "invalid task_id: only letters, numbers, Chinese characters, underscores and hyphens are allowed"
            )
        return explicit_task_id
    stem = Path(str(raw_uri or "")).stem or "task"
    safe_stem = "".join(ch if ch.isalnum() else "_" for ch in stem).strip("_") or "task"
    suffix = uuid.uuid5(uuid.NAMESPACE_URL, str(raw_uri or uuid.uuid4().hex)).hex[:12]
    return f"file_reconstruct_{safe_stem}_{suffix}"


def build_sandbox_name(task_id: str, run_id: str) -> str:
    """生成长度受控且可追踪的本地任务沙箱目录名。"""
    prefix = task_id[:TASK_SANDBOX_PREFIX_LENGTH]
    task_hash = hashlib.sha256(task_id.encode("utf-8")).hexdigest()[:TASK_SANDBOX_HASH_LENGTH]
    short_run_id = run_id[:TASK_SANDBOX_RUN_ID_LENGTH]
    return f"{prefix}_{task_hash}_{short_run_id}"


def validate_minio_download_path(local_path: str, path_limit: Optional[int] = None) -> None:
    """为 MinIO 下载临时后缀预留空间，避免 Windows 路径过长。"""
    effective_limit = WINDOWS_PATH_LIMIT if path_limit is None and os.name == "nt" else path_limit
    if effective_limit is None:
        return
    estimated_length = len(os.path.abspath(local_path)) + MINIO_TEMP_SUFFIX_RESERVE
    if estimated_length > effective_limit:
        raise ValueError(
            "local download path is too long for Windows/MinIO "
            f"(estimated={estimated_length}, limit={effective_limit}); "
            "shorten temp_root or source file name"
        )


def build_local_paths(
    temp_root: str,
    task_id: str,
    raw_uri: str,
    parsed_uri: str = "",
) -> Dict[str, str]:
    """创建单任务使用的受控本地目录结构。"""
    if not TASK_ID_PATTERN.fullmatch(str(task_id or "")):
        raise ValueError(f"invalid task_id: {task_id!r}")
    raw_name = Path(raw_uri).name
    parsed_name = ""
    if parsed_uri:
        _, parsed_key = parse_obs_uri(parsed_uri)
        parsed_name = Path(parsed_key).name or f"{Path(raw_name).stem}.json"
        if not Path(parsed_name).suffix:
            parsed_name = f"{parsed_name}.json"
        if parsed_name.lower() == raw_name.lower():
            parsed_name = f"parsed_{parsed_name}"
    root = Path(temp_root)
    if not root.is_absolute():
        root = Path(CURRENT_DIR) / root
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    run_id = uuid.uuid4().hex
    sandbox_name = build_sandbox_name(task_id, run_id)
    task_root = root / sandbox_name
    input_dir = task_root / "input"
    output_dir = task_root / "output"
    raw_path = input_dir / raw_name
    parsed_path = input_dir / parsed_name if parsed_name else None
    validate_minio_download_path(str(raw_path))
    if parsed_path:
        validate_minio_download_path(str(parsed_path))
    input_dir.mkdir(parents=True, exist_ok=False)
    output_dir.mkdir(parents=True, exist_ok=True)
    marker = {
        "task_id": task_id,
        "run_id": run_id,
        "sandbox_name": sandbox_name,
    }
    (task_root / TASK_MARKER_FILENAME).write_text(
        json.dumps(marker, ensure_ascii=False),
        encoding="utf-8",
    )
    return {
        "temp_root": str(root),
        "task_root": str(task_root),
        "task_id": task_id,
        "run_id": run_id,
        "sandbox_name": sandbox_name,
        "input_dir": str(input_dir),
        "output_dir": str(output_dir),
        "raw_path": str(raw_path),
        "parsed_path": str(parsed_path) if parsed_path else "",
    }


def cleanup_task_directory(local_paths: Dict[str, str]) -> bool:
    """只删除临时根目录下由当前算子创建的任务沙箱。"""
    try:
        temp_root = Path(local_paths["temp_root"]).resolve()
        task_root = Path(local_paths["task_root"]).resolve()
        task_id = str(local_paths["task_id"])
        run_id = str(local_paths["run_id"])
        sandbox_name = str(local_paths["sandbox_name"])
        expected_name = build_sandbox_name(task_id, run_id)
        marker_path = task_root / TASK_MARKER_FILENAME
        marker = json.loads(marker_path.read_text(encoding="utf-8"))

        relative_path = task_root.relative_to(temp_root)
        if (
            task_root == temp_root
            or task_root == Path(task_root.anchor)
            or len(relative_path.parts) != 1
            or sandbox_name != expected_name
            or task_root.name != expected_name
            or not TASK_ID_PATTERN.fullmatch(task_id)
            or not marker_path.is_file()
            or marker
            != {
                "task_id": task_id,
                "run_id": run_id,
                "sandbox_name": sandbox_name,
            }
        ):
            raise ValueError("task directory ownership validation failed")
    except (KeyError, OSError, ValueError) as exc:
        logger.error("refused unsafe task directory cleanup: paths=%s error=%s", local_paths, exc)
        return False

    try:
        shutil.rmtree(task_root)
        return True
    except OSError as exc:
        logger.warning("task directory cleanup failed: path=%s error=%s", task_root, exc)
        return False


def merge_obs_config(base_config: Dict[str, Any], inputs: Dict[str, Any]) -> Dict[str, Any]:
    """合并基础配置和任务入参中的对象存储配置。"""
    merged = copy.deepcopy(base_config or {})
    runtime_obs = inputs.get("obs_config")
    if isinstance(runtime_obs, dict):
        for key, value in runtime_obs.items():
            if value not in (None, ""):
                merged[key] = value
    for key in OBS_CONFIG_KEYS:
        value = inputs.get(key)
        if value not in (None, ""):
            merged[key] = value
    return merged


def apply_service_override(target: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """将运行时 LLM/VL 服务入参映射为内部配置结构。"""
    merged = copy.deepcopy(target or {})
    if not isinstance(override, dict):
        return merged

    headers = copy.deepcopy(merged.get("headers") or {})
    api_key = str(override.get("api_key") or "").strip()
    if api_key:
        headers["Authorization"] = api_key
    if headers:
        merged["headers"] = headers

    for src_key, dst_key in {
        "base_url": "endpoint",
        "endpoint": "endpoint",
        "model_name": "model",
        "model": "model",
        "timeout": "timeout",
        "max_concurrency": "max_concurrency",
        "full_pdf_timeout": "full_pdf_timeout",
    }.items():
        value = override.get(src_key)
        if value not in (None, ""):
            merged[dst_key] = value

    raw_headers = override.get("headers")
    if isinstance(raw_headers, dict):
        merged["headers"] = {**headers, **raw_headers}
        headers = merged["headers"]

    for header_name in ("uid", "gid"):
        value = str(override.get(header_name) or "").strip()
        if value:
            headers[header_name] = value
    headers["Content-Type"] = "application/json"
    merged["headers"] = headers
    return merged


def build_runtime_config(base_config: Dict[str, Any], inputs: Dict[str, Any], obs_config: Dict[str, Any]) -> Dict[str, Any]:
    """构造当前任务完整运行时配置。"""
    runtime_config = copy.deepcopy(base_config or {})
    runtime_config["obs"] = copy.deepcopy(obs_config)
    for input_key, config_key in SERVICE_MAPPING.items():
        runtime_config[config_key] = apply_service_override(runtime_config.get(config_key) or {}, inputs.get(input_key) or {})
    return runtime_config


def write_runtime_config(task_root: str, config_data: Dict[str, Any]) -> str:
    """将运行时配置写入任务沙箱。"""
    runtime_config_path = Path(task_root) / "runtime_config.yaml"
    with open(runtime_config_path, "w", encoding="utf-8") as file:
        yaml.safe_dump(config_data, file, allow_unicode=True, sort_keys=False)
    return str(runtime_config_path)


def validate_single_task_inputs(inputs: Dict[str, Any]) -> None:
    """校验单文件任务必需入参。"""
    raw_uri = str(inputs.get("raw_uri") or "").strip()
    output_uri = str(inputs.get("output_uri") or "").strip()
    if not raw_uri:
        raise ValueError("missing required input: raw_uri")
    if not output_uri:
        raise ValueError("missing required input: output_uri")
    suffix = Path(raw_uri).suffix.lower()
    if suffix and suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"unsupported raw file type: {suffix}")


def parse_bool_flag(value: Any) -> Optional[bool]:
    """解析任务入参中的布尔开关。"""
    if value in (None, ""):
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "on"}:
        return True
    if text in {"0", "false", "no", "n", "off"}:
        return False
    raise ValueError(f"invalid boolean flag: {value}")


def get_obs_key_suffix(obs_uri: str) -> str:
    """返回 OBS 对象 key 的后缀。"""
    _, key = parse_obs_uri(obs_uri)
    return Path(key).suffix.lower()


def has_supported_obs_file_suffix(obs_uri: str) -> bool:
    """判断 OBS URI 是否明确指向受支持的源文件。"""
    return get_obs_key_suffix(obs_uri) in SUPPORTED_EXTENSIONS


def detect_batch_mode(inputs: Dict[str, Any]) -> bool:
    """根据任务入参选择单文件模式或前缀批量模式。"""
    raw_uri = str(inputs.get("raw_uri") or "").strip()
    if not raw_uri:
        raise ValueError("missing required input: raw_uri")
    batch_mode = parse_bool_flag(inputs.get("batch_mode"))
    if batch_mode is not None:
        if not batch_mode and not has_supported_obs_file_suffix(raw_uri):
            raise ValueError("raw_uri looks like a directory prefix; set batch_mode=true or provide a file path")
        if batch_mode and has_supported_obs_file_suffix(raw_uri):
            raise ValueError("batch_mode=true requires raw_uri to be a directory prefix, not a file path")
        return batch_mode
    return raw_uri.endswith("/") or not has_supported_obs_file_suffix(raw_uri)


def validate_batch_task_inputs(inputs: Dict[str, Any]) -> None:
    """校验批量前缀任务必需入参。"""
    raw_uri = str(inputs.get("raw_uri") or "").strip()
    output_uri = str(inputs.get("output_uri") or "").strip()
    parsed_uri = str(inputs.get("parsed_uri") or "").strip()
    if not raw_uri:
        raise ValueError("missing required input: raw_uri")
    if not output_uri:
        raise ValueError("missing required input: output_uri")
    if has_supported_obs_file_suffix(raw_uri):
        raise ValueError("batch mode requires raw_uri to be a directory prefix")
    if Path(parse_obs_uri(output_uri)[1]).suffix:
        raise ValueError("batch mode requires output_uri to be a directory prefix")
    if parsed_uri and Path(parse_obs_uri(parsed_uri)[1]).suffix:
        raise ValueError("batch mode requires parsed_uri to be a directory prefix when provided")


def split_obs_prefix(obs_uri: str) -> Tuple[str, str]:
    """将批量前缀 URI 拆成 bucket 和规范化前缀。"""
    bucket, key = parse_obs_uri(obs_uri)
    return bucket, normalize_obs_key(key)


def build_batch_child_inputs(
    base_inputs: Dict[str, Any],
    raw_bucket: str,
    raw_prefix: str,
    parsed_bucket: str,
    parsed_prefix: str,
    output_bucket: str,
    output_prefix: str,
    object_key: str,
) -> Dict[str, Any]:
    """将批量前缀下的单个源对象展开为单文件任务入参。"""
    prefix_with_slash = f"{raw_prefix}/" if raw_prefix else ""
    relative_key = object_key[len(prefix_with_slash):] if prefix_with_slash and object_key.startswith(prefix_with_slash) else object_key
    relative_key = relative_key.lstrip("/")
    relative_path = Path(relative_key)
    parsed_key = normalize_obs_key(parsed_prefix, relative_path.with_suffix(".json").as_posix()) if parsed_prefix else ""
    output_name = f"{relative_path.stem}_结果.docx"
    output_relative = relative_path.with_name(output_name).as_posix()
    child_inputs = copy.deepcopy(base_inputs)
    child_inputs.pop("task_id", None)
    child_inputs["raw_uri"] = build_obs_uri(raw_bucket, object_key)
    child_inputs["parsed_uri"] = build_obs_uri(parsed_bucket, parsed_key) if parsed_key else ""
    child_inputs["output_uri"] = build_obs_uri(output_bucket, normalize_obs_key(output_prefix, output_relative))
    child_inputs.pop("batch_mode", None)
    return child_inputs


def try_read_parsed_text(
    storage: ObsStorageClient,
    parsed_uri: str,
    parsed_path: str,
) -> Dict[str, Any]:
    """下载并读取 parsed JSON/JSONL；仅对象不存在时回退为空文本。"""
    if not parsed_uri:
        return {"parsed_raw": "", "used_fallback_parsed": True}
    try:
        local_path = storage.download_file(parsed_uri, parsed_path)
        parsed_raw = Path(local_path).read_text(encoding="utf-8")
        return {"parsed_raw": parsed_raw, "used_fallback_parsed": False}
    except Exception as exc:
        if getattr(exc, "code", "") == "NoSuchKey":
            logger.warning("parsed object missing, fallback to empty text: uri=%s", parsed_uri)
            return {"parsed_raw": "", "used_fallback_parsed": True}
        raise
