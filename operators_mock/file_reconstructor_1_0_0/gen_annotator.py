"""文件重构算子的统一核心。

这份文件按三段组织：
1. 运行时配置与单任务编排 helper
2. `FileAssetAnnotator` 文档重构执行器
3. `run_single_task` 算子单任务入口

具体规则与远端交互分别收敛在：
- `annotator_rules.py`
- `annotator_remote.py`
"""

import copy
import json
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import urllib3
import yaml
from docx import Document

from annotator_remote import (
    build_vl_page_messages,
    is_vl_page_payload,
    normalize_vl_page_result,
    post_json_with_retry,
    render_pdf_pages,
    strip_code_fences,
)
from annotator_rules import (
    MAX_HEADING_LEVEL,
    TITLE_PATTERNS,
    arabic_to_chinese,
    infer_title_level,
    is_likely_body_sentence,
    is_title_line,
    json_to_docx,
    normalize_title_text,
    remove_title_patterns,
    split_known_title_prefix,
    titles_match,
)
from log import init_logger
from obs_storage import ObsStorageClient, build_obs_uri, normalize_obs_key, parse_obs_uri
from reconstruct_quality_eval import run_quality_eval_for_reconstruct

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_ENV_VAR = "FILE_RECONSTRUCT_CONFIG_PATH"
SUPPORTED_EXTENSIONS = {".doc", ".docx", ".pdf", ".txt"}
VL_PAGE_PARSE_ATTEMPTS = 2
VL_RAW_RESPONSE_PREVIEW_LIMIT = 2000
BASE_RUNTIME_CONFIG: Dict[str, Any] = {
    "conversion": {
        "preferred_pdf_backend": "docx2pdf",
        "libreoffice_cmd": "soffice",
        "timeout": 180,
    }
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

DEFAULT_LLM_PROMPT = """你是一个文档标题筛选与层级判定助手。

我会给你一组“标题候选”，每个候选包含：
- idx：序号
- title：候选文本
- rule_level：规则初判层级
- context_before：前文
- context_after：后文
- source_type：来源

你的任务只有两件事：
1. 判断候选是否是真标题
2. 对真标题判定层级 level（1 到 6）

请严格遵守以下规则：
- 只保留你确认是真标题的候选
- 不要改写 title 文本
- 不要返回 explanation、reason、confidence 等额外字段
- 不确定时宁可丢弃，不要把正文误判成标题
- level 必须是整数，范围 1 到 6
- 层级应与标题编号形式、上下文位置和相邻候选保持一致
- 没有充分依据时，不要把标题判成 1 级
- 不要让层级无依据地大幅跳变

通常可视为标题的候选特征：
- 有明显编号前缀，如：第一章、第一节、一、（一）、1.、1)、a.、A.、(a)、（a）、1.1、1.1.1
- 文本较短，结构性强
- 语义上表示章节、小节或条目标题
- 相比上下文，更像“这一段讲什么”的标签，而不是完整陈述句

通常不应视为标题的内容：
- 完整正文句子
- 强陈述语气的说明句
- 带句号、分号后仍然完整表达的句子
- 日期、落款、页眉、页脚
- 表格正文
- 仅因包含“风险、投资、产品、信息”等词而显得重要，但本质仍是正文句子

输出要求：
- 只返回合法 JSON 数组
- 每个元素格式必须为：
{
  "title": "原始标题文本",
  "level": 1
}

下面是候选数据：
{candidates_json}"""

DEFAULT_VL_PROMPT = """你是一个文档页面结构抽取助手。

你的任务是解析单页文档图片，并且只返回严格 JSON。
不要解释，不要总结，不要输出 Markdown，不要使用代码块包裹。
除了 JSON 之外不要输出任何其他内容。

你必须返回一个 JSON 对象，且顶层只允许包含以下字段：
- page_number：整数
- title_candidates：数组
- content_blocks：数组

你的职责是：
1. 按阅读顺序抽取页面文本块
2. 保守地提取“疑似标题候选”
3. 不要做最终全文结构总结

title_candidates 规则：
- 只保留高度可能是真标题的短文本
- 宁可少报，也不要把正文误判成标题
- 标题候选通常具有以下特征之一：
  - 带明显编号前缀，如：第一章、第一节、一、（一）、1.、1)、a.、A.、(a)、（a）、(1)、（1）、1.1、1.1.1
  - 文本较短，结构性强
  - 在视觉上与正文分离
  - 更像章节/小节标签，而不是完整陈述句

不要放入 title_candidates 的内容：
- 普通正文句子
- 较长说明句、陈述句
- 风险提示、免责声明中的完整句子
- 日期、落款
- 页眉、页脚
- 表格单元格正文
- 仅仅因为看起来重要但本质仍是正文的句子

title_candidates 中每个元素格式必须为：
{
  "title": "标题文本",
  "level_hint": 1
}

其中：
- level_hint 只能是 1 到 6 的整数
- level_hint 只是视觉和规则上的初步提示，不要求绝对准确

content_blocks 规则：
- 按阅读顺序返回页面中的可见文本块
- 阅读顺序要求：
  - 先上后下
  - 同一水平区域内先左后右
  - 若是双栏或多栏，先左栏再右栏
- 尽量忠实保留原文，不要改写，不要总结
- 不要把无关文本块合并到一起
- 如果同一行里既有标题又有正文，尽量按逻辑拆分
- 表格内容标记为 table_text
- 重复页码、页眉、页脚应标记为 header/footer

content_blocks 中每个元素格式必须为：
{
  "kind": "title" | "paragraph" | "list_item" | "table_text" | "header" | "footer",
  "text": "原始文本"
}

精度优先规则：
如果不确定某段文字是不是标题，请按“不是标题”处理，不要放入 title_candidates。

现在请解析这一页。
page_number={page_number}"""

logger = init_logger(name="gen_annotate_docs", log_dir="logs")

# ---------------------------------------------------------------------------
# 1. 运行时配置与单任务编排 helper
# ---------------------------------------------------------------------------

def load_project_config() -> Dict:
    """只从运行时配置文件读取项目配置。"""
    runtime_config_path = os.environ.get(CONFIG_ENV_VAR, "").strip()
    if not runtime_config_path:
        raise RuntimeError(f"missing required runtime config env: {CONFIG_ENV_VAR}")
    if not os.path.exists(runtime_config_path):
        raise RuntimeError(f"runtime config file not found: {runtime_config_path}")
    with open(runtime_config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_config() -> Dict[str, Any]:
    """返回算子内置的最小运行时默认配置。"""
    return copy.deepcopy(BASE_RUNTIME_CONFIG)


def build_task_id(raw_uri: str, task_id: Optional[str] = None) -> str:
    """为单任务构造稳定的任务标识。"""
    if task_id:
        return str(task_id)
    stem = Path(str(raw_uri or "")).stem or "task"
    safe_stem = "".join(ch if ch.isalnum() else "_" for ch in stem).strip("_") or "task"
    suffix = uuid.uuid5(uuid.NAMESPACE_URL, str(raw_uri or uuid.uuid4().hex)).hex[:12]
    return f"file_reconstruct_{safe_stem}_{suffix}"


def build_local_paths(temp_root: str, task_id: str, raw_uri: str) -> Dict[str, str]:
    """构造单任务使用的本地临时目录结构。"""
    raw_name = Path(raw_uri).name
    root = Path(temp_root)
    if not root.is_absolute():
        root = Path(CURRENT_DIR) / root
    task_root = root / task_id
    input_dir = task_root / "input"
    output_dir = task_root / "output"
    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    return {
        "task_root": str(task_root),
        "input_dir": str(input_dir),
        "output_dir": str(output_dir),
        "raw_path": str(input_dir / raw_name),
    }


def merge_obs_config(base_config: Dict[str, Any], inputs: Dict[str, Any]) -> Dict[str, Any]:
    """合并对象存储配置。"""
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
    """把运行时服务入参映射到内部配置结构。"""
    merged = copy.deepcopy(target or {})
    if not isinstance(override, dict):
        return merged

    headers = copy.deepcopy(merged.get("headers") or {})
    api_key = str(override.get("api_key") or "").strip()
    if api_key:
        headers["Authorization"] = api_key # if api_key.lower().startswith("bearer ") else f"Bearer {api_key}"
    if headers:
        merged["headers"] = headers

    for src_key, dst_key in {
        "base_url": "endpoint",
        "endpoint": "endpoint",
        "model_name": "model",
        "model": "model",
        "timeout": "timeout",
    }.items():
        value = override.get(src_key)
        if value not in (None, ""):
            merged[dst_key] = value

    raw_headers = override.get("headers")
    if isinstance(raw_headers, dict):
        merged["headers"] = {**headers, **raw_headers}
    return merged


def build_runtime_config(base_config: Dict[str, Any], inputs: Dict[str, Any], obs_config: Dict[str, Any]) -> Dict[str, Any]:
    """构造当前任务的完整运行时配置。"""
    runtime_config = copy.deepcopy(base_config or {})
    runtime_config["obs"] = copy.deepcopy(obs_config)
    for input_key, config_key in SERVICE_MAPPING.items():
        runtime_config[config_key] = apply_service_override(runtime_config.get(config_key) or {}, inputs.get(input_key) or {})
    return runtime_config


def write_runtime_config(task_root: str, config_data: Dict[str, Any]) -> str:
    """把运行时配置写入任务目录。"""
    runtime_config_path = Path(task_root) / "runtime_config.yaml"
    with open(runtime_config_path, "w", encoding="utf-8") as file:
        yaml.safe_dump(config_data, file, allow_unicode=True, sort_keys=False)
    return str(runtime_config_path)


def validate_single_task_inputs(inputs: Dict[str, Any]) -> None:
    """校验单任务运行所需的关键入参。"""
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
    """把输入里的布尔型开关统一解析成 bool。"""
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
    """返回 obs 对象 key 的后缀。"""
    _, key = parse_obs_uri(obs_uri)
    return Path(key).suffix.lower()


def has_supported_obs_file_suffix(obs_uri: str) -> bool:
    """判断 obs uri 是否已经明确指向受支持文件。"""
    return get_obs_key_suffix(obs_uri) in SUPPORTED_EXTENSIONS


def detect_batch_mode(inputs: Dict[str, Any]) -> bool:
    """判断当前输入应走单任务还是目录前缀批量模式。"""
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
    """校验批量目录模式所需输入。"""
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
    """把批量模式下的前缀 URI 拆成 bucket 和规范化 prefix。"""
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
    """把批量前缀任务展开成单文件子任务。"""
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


def try_read_parsed_text(storage: ObsStorageClient, parsed_uri: str) -> Dict[str, Any]:
    """读取 parsed 文本，不存在时回退为空字符串。"""
    if not parsed_uri:
        return {"parsed_raw": "", "used_fallback_parsed": True}
    try:
        return {"parsed_raw": storage.read_text(parsed_uri), "used_fallback_parsed": False}
    except Exception as exc:
        if getattr(exc, "code", "") == "NoSuchKey":
            logger.warning("parsed object missing, fallback to empty text: uri=%s", parsed_uri)
            return {"parsed_raw": "", "used_fallback_parsed": True}
        raise


# ---------------------------------------------------------------------------
# 2. 文档重构执行器
# ---------------------------------------------------------------------------
class FileAssetAnnotator:
    """单文档重构执行器。

    一个实例只处理一个文档，并维护自己的中间产物路径、日志标识和最终输出文件。
    这样后续排查问题时，可以围绕单个 `file_name` 和 `doc_uuid` 追踪整条链路。
    """

    def __init__(self, original_file_path: str, parsed_file_str: Optional[str], result_dir: str):
        # 每个文档实例维护自己的一套中间产物路径，便于单文件排查。
        self.config = load_project_config()
        self.original_file_path = os.path.abspath(original_file_path)
        parsed_raw = parsed_file_str or ""
        self.parsed_payload = self.parse_payload(parsed_raw)
        self.parsed_file_str = self.normalize_parsed_file_str(parsed_raw)
        self.doc_uuid = uuid.uuid4().hex
        self.file_name = Path(self.original_file_path).stem
        self.llm_response = ""
        self.useful_llm_response: List[Dict[str, Union[str, int]]] = []
        self.annotate_result: List[Dict[str, Union[str, int]]] = []
        self.sections: List[Dict[str, str]] = []
        self.text_splits: List[Dict[str, str]] = []
        self.candidates: List[Dict[str, Union[str, int, float, None]]] = []
        self.outline_tree: List[Dict[str, Union[str, int, list]]] = []
        self.temp_dir = os.path.abspath(result_dir)
        self.work_dir = os.path.join(self.temp_dir, self.file_name)
        os.makedirs(self.temp_dir, exist_ok=True)
        os.makedirs(self.work_dir, exist_ok=True)

        self.sections_path = os.path.join(self.temp_dir, f"{self.file_name}_fund_sections.json")
        self.candidates_path = os.path.join(self.temp_dir, f"{self.file_name}_title_candidates.json")
        self.llm_response_path = os.path.join(self.temp_dir, f"{self.file_name}_llm_response.txt")
        self.text_split_path = os.path.join(self.temp_dir, f"{self.file_name}_text_splits.json")
        self.useful_response_path = os.path.join(self.temp_dir, f"{self.file_name}_useful_response.json")
        self.annotate_result_path = os.path.join(self.temp_dir, f"{self.file_name}_annotate_result.json")
        self.outline_tree_path = os.path.join(self.temp_dir, f"{self.file_name}_outline_tree.json")
        self.result_docx_path = os.path.join(self.temp_dir, f"{self.file_name}_结果.docx")
        self.vl_pages_path = os.path.join(self.work_dir, f"{self.file_name}_vl_pages.json")
        self.vl_diagnostics_path = os.path.join(self.work_dir, f"{self.file_name}_vl_diagnostics.json")
        self.working_docx_path = self.original_file_path

    @staticmethod
    def parse_payload(parsed_file_str: str) -> Optional[Union[Dict, List]]:
        """尽量把传入的 parsed 文本解释为 JSON 结构。"""
        if not isinstance(parsed_file_str, str) or not parsed_file_str.strip():
            return None
        try:
            return json.loads(parsed_file_str.strip())
        except json.JSONDecodeError:
            return None

    @staticmethod
    def normalize_parsed_file_str(parsed_file_str: str) -> str:
        """把 parsed 输入规范化为统一的纯文本字符串。

        处理顺序：
        - 空文本直接返回
        - 识别 `full_text/text/content` 这类 JSON 对象
        - 识别按段落展开的 JSON 数组
        """
        if not isinstance(parsed_file_str, str) or not parsed_file_str.strip():
            return ""
        stripped = parsed_file_str.strip()
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError:
            return parsed_file_str
        if isinstance(payload, dict):
            for key in ("full_text", "text", "content"):
                value = payload.get(key)
                if isinstance(value, str) and value.strip():
                    return value
        if isinstance(payload, list):
            lines = []
            for item in payload:
                if isinstance(item, str) and item.strip():
                    lines.append(item.strip())
                    continue
                if not isinstance(item, dict):
                    continue
                for key in ("title", "text", "content"):
                    value = item.get(key)
                    if isinstance(value, str) and value.strip():
                        lines.append(value.strip())
                        break
            if lines:
                return "\n".join(lines)
        return parsed_file_str

    def get_config_value(self, *keys, default=None):
        """按层级安全读取配置值。"""
        data = self.config
        for key in keys:
            if not isinstance(data, dict):
                return default
            data = data.get(key)
        return default if data is None else data

    def get_config_int(self, *keys) -> Optional[int]:
        """读取整数配置，空值时返回 None。"""
        value = self.get_config_value(*keys)
        if value in (None, ""):
            return None
        return int(value)

    def get_prompt_text(self, section: str, **replacements: object) -> Tuple[str, str]:
        """从代码内置模板读取 prompt，并做最小变量替换。"""
        prompt_map = {
            "llm": DEFAULT_LLM_PROMPT,
            "vl": DEFAULT_VL_PROMPT,
        }
        prompt = str(prompt_map.get(section, "")).strip()
        if not prompt:
            raise RuntimeError(f"missing builtin prompt for section: {section}")
        for key, value in replacements.items():
            prompt = prompt.replace("{" + key + "}", str(value))
        return prompt, f"builtin:{section}.prompt"

    def validate_runtime_config(
        self,
        *,
        require_vl: bool = False,
        require_llm: bool = False,
        require_conversion: bool = False,
    ) -> bool:
        """对运行所需配置做前置校验。

        这里的目标不是做完整 schema 校验，而是在真正执行前尽早发现关键缺失项，
        避免错误拖到网络请求或文件转换阶段才暴露。
        """
        if require_vl and not self.get_config_value("vl", "endpoint"):
            raise RuntimeError("missing required config: vl.endpoint")
        if require_conversion and not self.get_config_value("conversion", "libreoffice_cmd"):
            raise RuntimeError("missing required config: conversion.libreoffice_cmd")
        if require_llm and not self.get_config_value("llm", "endpoint"):
            logger.info(f"task-[{self.doc_uuid}] llm.endpoint missing, using rule fallback")
            return False
        return True

    def detect_file_type(self, file_path: Optional[str] = None) -> str:
        """根据文件后缀识别当前输入类型。"""
        path = os.path.abspath(file_path or self.working_docx_path or self.original_file_path)
        if not os.path.exists(path):
            raise FileNotFoundError(f"文件不存在: {path}")
        ext = Path(path).suffix.lower()
        return ext.lstrip(".") if ext in {".doc", ".docx", ".pdf", ".txt"} else "unknown"

    def resolve_sidecar_path(self, source_path: Optional[str] = None) -> Optional[str]:
        """查找与源文件同名的 sidecar 文本或 JSON。"""
        base_path = Path(source_path or self.original_file_path)
        for extension in (".json", ".txt"):
            candidate = base_path.with_suffix(extension)
            if candidate.exists():
                return str(candidate)
        return None

    def save_json(self, path: str, data: object) -> None:
        """统一的 JSON 落盘方法，保证 UTF-8 和中文可读。"""
        with open(path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4, ensure_ascii=False)

    def ensure_parsed_text(self) -> str:
        """确保当前实例拥有可切分的正文文本。

        获取顺序：
        1. 构造器已传入的 parsed 文本；
        2. sidecar `.json/.txt`；
        3. docx 或 txt 原文兜底抽取。
        """
        if self.parsed_file_str.strip():
            return self.parsed_file_str
        sidecar_path = self.resolve_sidecar_path(self.original_file_path)
        if sidecar_path:
            with open(sidecar_path, "r", encoding="utf-8") as f:
                raw = f.read()
            self.parsed_payload = self.parse_payload(raw)
            self.parsed_file_str = self.normalize_parsed_file_str(raw)
            return self.parsed_file_str
        if self.detect_file_type(self.original_file_path) == "docx":
            doc = Document(self.original_file_path)
            self.parsed_file_str = "\n".join(
                paragraph.text.strip() for paragraph in doc.paragraphs if paragraph.text.strip()
            )
        elif self.detect_file_type(self.original_file_path) == "txt":
            with open(self.original_file_path, "r", encoding="utf-8") as f:
                self.parsed_file_str = f.read()
        return self.parsed_file_str

    def load_docx_native_text(self) -> str:
        """直接从 docx 原生段落提取正文文本。

        这个 helper 只服务于“已检测到稳定 TOC 的 docx”分支。
        设计目的不是替代通用 `ensure_parsed_text()`，而是避免外部 parsed
        把段落边界打平之后，导致 TOC 标题无法按行回切正文。
        """
        if self.detect_file_type(self.working_docx_path) != "docx":
            return ""
        doc = Document(self.working_docx_path)
        return "\n".join(
            paragraph.text.strip()
            for paragraph in doc.paragraphs
            if paragraph.text.strip()
        )

    def extract_docx_toc(self, docx_path: Optional[str] = None) -> List[Dict[str, Union[str, int]]]:
        """从 docx 的 Heading 样式中直接提取目录树。"""
        path = docx_path or self.working_docx_path
        doc = Document(path)
        heading_patterns = [
            (r"(heading|标题)[ _]1", 1),
            (r"(heading|标题)[ _]2", 2),
            (r"(heading|标题)[ _]3", 3),
            (r"(heading|标题)[ _]4", 4),
            (r"(heading|标题)[ _]5", 5),
            (r"(heading|标题)[ _]6", 6),
        ]
        toc = []
        for paragraph in doc.paragraphs:
            text = paragraph.text.strip()
            if not text or re.search(r".*	.*\d+$", text) or re.fullmatch(r"\d+", text):
                continue
            style_name = (paragraph.style.name or "").lower()
            for pattern, level in heading_patterns:
                if re.search(pattern, style_name):
                    toc.append({"title": text, "level": level})
                    break
        return toc

    @staticmethod
    def has_at_least_n_levels(n: int, toc: List[Dict[str, Union[str, int]]]) -> bool:
        """判断提取到的 TOC 是否至少有 n 个层级。"""
        return len({item["level"] for item in toc if item.get("level")}) >= n

    @staticmethod
    def strip_catalog_page_marker(text: str) -> str:
        """去掉目录页行末常见的点线和页码标记。"""
        cleaned = str(text or "").strip()
        cleaned = re.sub(r"(?:\.{2,}|…{2,}|·{2,}|-{2,}|_{2,}|	)\s*\d+\s*$", "", cleaned).strip()
        cleaned = re.sub(r"\s+\d+\s*$", "", cleaned).strip()
        return cleaned

    @staticmethod
    def is_catalog_heading_line(text: str) -> bool:
        """判断一行是否是“目录 / contents”标题。"""
        normalized = normalize_title_text(text)
        lowered = str(text or "").strip().lower()
        return normalized == "目录" or lowered == "contents"

    def line_matches_toc_title(self, text: str, toc_titles: List[str]) -> bool:
        """判断一行文本是否匹配 TOC 中的任一标题。"""
        cleaned = self.strip_catalog_page_marker(text)
        return any(titles_match(cleaned, title) for title in toc_titles if title)

    def mark_catalog_lines(self, parsed_text: str, toc_titles: List[str]) -> List[Dict[str, str]]:
        """识别 docx 正文开头的目录页，并把目录项标记为 catalog。"""
        raw_lines = parsed_text.splitlines()
        structured_lines = [{"text": line.strip().strip("$"), "kind": "body"} for line in raw_lines]
        if not raw_lines or not toc_titles:
            return structured_lines

        scan_limit = min(len(raw_lines), 120)
        line_infos: List[Dict[str, Union[str, bool]]] = []
        for raw_line in raw_lines[:scan_limit]:
            line = raw_line.strip().strip("$")
            has_leader = bool(re.search(r"(?:\.{2,}|\u2026{2,}|\u00b7{2,}|-{2,}|_{2,}|\t)\s*\d+\s*$", raw_line))
            has_trailing_page = bool(re.search(r"\s+\d+\s*$", raw_line))
            is_heading = self.is_catalog_heading_line(line)
            matches_toc = self.line_matches_toc_title(line, toc_titles)
            line_infos.append(
                {
                    "text": line,
                    "is_heading": is_heading,
                    "matches_toc": matches_toc,
                    "has_page_feature": has_leader or (matches_toc and has_trailing_page),
                }
            )

        window_match_counts: List[int] = []
        for index in range(len(line_infos)):
            start = max(0, index - 2)
            end = min(len(line_infos), index + 3)
            window_match_counts.append(
                sum(
                    1
                    for item in line_infos[start:end]
                    if bool(item["matches_toc"]) or bool(item["is_heading"])
                )
            )

        catalog_start: Optional[int] = None
        catalog_start_reason: Optional[str] = None
        for index, item in enumerate(line_infos):
            if bool(item["is_heading"]):
                catalog_start = index
                catalog_start_reason = "catalog_heading"
                break
            if bool(item["matches_toc"]) and bool(item["has_page_feature"]):
                catalog_start = index
                catalog_start_reason = "toc_match_with_page_feature"
                break

        if catalog_start is None:
            return structured_lines

        matched_catalog_lines = 0
        non_catalog_streak = 0
        catalog_indexes = set()
        for index in range(catalog_start, len(line_infos)):
            item = line_infos[index]
            line = str(item["text"]).strip()
            if not line:
                if matched_catalog_lines > 0 and non_catalog_streak == 0:
                    catalog_indexes.add(index)
                continue

            is_catalog_line = bool(item["is_heading"]) or (
                bool(item["matches_toc"])
                and bool(item["has_page_feature"])
            )

            if is_catalog_line:
                catalog_indexes.add(index)
                matched_catalog_lines += 1
                non_catalog_streak = 0
                continue

            if matched_catalog_lines == 0:
                continue

            non_catalog_streak += 1
            if non_catalog_streak >= 2:
                break

        for index in catalog_indexes:
            if index < len(structured_lines):
                structured_lines[index]["kind"] = "catalog"

        if catalog_indexes:
            logger.info(
                f"task-[{self.doc_uuid}] {self.file_name} catalog lines downgraded to para: {len(catalog_indexes)}"
                f" start_reason={catalog_start_reason or 'unknown'}"
            )
        return structured_lines

    def convert_doc_to_docx(self, source_path: str) -> str:
        """将老式 doc 转成 docx，统一后续处理入口。"""
        self.validate_runtime_config(require_conversion=True)
        libreoffice_cmd = self.get_config_value("conversion", "libreoffice_cmd")
        timeout = self.get_config_int("conversion", "timeout")
        command = [libreoffice_cmd, "--headless", "--convert-to", "docx", "--outdir", self.work_dir, source_path]
        subprocess.run(command, check=True, capture_output=True, text=True, timeout=timeout)
        converted_path = os.path.join(self.work_dir, f"{Path(source_path).stem}.docx")
        if not os.path.exists(converted_path):
            raise RuntimeError(f"converted docx not found: {converted_path}")
        return converted_path

    def try_docx2pdf_backend(self, source_path: str, output_path: str) -> bool:
        """优先尝试使用 docx2pdf 进行转换。"""
        try:
            from docx2pdf import convert  # type: ignore
        except ImportError:
            return False
        try:
            convert(source_path, output_path)
        except Exception as exc:
            logger.warning(f"task-[{self.doc_uuid}] docx2pdf failed: {exc}")
            return False
        return os.path.exists(output_path)

    def try_libreoffice_pdf_backend(self, source_path: str, output_path: str) -> bool:
        """当 docx2pdf 不可用或失败时，回退到 LibreOffice。"""
        self.validate_runtime_config(require_conversion=True)
        libreoffice_cmd = self.get_config_value("conversion", "libreoffice_cmd")
        timeout = self.get_config_int("conversion", "timeout")
        command = [libreoffice_cmd, "--headless", "--convert-to", "pdf", "--outdir", self.work_dir, source_path]
        try:
            subprocess.run(command, check=True, capture_output=True, text=True, timeout=timeout)
        except Exception as exc:
            logger.warning(f"task-[{self.doc_uuid}] libreoffice pdf failed: {exc}")
            return False
        return os.path.exists(output_path)

    def convert_docx_to_pdf(self, source_path: str) -> Optional[str]:
        """把无层级 docx 转成 pdf，供页图 + VL fallback 使用。"""
        output_path = os.path.join(self.work_dir, f"{Path(source_path).stem}.pdf")
        preferred = str(self.get_config_value("conversion", "preferred_pdf_backend") or "").strip().lower()
        if preferred == "libreoffice":
            backends = ["libreoffice", "docx2pdf"]
        elif preferred == "docx2pdf":
            backends = ["docx2pdf", "libreoffice"]
        else:
            logger.warning(
                f"task-[{self.doc_uuid}] conversion.preferred_pdf_backend missing or invalid, trying both backends"
            )
            backends = ["docx2pdf", "libreoffice"]
        for backend in backends:
            ok = (
                self.try_docx2pdf_backend(source_path, output_path)
                if backend == "docx2pdf"
                else self.try_libreoffice_pdf_backend(source_path, output_path)
            )
            if ok:
                logger.info(f"task-[{self.doc_uuid}] docx->pdf succeeded via {backend}")
                return output_path
        return None

    def build_vl_page_messages(self, image_url: str, page_number: int) -> List[Dict]:
        """从配置读取 VL prompt，并组装成标准多模态消息。"""
        prompt, prompt_source = self.get_prompt_text("vl", page_number=page_number)
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} using {prompt_source}")
        return build_vl_page_messages(prompt, image_url)

    @staticmethod
    def is_ignored_vl_block(block: Dict[str, object]) -> bool:
        """判断 VL 文本块是否应从正文和候选上下文中忽略。"""
        return str(block.get("kind", "")).strip().lower() in {"header", "footer"}

    @staticmethod
    def preview_raw_response(raw_response: object, limit: int = VL_RAW_RESPONSE_PREVIEW_LIMIT) -> str:
        """截断保存模型原始响应，避免诊断文件过大。"""
        text = str(raw_response or "")
        return text[:limit]

    def extract_pdf_page_text(self, pdf_path: str, page_number: int) -> str:
        """从 PDF 指定页抽取纯文本，供 VL JSON 解析失败时降级使用。"""
        try:
            import fitz  # type: ignore

            pdf_doc = fitz.open(pdf_path)
            try:
                if page_number < 1 or page_number > pdf_doc.page_count:
                    return ""
                return pdf_doc.load_page(page_number - 1).get_text("text").strip()
            finally:
                pdf_doc.close()
        except Exception as exc:
            logger.warning(
                "task-[%s] %s pdf text fallback failed: page=%s error=%s",
                self.doc_uuid,
                self.file_name,
                page_number,
                exc,
            )
            return ""

    @staticmethod
    def build_vl_fallback_page(page_number: int, text: str) -> Dict[str, object]:
        """构造 VL 失败后的标准页面结构。"""
        blocks = [{"kind": "paragraph", "text": text}] if text else []
        return {
            "page_number": page_number,
            "title_candidates": [],
            "content_blocks": blocks,
        }

    def parse_single_vl_page(
        self,
        pdf_path: str,
        page: Dict[str, Union[int, str]],
        endpoint: str,
        headers: Dict,
        timeout: Optional[int],
        model: object,
        diagnostics: List[Dict[str, object]],
    ) -> Dict[str, object]:
        """解析单页 VL 结果；失败后重试，再失败则降级为 PDF 纯文本。"""
        page_number = int(page["page_number"])
        last_error = ""
        for attempt in range(1, VL_PAGE_PARSE_ATTEMPTS + 1):
            raw_response = ""
            try:
                payload = {
                    "model": model,
                    "messages": self.build_vl_page_messages(str(page["image_url"]), page_number),
                    "temperature": 0,
                    "include_reasoning": False,
                    "chat_template_kwargs": {"enable_thinking": False},
                }
                response = post_json_with_retry(endpoint, payload, headers, timeout)
                try:
                    content = response.json().get("choices", [{}])[0].get("message", {}).get("content", "")
                    raw_response = content
                except Exception:
                    raw_response = getattr(response, "text", "")
                    raise
                return normalize_vl_page_result(page_number, content, MAX_HEADING_LEVEL)
            except Exception as exc:
                last_error = str(exc)
                fallback_action = "retry" if attempt < VL_PAGE_PARSE_ATTEMPTS else "pending_fallback"
                diagnostics.append({
                    "page_number": page_number,
                    "attempt": attempt,
                    "error": last_error,
                    "raw_response_preview": self.preview_raw_response(raw_response),
                    "fallback_action": fallback_action,
                })
                logger.warning(
                    "task-[%s] %s vl page parse failed: page=%s attempt=%s/%s action=%s error=%s",
                    self.doc_uuid,
                    self.file_name,
                    page_number,
                    attempt,
                    VL_PAGE_PARSE_ATTEMPTS,
                    fallback_action,
                    last_error,
                )

        fallback_text = self.extract_pdf_page_text(pdf_path, page_number)
        fallback_action = "pdf_text_fallback" if fallback_text else "skip_empty_page"
        if diagnostics:
            diagnostics[-1]["fallback_action"] = fallback_action
        logger.warning(
            "task-[%s] %s vl page fallback applied: page=%s action=%s text_len=%s last_error=%s",
            self.doc_uuid,
            self.file_name,
            page_number,
            fallback_action,
            len(fallback_text),
            last_error,
        )
        return self.build_vl_fallback_page(page_number, fallback_text)

    def parse_pages_with_vl(self, pdf_path: str) -> List[Dict[str, object]]:
        """调用远端 VL 解析 PDF 页面结构。

        若 parsed 输入本身已经是 VL 页面结果，或本地已有缓存文件，则优先直接复用。
        """
        self.validate_runtime_config(require_vl=True)
        if is_vl_page_payload(self.parsed_payload):
            return self.parsed_payload  # type: ignore[return-value]
        if os.path.exists(self.vl_pages_path):
            with open(self.vl_pages_path, "r", encoding="utf-8") as file:
                return json.load(file)

        endpoint = self.get_config_value("vl", "endpoint")
        headers = self.get_config_value("vl", "headers") or {}
        timeout = self.get_config_int("vl", "timeout") or self.get_config_int("conversion", "timeout")
        model = self.get_config_value("vl", "model")
        page_images = render_pdf_pages(pdf_path)
        page_results: List[Dict[str, object]] = []
        diagnostics: List[Dict[str, object]] = []

        for page in page_images:
            page_results.append(
                self.parse_single_vl_page(pdf_path, page, endpoint, headers, timeout, model, diagnostics)
            )

        self.save_json(self.vl_pages_path, page_results)
        if diagnostics:
            self.save_json(self.vl_diagnostics_path, diagnostics)
        return page_results

    def build_text_from_vl_pages(self, page_results: List[Dict[str, object]]) -> str:
        """把 VL 返回的 content_blocks 重组回连续正文文本。"""
        lines: List[str] = []
        for page in sorted(page_results, key=lambda item: int(item.get("page_number", 0) or 0)):
            for block in page.get("content_blocks", []):
                if not isinstance(block, dict):
                    continue
                if self.is_ignored_vl_block(block):
                    continue
                text = str(block.get("text", "")).strip()
                if text:
                    lines.append(text)
        return "\n".join(lines)

    def extract_title_candidates_from_vl_pages(self, page_results: List[Dict[str, object]]) -> List[Dict[str, Union[str, int, None]]]:
        """把 VL 页结果压成统一标题候选结构。"""
        flattened_blocks: List[str] = []
        page_block_lookup: List[Tuple[int, str]] = []
        for page in sorted(page_results, key=lambda item: int(item.get("page_number", 0) or 0)):
            page_number = int(page.get("page_number", 0) or 0)
            for block in page.get("content_blocks", []):
                if not isinstance(block, dict):
                    continue
                if self.is_ignored_vl_block(block):
                    continue
                text = str(block.get("text", "")).strip()
                if text:
                    flattened_blocks.append(text)
                    page_block_lookup.append((page_number, text))

        candidates: List[Dict[str, Union[str, int, None]]] = []
        filtered_count = 0
        for page in sorted(page_results, key=lambda item: int(item.get("page_number", 0) or 0)):
            page_number = int(page.get("page_number", 0) or 0)
            titles = page.get("title_candidates", [])
            if not isinstance(titles, list):
                continue
            for item in titles:
                if not isinstance(item, dict):
                    continue
                title = str(item.get("title", "")).strip()
                if not title or is_likely_body_sentence(title):
                    filtered_count += 1
                    continue
                try:
                    level_hint = int(item.get("level_hint", 0) or 0)
                except (TypeError, ValueError):
                    level_hint = 0
                matched_index = next(
                    (idx for idx, (pn, text) in enumerate(page_block_lookup) if pn == page_number and titles_match(title, text)),
                    None,
                )
                if matched_index is None:
                    matched_index = next(
                        (idx for idx, (_, text) in enumerate(page_block_lookup) if titles_match(title, text)),
                        None,
                    )
                context_before, context_after = ("", "")
                if matched_index is not None:
                    context_before, context_after = self.build_candidate_context(flattened_blocks, matched_index)
                candidates.append({
                    "title": title,
                    "rule_level": max(1, min(level_hint or infer_title_level(title), MAX_HEADING_LEVEL)),
                    "context_before": context_before,
                    "context_after": context_after,
                    "source_type": "vl_page",
                    "page_number": page_number,
                    "bbox": None,
                })
        self.candidates = candidates
        self.save_json(self.candidates_path, candidates)
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} vl page candidates={len(candidates)} filtered_body={filtered_count}")
        return candidates

    def extract_sections(self, structured_lines: Optional[List[Dict[str, str]]] = None) -> List[Dict[str, str]]:
        """按最终确认标题切分正文 section。"""
        if structured_lines is None:
            lines_meta = [{"text": line.strip().strip("$"), "kind": "body"} for line in self.parsed_file_str.split("\n")]
        else:
            lines_meta = [
                {
                    "text": str(item.get("text", "")).strip().strip("$"),
                    "kind": str(item.get("kind", "body") or "body"),
                }
                for item in structured_lines
            ]
        sections: List[Dict[str, str]] = []
        current_title: Optional[str] = None
        current_content: List[str] = []
        text_splits: List[Dict[str, str]] = []
        known_titles = [str(item.get("title", "")).strip() for item in self.useful_llm_response if str(item.get("title", "")).strip()]

        for index, line_meta in enumerate(lines_meta):
            line = line_meta["text"]
            kind = line_meta["kind"]
            prev_line = lines_meta[index - 1]["text"] if index > 0 else ""
            next_line = lines_meta[index + 1]["text"] if index + 1 < len(lines_meta) else ""
            if not line:
                text_splits.append({"text": "", "kind": "body"})
                continue

            if kind == "catalog":
                current_content.append(line)
                text_splits.append({"text": line, "kind": "catalog"})
                continue

            matched_known_title, trailing_content = split_known_title_prefix(line, known_titles)
            is_known_title = matched_known_title is not None
            is_title = kind == "title" or is_known_title or (not known_titles and is_title_line(line, prev_line, next_line))

            if is_title:
                if current_title is not None:
                    sections.append({"title": current_title, "content": "\n".join(current_content).strip()})
                current_title = matched_known_title or line
                current_content = []
                text_splits.append({"text": current_title, "kind": "title"})
                if trailing_content:
                    current_content.append(trailing_content)
                    text_splits.append({"text": trailing_content, "kind": "body"})
            else:
                current_content.append(line)
                text_splits.append({"text": line, "kind": "body"})

        if current_title is not None:
            sections.append({"title": current_title, "content": "\n".join(current_content).strip()})

        self.sections = sections
        self.text_splits = text_splits
        self.save_json(self.text_split_path, self.text_splits)
        return sections

    def build_candidate_context(self, texts: List[str], index: int) -> Tuple[str, str]:
        """为候选标题构造前后文窗口。"""
        before = [value for value in texts[max(0, index - 2):index] if value.strip()]
        after = [value for value in texts[index + 1:index + 4] if value.strip()]
        return "\n".join(before[-2:]), "\n".join(after[:3])

    def extract_title_candidates_from_text(self) -> List[Dict[str, Union[str, int, None]]]:
        """从纯文本里直接抽取标题候选。"""
        self.ensure_parsed_text()
        lines = [line.strip() for line in self.parsed_file_str.splitlines()]
        has_primary_markers = any(re.match(r"^[一二三四五六七八九十百]+[、\.]", line) for line in lines if line)
        candidates = []
        filtered_count = 0
        for index, line in enumerate(lines):
            if not line:
                continue
            prev_line = lines[index - 1] if index > 0 else ""
            next_line = lines[index + 1] if index + 1 < len(lines) else ""
            rule_level = infer_title_level(line, prefer_nested_numeric=has_primary_markers)
            if is_likely_body_sentence(line) and rule_level <= 0:
                filtered_count += 1
                continue
            if rule_level <= 0 and not is_title_line(line, prev_line, next_line):
                continue
            context_before, context_after = self.build_candidate_context(lines, index)
            candidates.append({
                "title": line,
                "rule_level": rule_level or 1,
                "context_before": context_before,
                "context_after": context_after,
                "source_type": "text",
                "page_number": None,
                "bbox": None,
            })
        self.candidates = candidates
        self.save_json(self.candidates_path, candidates)
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} text candidates={len(candidates)} filtered_body={filtered_count}")
        return candidates

    def paragraph_features(self, paragraph) -> Dict[str, Union[str, bool, float, None]]:
        """提取 docx 段落的文本和样式特征。"""
        runs = [run for run in paragraph.runs if run.text.strip()]
        font_sizes = [run.font.size.pt for run in runs if run.font.size]
        return {
            "text": paragraph.text.strip(),
            "style_name": paragraph.style.name or "",
            "bold": any(run.bold for run in runs),
            "font_size": max(font_sizes) if font_sizes else None,
        }

    def parse_native_docx_candidates(self, docx_path: str) -> List[Dict[str, Union[str, int, float, None]]]:
        """从无层级 docx 原生段落中抽取标题候选。"""
        doc = Document(docx_path)
        paragraphs = [self.paragraph_features(paragraph) for paragraph in doc.paragraphs if paragraph.text.strip()]
        texts = [str(paragraph["text"]) for paragraph in paragraphs]
        font_sizes = [paragraph["font_size"] for paragraph in paragraphs if paragraph["font_size"]]
        avg_font_size = sum(font_sizes) / len(font_sizes) if font_sizes else None
        has_primary_markers = any(re.match(r"^[一二三四五六七八九十百]+[、\.]", text) for text in texts)
        candidates = []
        filtered_count = 0
        for index, paragraph in enumerate(paragraphs):
            text = str(paragraph["text"]).strip()
            prev_line = texts[index - 1] if index > 0 else ""
            next_line = texts[index + 1] if index + 1 < len(texts) else ""
            rule_level = infer_title_level(text, prefer_nested_numeric=has_primary_markers)
            style_name = str(paragraph["style_name"]).lower()
            style_signal = style_name not in {"normal", "正文", ""}
            size_signal = bool(avg_font_size and paragraph["font_size"] and paragraph["font_size"] >= avg_font_size + 1)
            if is_likely_body_sentence(text) and not (paragraph["bold"] or style_signal or size_signal):
                filtered_count += 1
                continue
            if rule_level <= 0 and not (is_title_line(text, prev_line, next_line) or paragraph["bold"] or style_signal or size_signal):
                continue
            if style_name in {"normal", "正文", ""} and not (paragraph["bold"] or style_signal or size_signal) and rule_level <= 0:
                filtered_count += 1
                continue
            context_before, context_after = self.build_candidate_context(texts, index)
            candidates.append({
                "title": text,
                "rule_level": rule_level or 1,
                "context_before": context_before,
                "context_after": context_after,
                "source_type": "docx_native",
                "page_number": None,
                "bbox": None,
                "style_name": paragraph["style_name"],
            })
        self.candidates = candidates
        self.save_json(self.candidates_path, candidates)
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} native docx candidates={len(candidates)} filtered_body={filtered_count}")
        return candidates

    def should_fallback_docx_to_ocr(self, native_candidates: List[Dict[str, Union[str, int, float, None]]], docx_path: str) -> bool:
        """判断无层级 docx 是否需要继续回退到页图 + VL。"""
        doc = Document(docx_path)
        non_empty = [paragraph.text.strip() for paragraph in doc.paragraphs if paragraph.text.strip()]
        if len(native_candidates) < 2 or not non_empty:
            return True
        return len(native_candidates) / max(len(non_empty), 1) < 0.03

    def build_llm_messages(self, candidates: List[Dict[str, Union[str, int, None]]]) -> List[Dict]:
        """把统一候选结构转成远端 LLM 的 messages。"""
        serialized = []
        for index, candidate in enumerate(candidates, 1):
            serialized.append({
                "idx": index,
                "title": candidate["title"],
                "rule_level": candidate.get("rule_level", 0),
                "context_before": candidate.get("context_before", ""),
                "context_after": candidate.get("context_after", ""),
                "source_type": candidate.get("source_type", ""),
            })
        candidates_json = json.dumps(serialized, ensure_ascii=False, indent=2)
        prompt, prompt_source = self.get_prompt_text("llm", candidates_json=candidates_json)
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} using {prompt_source}")
        return [
            {"role": "system", "content": "你只输出合法 JSON。"},
            {"role": "user", "content": prompt},
        ]

    def request_title_hierarchy_llm(self, candidates: List[Dict[str, Union[str, int, None]]]) -> List[Dict[str, Union[str, int]]]:
        """调用远端 LLM 对标题候选做筛选和层级判定。"""
        if not candidates:
            return []
        if not self.validate_runtime_config(require_llm=True):
            return []
        endpoint = self.get_config_value("llm", "endpoint")
        headers = self.get_config_value("llm", "headers") or {}
        timeout = self.get_config_int("llm", "timeout") or self.get_config_int("conversion", "timeout")
        payload = {
            "model": self.get_config_value("llm", "model"),
            "messages": self.build_llm_messages(candidates),
            "temperature": 0,
            # "enable_thinking": False,
            "include_reasoning": False,
            "chat_template_kwargs":{"enable_thinking": False}
        }
        try:
            response = post_json_with_retry(endpoint, payload, headers, timeout)
            content = response.json().get("choices", [{}])[0].get("message", {}).get("content", "")
            self.llm_response = content
            with open(self.llm_response_path, "w", encoding="utf-8") as file:
                file.write(content)
        except Exception as exc:
            logger.warning(f"task-[{self.doc_uuid}] llm request failed: {exc}")
            return []

        cleaned = strip_code_fences(self.llm_response)
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError:
            match = re.search(r"\[.*\]", cleaned, re.S)
            if not match:
                logger.warning(f"task-[{self.doc_uuid}] llm response not valid json")
                return []
            try:
                parsed = json.loads(match.group(0))
            except json.JSONDecodeError:
                logger.warning(f"task-[{self.doc_uuid}] llm extracted response not valid json")
                return []

        if isinstance(parsed, dict):
            parsed = parsed.get("titles") or parsed.get("items") or []
        if not isinstance(parsed, list):
            return []

        normalized = []
        for item in parsed:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title", "")).strip()
            try:
                level = int(item.get("level", 0))
            except (TypeError, ValueError):
                level = 0
            if title and 1 <= level <= MAX_HEADING_LEVEL:
                normalized.append({"title": title, "level": level})
        return normalized

    def apply_rule_fallback_levels(self, candidates: List[Dict[str, Union[str, int, None]]]) -> List[Dict[str, Union[str, int]]]:
        """当 LLM 不可用时，使用规则初判结果做兜底层级。"""
        fallback = []
        for candidate in candidates:
            title = str(candidate.get("title", "")).strip()
            if not title:
                continue
            try:
                level = int(candidate.get("rule_level", 0))
            except (TypeError, ValueError):
                level = 0
            fallback.append({"title": title, "level": max(1, min(level or 1, MAX_HEADING_LEVEL))})
        return fallback

    def build_outline_tree_from_candidates(self, titles: List[Dict[str, Union[str, int]]]) -> List[Dict[str, Union[str, int, list]]]:
        """把确认后的标题序列构造成目录树。"""
        deduped, last_title, last_level = [], None, 0
        for item in titles:
            title = str(item.get("title", "")).strip()
            level = int(item.get("level", 1))
            if not title:
                continue
            normalized_title = normalize_title_text(title)
            if normalized_title and normalized_title == last_title:
                continue
            if level > last_level + 1:
                level = last_level + 1 if last_level else 1
            level = max(1, min(level, MAX_HEADING_LEVEL))
            deduped.append({"title": title, "level": level})
            last_title, last_level = normalized_title or title, level

        outline_tree, stack = [], []
        for index, item in enumerate(deduped, 1):
            node = {"id": index, "title": item["title"], "level": item["level"], "children": []}
            while stack and int(stack[-1]["level"]) >= int(node["level"]):
                stack.pop()
            if stack:
                stack[-1]["children"].append(node)
            else:
                outline_tree.append(node)
            stack.append(node)

        self.useful_llm_response = deduped
        self.outline_tree = outline_tree
        self.save_json(self.useful_response_path, deduped)
        self.save_json(self.outline_tree_path, outline_tree)
        return outline_tree

    def match_and_rename_section(self) -> None:
        """把确认过的标题映射回切分后的正文。"""
        self.annotate_result = []
        titles = [
            {"title": str(item.get("title", "")).strip(), "level": item.get("level", 1)}
            for item in self.useful_llm_response
            if str(item.get("title", "")).strip()
        ]
        title_index = 0
        matched_count = 0

        for split_item in self.text_splits:
            if isinstance(split_item, dict):
                current_text = str(split_item.get("text", "")).strip()
                split_kind = str(split_item.get("kind", "body") or "body")
            else:
                current_text = str(split_item).strip("$").strip()
                split_kind = "title" if "$" in str(split_item) else "body"
            if not current_text:
                continue

            if split_kind == "title" and title_index < len(titles):
                current_title = titles[title_index]["title"]
                if titles_match(current_title, current_text):
                    self.annotate_result.append({"content": current_text, "level": titles[title_index]["level"]})
                    title_index += 1
                    matched_count += 1
                    continue

            self.annotate_result.append({"content": current_text, "level": "para"})

        unmatched_count = len(titles) - matched_count
        logger.info(
            f"task-[{self.doc_uuid}] {self.file_name} matched_titles={matched_count} unmatched_titles={unmatched_count}"
        )

    def rename_titles(self) -> List[Dict[str, Union[str, int]]]:
        """在最终导出前统一重编号。"""
        output_json = []
        rank_recorder = [0] * MAX_HEADING_LEVEL
        for record in self.annotate_result:
            idx = record["level"]
            content = str(record["content"])
            if idx not in ("para", "title"):
                level = int(idx)
                level = max(1, min(level, MAX_HEADING_LEVEL))
                content = remove_title_patterns(content, TITLE_PATTERNS)
                rank_recorder[level - 1] += 1
                for reset_index in range(level, MAX_HEADING_LEVEL):
                    rank_recorder[reset_index] = 0
                if level == 1:
                    content = arabic_to_chinese(int(rank_recorder[0])) + "、" + content
                else:
                    number_parts = [str(rank_recorder[index]) for index in range(1, level) if rank_recorder[index] > 0]
                    content = ".".join(number_parts) + ". " + content
            record["content"] = content
            output_json.append(record)
        self.annotate_result = output_json
        return output_json

    def finalize_output(self) -> bool:
        """统一写出中间 JSON 和最终 docx。"""
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} writing output artifacts")
        self.save_json(self.sections_path, self.sections)
        self.save_json(self.annotate_result_path, self.annotate_result)
        json_to_docx(self.annotate_result, self.result_docx_path)
        is_ok = not self.check_empty_doc()
        logger.info(
            f"task-[{self.doc_uuid}] {self.file_name} output finished: ok={is_ok} result_docx={self.result_docx_path}"
        )
        return is_ok

    def docx_title_strategy(self) -> bool:
        """有稳定 TOC 的 docx 快速重构路径。"""
        try:
            logger.info(f"task-[{self.doc_uuid}] {self.file_name} using docx_title_strategy")
            self.useful_llm_response = self.extract_docx_toc(self.working_docx_path)
            self.save_json(self.useful_response_path, self.useful_llm_response)
            native_docx_text = self.load_docx_native_text()
            if native_docx_text:
                logger.info(
                    f"task-[{self.doc_uuid}] {self.file_name} using native docx paragraphs for toc-based section splitting"
                )
                self.parsed_file_str = native_docx_text
            else:
                logger.warning(
                    f"task-[{self.doc_uuid}] {self.file_name} native docx text unavailable, fallback to parsed text"
                )
                self.ensure_parsed_text()
            catalog_aware_lines = self.mark_catalog_lines(
                self.parsed_file_str,
                [str(item.get("title", "")).strip() for item in self.useful_llm_response],
            )
            self.extract_sections(catalog_aware_lines)
            self.match_and_rename_section()
            self.rename_titles()
            self.build_outline_tree_from_candidates(self.useful_llm_response)  # type: ignore[arg-type]
            return self.finalize_output()
        except Exception as exc:
            logger.exception(f"task-[{self.doc_uuid}] {self.file_name} docx title strategy failed: {exc}")
            return False

    def run_text_or_candidate_strategy(self, candidates: List[Dict[str, Union[str, int, None]]]) -> bool:
        """fallback 主链：候选 -> 判级 -> 目录树 -> 正文重构。"""
        if not candidates:
            logger.warning(f"task-[{self.doc_uuid}] {self.file_name} no title candidates found")
            return False
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} candidate strategy start: candidates={len(candidates)}")
        titles = self.request_title_hierarchy_llm(candidates) or self.apply_rule_fallback_levels(candidates)
        self.build_outline_tree_from_candidates(titles)
        self.extract_sections()
        self.match_and_rename_section()
        self.rename_titles()
        return self.finalize_output()

    def fallback_strategy(self) -> bool:
        """非 TOC 路径的统一分流入口。"""
        source_type = self.detect_file_type(self.original_file_path)
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} using fallback_strategy source_type={source_type}")
        if source_type == "txt":
            return self.run_text_or_candidate_strategy(self.extract_title_candidates_from_text())
        if source_type == "pdf":
            page_results = self.parse_pages_with_vl(self.original_file_path)
            self.parsed_payload = page_results
            self.parsed_file_str = self.build_text_from_vl_pages(page_results)
            return self.run_text_or_candidate_strategy(self.extract_title_candidates_from_vl_pages(page_results))
        if source_type == "docx":
            self.ensure_parsed_text()
            native_candidates = self.parse_native_docx_candidates(self.working_docx_path)
            if native_candidates and not self.should_fallback_docx_to_ocr(native_candidates, self.working_docx_path):
                return self.run_text_or_candidate_strategy(native_candidates)
            pdf_path = self.convert_docx_to_pdf(self.working_docx_path)
            if pdf_path:
                page_results = self.parse_pages_with_vl(pdf_path)
                self.parsed_payload = page_results
                self.parsed_file_str = self.build_text_from_vl_pages(page_results)
                return self.run_text_or_candidate_strategy(self.extract_title_candidates_from_vl_pages(page_results))
            if native_candidates:
                logger.warning(f"task-[{self.doc_uuid}] {self.file_name} docx->pdf or vl parsing failed, using native candidates")
                return self.run_text_or_candidate_strategy(native_candidates)
        return False

    def prepare_source_file(self) -> None:
        """根据源文件类型准备实际参与重构的输入文件。"""
        if self.detect_file_type(self.original_file_path) == "doc":
            logger.info(f"task-[{self.doc_uuid}] {self.file_name} converting doc to docx")
            self.working_docx_path = self.convert_doc_to_docx(self.original_file_path)
        else:
            self.working_docx_path = self.original_file_path

    def check_empty_doc(self) -> bool:
        """检查输出 docx 是否为空文档。"""
        try:
            doc = Document(self.result_docx_path)
        except Exception:
            return True
        return all(not paragraph.text.strip() for paragraph in doc.paragraphs)

    def annotate(self) -> bool:
        """执行单文档重构主流程。"""
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} annotate start: source={self.original_file_path}")
        self.prepare_source_file()
        if self.detect_file_type(self.working_docx_path) == "docx":
            toc = self.extract_docx_toc(self.working_docx_path)
            if self.has_at_least_n_levels(2, toc):
                logger.info(f"task-[{self.doc_uuid}] {self.file_name} detected toc levels={len({item['level'] for item in toc})}")
                return self.docx_title_strategy()
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} no stable toc detected, switching to fallback")
        return self.fallback_strategy()


# ---------------------------------------------------------------------------
# 3. 算子单任务入口
# ---------------------------------------------------------------------------

def run_single_task(inputs: Dict[str, Any], config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """执行单文件重构任务并返回结构化结果。"""
    if not isinstance(inputs, dict):
        raise ValueError("inputs must be a dict")

    validate_single_task_inputs(inputs)
    project_config = copy.deepcopy(config or load_config())
    obs_config = merge_obs_config(project_config.get("obs") or {}, inputs)
    runtime_config = build_runtime_config(project_config, inputs, obs_config)

    raw_uri = str(inputs.get("raw_uri") or "").strip()
    parsed_uri = str(inputs.get("parsed_uri") or "").strip()
    output_uri = str(inputs.get("output_uri") or "").strip()
    task_id = build_task_id(raw_uri, str(inputs.get("task_id") or "").strip() or None)
    local_paths = build_local_paths(str(obs_config.get("temp_root") or "temp"), task_id, raw_uri)
    keep_temp_on_failure = bool(obs_config.get("keep_temp_on_failure", True))
    keep_temp_on_success = bool(obs_config.get("keep_temp_on_success", False))
    runtime_config_path = write_runtime_config(local_paths["task_root"], runtime_config)
    storage = ObsStorageClient(obs_config)

    logger.info("single task start: task_id=%s raw_uri=%s output_uri=%s", task_id, raw_uri, output_uri)
    try:
        previous_config_path = os.environ.get(CONFIG_ENV_VAR, "")
        os.environ[CONFIG_ENV_VAR] = runtime_config_path
        raw_path = storage.download_file(raw_uri, local_paths["raw_path"])
        parsed_result = try_read_parsed_text(storage, parsed_uri)
        annotator = FileAssetAnnotator(raw_path, parsed_result["parsed_raw"], local_paths["output_dir"])
        if not annotator.annotate():
            raise RuntimeError(f"annotate failed for task {task_id}")
        if not Path(annotator.result_docx_path).exists():
            raise RuntimeError(f"result docx not found: {annotator.result_docx_path}")
        storage.upload_file(annotator.result_docx_path, output_uri)
        quality_eval = run_quality_eval_for_reconstruct(
            annotate_result_path=annotator.annotate_result_path,
            raw_file_path=raw_path,
            output_dir=local_paths["output_dir"],
        )
        logger.info("single task finished: task_id=%s uploaded=%s", task_id, output_uri)
        result = {
            "mode": "single",
            "task_id": task_id,
            "result_docx_uri": output_uri,
            "used_fallback_parsed": bool(parsed_result["used_fallback_parsed"]),
            "quality_eval": quality_eval,
        }
        if keep_temp_on_success:
            logger.info("single task temp retained after success: task_id=%s temp_dir=%s", task_id, local_paths["task_root"])
        else:
            shutil.rmtree(local_paths["task_root"], ignore_errors=True)
        return result
    except Exception:
        if not keep_temp_on_failure:
            shutil.rmtree(local_paths["task_root"], ignore_errors=True)
        logger.exception("single task failed: task_id=%s", task_id)
        raise
    finally:
        if previous_config_path:
            os.environ[CONFIG_ENV_VAR] = previous_config_path
        else:
            os.environ.pop(CONFIG_ENV_VAR, None)


def run_batch_tasks(inputs: Dict[str, Any], config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """按目录前缀批量执行文件重构任务。"""
    if not isinstance(inputs, dict):
        raise ValueError("inputs must be a dict")

    validate_batch_task_inputs(inputs)
    project_config = copy.deepcopy(config or load_config())
    obs_config = merge_obs_config(project_config.get("obs") or {}, inputs)
    storage = ObsStorageClient(obs_config)

    raw_uri = str(inputs.get("raw_uri") or "").strip()
    parsed_uri = str(inputs.get("parsed_uri") or "").strip()
    output_uri = str(inputs.get("output_uri") or "").strip()
    batch_task_id = build_task_id(raw_uri, str(inputs.get("task_id") or "").strip() or None)

    raw_bucket, raw_prefix = split_obs_prefix(raw_uri)
    parsed_bucket, parsed_prefix = split_obs_prefix(parsed_uri) if parsed_uri else (raw_bucket, "")
    output_bucket, output_prefix = split_obs_prefix(output_uri)

    objects = sorted(storage.list_objects(raw_bucket, raw_prefix), key=lambda item: str(item.get("key", "")))
    supported_objects = [
        str(item.get("key", ""))
        for item in objects
        if str(item.get("key", "")).lower().endswith(tuple(SUPPORTED_EXTENSIONS))
    ]
    if not supported_objects:
        raise RuntimeError(f"no supported source files found under raw prefix: {raw_uri}")

    logger.info(
        "batch task start: task_id=%s raw_uri=%s files=%s",
        batch_task_id,
        raw_uri,
        len(supported_objects),
    )

    results: List[Dict[str, Any]] = []
    failures: List[Dict[str, str]] = []
    for object_key in supported_objects:
        child_inputs = build_batch_child_inputs(
            inputs,
            raw_bucket,
            raw_prefix,
            parsed_bucket,
            parsed_prefix,
            output_bucket,
            output_prefix,
            object_key,
        )
        try:
            results.append(run_single_task(child_inputs, config=project_config))
        except Exception as exc:
            failures.append(
                {
                    "raw_uri": str(child_inputs.get("raw_uri", "")),
                    "error": str(exc),
                }
            )
            logger.warning(
                "batch child task failed: raw_uri=%s error=%s",
                child_inputs.get("raw_uri", ""),
                exc,
            )

    summary = {
        "mode": "batch",
        "task_id": batch_task_id,
        "processed": len(supported_objects),
        "succeeded": len(results),
        "failed": len(failures),
        "quality_eval_succeeded": sum(1 for result in results if result.get("quality_eval", {}).get("success")),
        "quality_eval_failed": sum(1 for result in results if not result.get("quality_eval", {}).get("success")),
        "quality_passed": sum(1 for result in results if result.get("quality_eval", {}).get("pass")),
        "quality_manual_check": sum(1 for result in results if result.get("quality_eval", {}).get("manual_check")),
        "quality_failed": sum(
            1
            for result in results
            if result.get("quality_eval", {}).get("success")
            and not result.get("quality_eval", {}).get("pass")
            and not result.get("quality_eval", {}).get("manual_check")
        ),
        "results": results,
        "failures": failures,
    }
    logger.info(
        "batch task finished: task_id=%s processed=%s succeeded=%s failed=%s",
        batch_task_id,
        summary["processed"],
        summary["succeeded"],
        summary["failed"],
    )
    return summary


def run_operator_task(inputs: Dict[str, Any], config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """统一路由单任务和目录前缀批量任务。"""
    return run_batch_tasks(inputs, config=config) if detect_batch_mode(inputs) else run_single_task(inputs, config=config)
