"""文件重构算子的主流程编排。

本文件负责文档类型路由、版面解析、标题判级、章节切分、导出和质量评估调度。
任务运行时准备放在 `task_runtime.py`；标题、DOCX、JSONL、PDF 和局部 VL 逻辑
分别放在对应模块中维护。
"""

import copy
import json
import os
import re
import shutil
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import urllib3
from docx import Document

from annotator_remote import (
    build_vl_page_messages,
    get_pdf_page_count,
    is_retryable_request_error,
    is_vl_page_payload,
    normalize_vl_page_result,
    post_json_once,
    post_json_with_retry,
    render_pdf_pages,
    run_page_batch,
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
    mark_catalog_lines,
    normalize_title_text,
    remove_title_patterns,
    split_known_title_prefix,
    titles_match,
)
from log import init_logger
import docx_pipeline
import title_pipeline
import vl_enrichment
from jsonl_layout import (
    build_structured_lines_from_jsonl,
    build_title_candidates_from_jsonl,
    extract_jsonl_layout_text,
    extract_text_from_jsonl_items,
    is_jsonl_element_list,
    jsonl_items_have_coordinates,
)
from obs_storage import ObsStorageClient
from pdf_layout import analyze_pdf_layout, extract_pdf_layout_text
from reconstruct_quality_eval import run_quality_eval_for_reconstruct
from task_runtime import (
    CONFIG_ENV_VAR,
    SUPPORTED_EXTENSIONS,
    apply_service_override,
    build_batch_child_inputs,
    build_local_paths,
    build_runtime_config,
    build_sandbox_name,
    build_task_id,
    cleanup_task_directory,
    detect_batch_mode,
    load_config,
    load_project_config,
    merge_obs_config,
    split_obs_prefix,
    try_read_parsed_text,
    validate_minio_download_path,
    validate_batch_task_inputs,
    validate_single_task_inputs,
    write_runtime_config,
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

VL_PAGE_PARSE_ATTEMPTS = 2
VL_RAW_RESPONSE_PREVIEW_LIMIT = 2000
PDF_TEXT_MIN_CHARS = 500
PDF_TEXT_VALID_CHAR_RATIO = 0.5
PDF_TITLE_CANDIDATE_MIN_COUNT = 2
PDF_VISUAL_HEADING_SCORE_THRESHOLD = 3.0
PDF_VISUAL_LEVEL_NORMALIZE_SCORE_THRESHOLD = 4.5
LOCAL_VL_PAGE_MULTIPLIER = vl_enrichment.LOCAL_VL_PAGE_MULTIPLIER
LOCAL_VL_ABSOLUTE_MAX_PAGES = vl_enrichment.LOCAL_VL_ABSOLUTE_MAX_PAGES
LLM_CANDIDATE_LIMIT = title_pipeline.LLM_CANDIDATE_LIMIT
LLM_RESERVED_JSONL_MAIN_LIMIT = title_pipeline.LLM_RESERVED_JSONL_MAIN_LIMIT
LLM_CONTEXT_LIMIT = title_pipeline.LLM_CONTEXT_LIMIT
LLM_STRONG_TITLE_PATTERNS = title_pipeline.LLM_STRONG_TITLE_PATTERNS
DEFAULT_LLM_PROMPT = """
你是文档标题筛选与层级判定助手。请从候选中保留真标题，并返回合理 level（1-6）。

候选字段：
- title：候选文本
- rule_level：编号/文本规则初判层级，不能机械照搬
- layout_level_hint：视觉版面层级参考，不能机械照搬
- section_scope_hint：版面作用域参考，可为 main / local / parallel_topic / 空
- context_before/context_after：截断后的前后文
- source_type：来源，如 pdf_layout_visual / pdf_layout_weak_visual / pdf_layout_semantic_heading / text
- font_size_max、visual_heading_score、bold_signal：PDF/JSONL 视觉信号
- page_number/logical_page/zone_id/local_column_id：PDF/JSONL 版面位置
- jsonl_type：上游 JSONL 类型。jsonl_level 仅保留在中间文件中排查，不参与本次判级。

判定原则：
- 真标题通常是短语或短句，概括后续内容；可带编号，如 一、（一）、1.、1.1、第一章。
- 研报、年报、ESG 报告通常包含多个正文主章节；不要只把第一个主标题判为 level=1，然后把后续主章节全部压成 level=2。
- level=1 应用于正文主章节：视觉上独立、后续覆盖较大篇幅、后面常跟多个子标题或大量正文。
- level=2/3 应用于主章节下的小节、条目、案例或局部专题。
- “篇/章/专题页”等短标题如果视觉独立、后续跨多页或覆盖大量内容，应优先视为正文主章节或较高层级标题。
- rule_level 只表示本地编号/文本规则初判，layout_level_hint 更偏向字号、加粗、位置等视觉结构；二者都只是参考，最终 level 需要结合上下文判断。
- section_scope_hint=main 倾向正文主章节，可优先考虑 level=1。
- section_scope_hint=local 倾向同页/局部说明小标题，一般不应判为 level=1，除非它本身有明确章节编号或明显覆盖大篇幅正文。
- section_scope_hint=parallel_topic 倾向同一父章节下的并列专题，优先考虑 level=2。
- 同一局部说明区、同一页面或同一视觉区域中的连续短标题，不应仅因视觉信号强就全部升为 level=1。
- source_type 为 pdf_layout_visual、pdf_layout_weak_visual、pdf_layout_semantic_heading 且文本短、无句号、视觉分较高时，要认真判断为标题，不要轻易丢弃。
- 不要把大量标题统一判成同一层级；应结合编号形式、视觉信号、上下文和候选顺序形成合理树。
- 相同编号格式或同一视觉样式的并列标题应保持同级。
- 连续标题可能来自 PDF/JSONL 版面排序，不要仅因中间无正文就改变层级；如果后一个标题视觉更弱、编号更细、语义明显属于前一个标题下的子主题，则可以判为下级。
- 候选数组已按文档阅读顺序排列，可根据相邻数组元素判断并列或父子关系。
- 完整正文句子、表格项、纯数字、金额、百分比、页眉页脚、日期落款不要作为标题。

输出要求：
- 只返回合法 JSON 数组。
- 每个元素格式为：{"title": "原始标题文本", "level": 1}
- 不要改写 title，不要返回 reason/confidence/explanation。

候选数据：
{candidates_json}"""


DEFAULT_VL_PROMPT = """你是一个文档局部图文增强助手。

你的任务是解析单页文档图片，并且只返回严格 JSON。
不要解释，不要总结，不要输出 Markdown，不要使用代码块包裹。
除了 JSON 之外不要输出任何其他内容。

你必须返回一个 JSON 对象，且顶层只允许包含以下字段：
- page_number：整数
- title_candidates：数组
- content_blocks：数组

你的职责是：
1. 保守地提取页面中遗漏的局部标题候选
2. 只抽取表格、图片、图表、指标卡、图注、资料来源等图文增强信息
3. 不要重写整页正文，不要做最终全文结构总结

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
- 按阅读顺序返回页面中的图文增强块，不要返回普通正文段落
- 阅读顺序要求：
  - 先上后下
  - 同一水平区域内先左后右
  - 若是双栏或多栏，先左栏再右栏
- 尽量忠实保留图表、图注、资料来源和图片关键文字，不要改写
- 不要把普通正文、长段落、列表正文放入 content_blocks
- 表格内容标记为 table_text；如果表格清晰，可在 text 中使用 Markdown 表格，无法识别的单元格留空或写“无法识别”
- 图片、图表、指标卡有信息价值时，提取关键文字或 1-3 句简短说明，标记为 figure_text
- 图题、图注、资料来源标记为 figure_caption
- 指标卡、图文卡片按短列表或短段落输出，不要拼成超长正文
- 装饰性图片、无信息图标、背景元素标记为 decoration，不要放入正文内容
- 重复页码、页眉、页脚应标记为 header/footer

content_blocks 中每个元素格式必须为：
{
  "kind": "title" | "paragraph" | "list_item" | "table_text" | "figure_text" | "figure_caption" | "decoration" | "header" | "footer",
  "text": "原始文本"
}

精度优先规则：
如果不确定某段文字是不是标题，请按“不是标题”处理，不要放入 title_candidates。
如果某段内容是普通正文，请不要放入 content_blocks。

现在请解析这一页。
page_number={page_number}"""

logger = init_logger(name="gen_annotate_docs", log_dir="logs")

# ---------------------------------------------------------------------------
# 1. 文件重构执行器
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
        self.layout_structured_lines: List[Dict[str, Any]] = []
        self.local_vl_evidence_lines: List[Dict[str, Any]] = []
        self.docx_paragraphs: List[Dict[str, Any]] = []
        self.outline_tree: List[Dict[str, Union[str, int, list]]] = []
        self.document_title = ""
        self.quality_manual_check_reason = ""
        self.preferred_quality_reference_source = "raw_file"
        self.temp_dir = os.path.abspath(result_dir)
        self.work_dir = os.path.join(self.temp_dir, self.file_name)
        os.makedirs(self.temp_dir, exist_ok=True)
        os.makedirs(self.work_dir, exist_ok=True)

        self.candidates_path = os.path.join(self.temp_dir, f"{self.file_name}_title_candidates.json")
        self.llm_response_path = os.path.join(self.temp_dir, f"{self.file_name}_llm_response.txt")
        self.text_split_path = os.path.join(self.temp_dir, f"{self.file_name}_text_splits.json")
        self.useful_response_path = os.path.join(self.temp_dir, f"{self.file_name}_useful_response.json")
        self.annotate_result_path = os.path.join(self.temp_dir, f"{self.file_name}_annotate_result.json")
        self.result_docx_path = os.path.join(self.temp_dir, f"{self.file_name}_结果.docx")
        self.vl_diagnostics_path = os.path.join(self.work_dir, f"{self.file_name}_vl_diagnostics.json")
        self.pdf_layout_blocks_path = os.path.join(self.work_dir, f"{self.file_name}_pdf_layout_blocks.json")
        self.ocr_jsonl_layout_blocks_path = os.path.join(
            self.work_dir,
            f"{self.file_name}_ocr_jsonl_layout_blocks.json",
        )
        self.working_docx_path = self.original_file_path

    @staticmethod
    def parse_payload(parsed_file_str: str) -> Optional[Union[Dict, List]]:
        """尽量把传入的 parsed 文本解释为 JSON 结构。

        支持三种格式：
        - 合法 JSON 对象或数组
        - 标准 JSONL（每行一个 JSON 对象），解析为 List[Dict]
        """
        if not isinstance(parsed_file_str, str) or not parsed_file_str.strip():
            return None
        stripped = parsed_file_str.strip()
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            pass
        # 尝试按标准 JSONL 逐行解析
        items: list = []
        for line in stripped.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    items.append(obj)
            except json.JSONDecodeError:
                continue
        if items:
            return items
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
            # 优先检测 JSONL 元素数组
            if is_jsonl_element_list(payload):
                text = extract_text_from_jsonl_items(payload)
                if text:
                    return text
            # 原有 list 处理逻辑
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
    ) -> bool:
        """对运行所需配置做前置校验。

        这里的目标不是做完整 schema 校验，而是在真正执行前尽早发现关键缺失项，
        避免错误拖到网络请求或文件转换阶段才暴露。
        """
        if require_vl and not self.get_config_value("vl", "endpoint"):
            raise RuntimeError("missing required config: vl.endpoint")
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
        return ext.lstrip(".") if ext in SUPPORTED_EXTENSIONS else "unknown"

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

    def set_document_title(self, title: object, source: str = "") -> None:
        """把识别到的文章总标题保存到 self.document_title"""
        text = str(title or "").strip()
        if not text or getattr(self, "document_title", ""):
            return
        self.document_title = text
        logger.info(
            "task-[%s] %s detected document title from %s: %s",
            self.doc_uuid,
            self.file_name,
            source or "unknown",
            text,
        )

    @staticmethod
    def looks_like_document_title(text: str, next_line: str = "") -> bool:
        """判断某一行文本“像不像文章总标题”"""
        value = str(text or "").strip()
        compact = re.sub(r"\s+", "", value)
        if len(compact) < 6 or len(compact) > 60:
            return False
        if re.search(r"[。！？!?；;]$", value):
            return False
        if infer_title_level(value) > 0:
            return False
        title_keywords = ("报告", "说明书", "白皮书", "公告", "年报", "季报", "半年报", "招股书", "ESG")
        if not any(keyword in value for keyword in title_keywords):
            return False
        next_value = str(next_line or "").strip()
        return not next_value or len(re.sub(r"\s+", "", next_value)) >= 4

    def detect_document_title_from_text(self, text: str, source: str) -> None:
        """从一段纯文本里尝试识别文章总标题"""
        if getattr(self, "document_title", ""):
            return
        lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
        if not lines:
            return
        next_line = lines[1] if len(lines) > 1 else ""
        if self.looks_like_document_title(lines[0], next_line):
            self.set_document_title(lines[0], source)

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

    def get_quality_reference_text(self) -> str:
        """返回可用于质量评估兜底的 parsed 纯文本。"""
        if is_jsonl_element_list(self.parsed_payload):
            return extract_text_from_jsonl_items(self.parsed_payload).strip()

        text = str(self.parsed_file_str or "").strip()
        if not text:
            return ""
        if isinstance(self.parsed_payload, (dict, list)):
            return text
        if text.startswith(("{", "[")):
            return ""
        return text

    def load_docx_native_text(self) -> str:
        """直接从 docx 原生段落提取正文文本。

        这个 helper 只服务于“已检测到稳定 TOC 的 docx”分支。
        设计目的不是替代通用 `ensure_parsed_text()`，而是避免外部 parsed
        把段落边界打平之后，导致 TOC 标题无法按行回切正文。
        """
        if self.detect_file_type(self.working_docx_path) != "docx":
            return ""
        paragraphs = getattr(self, "docx_paragraphs", None) or docx_pipeline.extract_docx_paragraphs(self.working_docx_path)
        return "\n".join(
            str(paragraph.get("text", "")).strip()
            for paragraph in paragraphs
            if str(paragraph.get("text", "")).strip()
        )

    def extract_docx_document_title(self, docx_path: Optional[str] = None) -> str:
        """从 Word 原生 Title/标题 样式中提取文章总标题。"""
        path = docx_path or self.working_docx_path
        if self.detect_file_type(path) != "docx":
            return ""
        paragraphs = getattr(self, "docx_paragraphs", None) or docx_pipeline.extract_docx_paragraphs(path)
        return docx_pipeline.extract_document_title(paragraphs)

    def extract_docx_toc(self, docx_path: Optional[str] = None) -> List[Dict[str, Union[str, int]]]:
        """从 docx 的 Heading 样式中直接提取目录树。"""
        path = docx_path or self.working_docx_path
        paragraphs = getattr(self, "docx_paragraphs", None) or docx_pipeline.extract_docx_paragraphs(path)
        return docx_pipeline.extract_heading_toc(paragraphs)

    @staticmethod
    def has_at_least_n_levels(n: int, toc: List[Dict[str, Union[str, int]]]) -> bool:
        """判断提取到的 TOC 是否至少有 n 个层级。"""
        return len({item["level"] for item in toc if item.get("level")}) >= n

    def build_catalog_aware_lines(self, known_titles: List[str]) -> List[Dict[str, str]]:
        """根据已确认标题列表，把文档开头目录页降级为 catalog 行。"""
        structured_lines, meta = mark_catalog_lines(self.parsed_file_str, known_titles)
        catalog_count = int(meta.get("catalog_count", 0) or 0)
        if catalog_count:
            logger.info(
                f"task-[{self.doc_uuid}] {self.file_name} catalog lines downgraded to para: {catalog_count}"
                f" start_reason={meta.get('start_reason') or 'unknown'}"
            )
        return structured_lines

    def build_vl_page_messages(self, image_url: str, page_number: int) -> List[Dict]:
        """从配置读取 VL prompt，并组装成标准多模态消息。"""
        prompt, prompt_source = self.get_prompt_text("vl", page_number=page_number)
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} using {prompt_source}")
        return build_vl_page_messages(prompt, image_url)

    @staticmethod
    def is_ignored_vl_block(block: Dict[str, object]) -> bool:
        """判断 VL 文本块是否应从正文和候选上下文中忽略。"""
        return str(block.get("kind", "")).strip().lower() in {"header", "footer", "decoration"}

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

    def extract_pdf_text(self, pdf_path: str) -> str:
        """从 PDF 抽取全文，优先支撑普通文本型 PDF 的轻量重构路径。"""
        try:
            import fitz  # type: ignore

            pdf_doc = fitz.open(pdf_path)
            try:
                page_texts = []
                for page_index in range(pdf_doc.page_count):
                    text = pdf_doc.load_page(page_index).get_text("text").strip()
                    if text:
                        page_texts.append(text)
                return "\n".join(page_texts)
            finally:
                pdf_doc.close()
        except Exception as exc:
            logger.warning(
                "task-[%s] %s pdf text extraction failed: error=%s",
                self.doc_uuid,
                self.file_name,
                exc,
            )
            return ""

    @staticmethod
    def is_pdf_text_usable(text: str) -> bool:
        """判断 PDF 抽取文本是否足以进入文本重构路径。"""
        compact = re.sub(r"\s+", "", text or "")
        if len(compact) < PDF_TEXT_MIN_CHARS:
            return False
        valid_chars = re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", compact)
        return (len(valid_chars) / max(len(compact), 1)) >= PDF_TEXT_VALID_CHAR_RATIO

    def select_vl_enrichment_pages(
        self,
        structured_lines: Optional[List[Dict[str, Any]]],
        candidates: List[Dict[str, Any]],
        max_pages: Optional[int] = None,
    ) -> List[int]:
        """选择少量局部 VL 增强页，控制图文增强调用范围。"""
        return vl_enrichment.select_vl_enrichment_pages(
            structured_lines,
            candidates,
            max_pages=max_pages if max_pages is not None else self.local_vl_max_pages(),
        )

    def local_vl_max_pages(self) -> int:
        """由 VL 并发数派生局部增强页预算，不新增独立配置。"""
        max_concurrency = max(1, min(5, self.get_config_int("vl", "max_concurrency") or 3))
        return min(max_concurrency * LOCAL_VL_PAGE_MULTIPLIER, LOCAL_VL_ABSOLUTE_MAX_PAGES)

    def enrich_with_local_vl(
        self,
        candidates: List[Dict[str, Any]],
        structured_lines: Optional[List[Dict[str, Any]]],
    ) -> Tuple[List[Dict[str, Any]], Optional[List[Dict[str, Any]]]]:
        """用局部图表/图片页 VL 结果补充候选和图文增强块。"""
        if self.detect_file_type(self.original_file_path) != "pdf" or not structured_lines:
            return candidates, structured_lines
        evidence_lines = getattr(self, "local_vl_evidence_lines", []) or []
        selection_lines = list(structured_lines)
        if evidence_lines:
            selection_lines.extend(evidence_lines)
        selected_pages = self.select_vl_enrichment_pages(selection_lines, candidates)
        if not selected_pages:
            return candidates, structured_lines

        logger.info(
            "task-[%s] %s local vl selected_pages=%s structured_lines=%s evidence_lines=%s",
            self.doc_uuid,
            self.file_name,
            selected_pages,
            len(structured_lines),
            len(evidence_lines),
        )
        try:
            page_results = self.parse_pages_with_vl(self.original_file_path, page_numbers=selected_pages)
        except Exception as exc:
            logger.warning("task-[%s] %s local vl failed: pages=%s error=%s", self.doc_uuid, self.file_name, selected_pages, exc)
            return candidates, structured_lines

        vl_candidates = self.extract_title_candidates_from_vl_pages(page_results)
        merged_candidates, added_candidates = vl_enrichment.merge_vl_candidates(candidates, vl_candidates)
        structured_lines, added_body_pages = vl_enrichment.merge_vl_content_blocks(
            structured_lines,
            page_results,
            evidence_lines=evidence_lines,
        )

        self.candidates = merged_candidates
        if hasattr(self, "candidates_path"):
            self.save_json(self.candidates_path, merged_candidates)
        logger.info(
            "task-[%s] %s local vl added_candidates=%s added_body_pages=%s",
            self.doc_uuid,
            self.file_name,
            added_candidates,
            added_body_pages,
        )
        return merged_candidates, structured_lines

    def run_pdf_text_strategy(
        self,
        text: str,
        source_label: str,
        structured_lines: Optional[List[Dict[str, Any]]] = None,
    ) -> bool:
        """以文本为主的 PDF 重构路径，复用现有标题候选和重构主链。"""
        if not self.is_pdf_text_usable(text):
            logger.info(
                "task-[%s] %s pdf %s text unavailable, text_len=%s",
                self.doc_uuid,
                self.file_name,
                source_label,
                len(re.sub(r"\s+", "", text or "")),
            )
            return False

        if source_label in {"parsed", "jsonl_layout"}:
            self.preferred_quality_reference_source = "parsed_text"
        elif source_label in {"layout", "pymupdf"}:
            self.preferred_quality_reference_source = "raw_file"

        self.parsed_file_str = text
        self.detect_document_title_from_text(text, f"pdf_{source_label}_first_line")
        candidates = self.extract_title_candidates_from_text(structured_lines=structured_lines)
        candidates, structured_lines = self.enrich_with_local_vl(candidates, structured_lines)
        if not candidates:
            logger.warning(
                "task-[%s] %s pdf %s text has no title candidates, fallback to next strategy",
                self.doc_uuid,
                self.file_name,
                source_label,
            )
            return False
        if len(candidates) < PDF_TITLE_CANDIDATE_MIN_COUNT:
            logger.warning(
                "task-[%s] %s pdf text title candidates weak, using text strategy with low confidence: source=%s candidates=%s",
                self.doc_uuid,
                self.file_name,
                source_label,
                len(candidates),
            )
        else:
            logger.info(
                "task-[%s] %s using pdf %s text strategy: text_len=%s candidates=%s",
                self.doc_uuid,
                self.file_name,
                source_label,
                len(re.sub(r"\s+", "", text or "")),
                len(candidates),
            )
        return self.run_text_or_candidate_strategy(candidates, structured_lines=structured_lines)

    def is_complex_pdf_layout(self, pdf_path: str) -> bool:
        """判断 PDF 是否属于复杂版式"""
        try:
            diagnostics = analyze_pdf_layout(pdf_path)
            diagnostics["strategy"] = "pdf_layout_detection"
            complex_layout = bool(diagnostics.get("complex_layout"))
            logger.info(
                "task-[%s] %s pdf layout analysis: complex=%s pages=%s wide_pages=%s blocks=%s",
                self.doc_uuid,
                self.file_name,
                complex_layout,
                diagnostics.get("page_count"),
                diagnostics.get("wide_page_count"),
                diagnostics.get("block_count"),
            )
            return complex_layout
        except Exception as exc:
            logger.warning(
                "task-[%s] %s pdf layout analysis failed: %s",
                self.doc_uuid,
                self.file_name,
                exc,
            )
            return False

    def run_pdf_layout_strategy(self, pdf_path: str) -> bool:
        """直接基于原始 PDF 的文本层做版面分析，用 PyMuPDF 从 PDF 中抽取文本块、坐标、字号、字体等信息，
        适合：有文本层但普通文本顺序容易乱的 PDF，比如研报、ESG 报告、横版 PPT 式 PDF。"""
        try:
            layout_result = extract_pdf_layout_text(pdf_path, return_blocks=True, return_structured=True)
            if len(layout_result) == 4:
                layout_text, diagnostics, layout_blocks, structured_lines = layout_result
            else:
                layout_text, diagnostics, layout_blocks = layout_result
                structured_lines = [{"text": line.strip(), "kind": "body"} for line in layout_text.splitlines() if line.strip()]
            self.layout_structured_lines = structured_lines
            self.local_vl_evidence_lines = layout_blocks
            diagnostics["layout_blocks_path"] = self.pdf_layout_blocks_path
            cover_titles = diagnostics.get("cover_titles") if isinstance(diagnostics, dict) else []
            if isinstance(cover_titles, list) and cover_titles:
                self.set_document_title(cover_titles[0], "pdf_cover_title")
            self.save_json(self.pdf_layout_blocks_path, layout_blocks)
            logger.info(
                "task-[%s] %s using pdf layout text strategy: text_len=%s wide_pages=%s zones=%s catalog_pages=%s filtered_header_footer=%s filtered_page_number=%s filtered_vertical=%s",
                self.doc_uuid,
                self.file_name,
                diagnostics.get("output_text_length"),
                diagnostics.get("wide_page_count"),
                diagnostics.get("zone_count"),
                diagnostics.get("catalog_page_numbers"),
                diagnostics.get("filtered_header_footer_count"),
                diagnostics.get("filtered_page_number_count"),
                diagnostics.get("filtered_vertical_decoration_count"),
            )
            return self.run_pdf_text_strategy(layout_text, "layout", structured_lines=structured_lines)
        except Exception as exc:
            logger.warning(
                "task-[%s] %s pdf layout strategy failed: %s",
                self.doc_uuid,
                self.file_name,
                exc,
            )
            return False

    def has_jsonl_payload(self) -> bool:
        """检测 parsed_payload 是否为 JSONL 元素数组。"""
        return is_jsonl_element_list(self.parsed_payload)

    def run_jsonl_layout_strategy(self, reason: str) -> bool:
        """基于 JSONL 格式的结构化文本重构策略。

        有 coordinates 时走 layout 管线（分栏检测、视觉标题定级）；
        无 coordinates 时直接构建 structured_lines。
        """
        if not is_jsonl_element_list(self.parsed_payload):
            return False
        items = self.parsed_payload
        try:
            has_coords = jsonl_items_have_coordinates(items)
            if has_coords:
                # 有坐标：走 layout 管线，利用排版位置信息
                layout_result = extract_jsonl_layout_text(
                    items, return_blocks=True, return_structured=True,
                )
                if len(layout_result) == 4:
                    jsonl_text, diagnostics, layout_blocks, structured_lines = layout_result
                else:
                    jsonl_text, diagnostics, layout_blocks = layout_result
                    structured_lines = [{"text": line.strip(), "kind": "body"} for line in jsonl_text.splitlines() if line.strip()]
                self.layout_structured_lines = structured_lines
                self.local_vl_evidence_lines = layout_blocks
                diagnostics["layout_blocks_path"] = self.ocr_jsonl_layout_blocks_path
                diagnostics["strategy_reason"] = reason
                diagnostics["jsonl_layout_mode"] = "layout_pipeline"
                cover_titles = diagnostics.get("cover_titles") if isinstance(diagnostics, dict) else []
                if isinstance(cover_titles, list) and cover_titles:
                    self.set_document_title(cover_titles[0], "jsonl_cover_title")
                self.save_json(self.ocr_jsonl_layout_blocks_path, layout_blocks)
                logger.info(
                    "task-[%s] %s using platform ocr jsonl layout strategy (layout_pipeline): reason=%s text_len=%s blocks=%s",
                    self.doc_uuid, self.file_name, reason,
                    diagnostics.get("output_text_length"),
                    diagnostics.get("block_count"),
                )
                return self.run_pdf_text_strategy(jsonl_text, "jsonl_layout", structured_lines=structured_lines)
            else:
                # 无坐标：直接构建 structured_lines 和标题候选
                structured_lines = build_structured_lines_from_jsonl(items)
                title_candidates = build_title_candidates_from_jsonl(items)
                jsonl_text = extract_text_from_jsonl_items(items)
                self.parsed_file_str = jsonl_text
                self.preferred_quality_reference_source = "parsed_text"
                self.layout_structured_lines = structured_lines
                diagnostics = {
                    "strategy": "jsonl_direct",
                    "jsonl_layout_mode": "direct_build",
                    "jsonl_item_count": len(items),
                    "heading_count": sum(1 for c in title_candidates if c.get("kind") == "semantic_heading"),
                    "output_text_length": len(jsonl_text),
                }
                logger.info(
                    "task-[%s] %s using jsonl layout strategy (direct_build): reason=%s items=%s headings=%s",
                    self.doc_uuid, self.file_name, reason,
                    len(items), len(title_candidates),
                )
                if not title_candidates:
                    return False
                return self.run_text_or_candidate_strategy(title_candidates, structured_lines=structured_lines)
        except Exception as exc:
            logger.warning(
                "task-[%s] %s jsonl layout strategy failed: reason=%s error=%s",
                self.doc_uuid, self.file_name, reason, exc,
            )
            return False

    @staticmethod
    def build_vl_fallback_page(page_number: int, text: str) -> Dict[str, object]:
        """构造 VL 失败后的标准页面结构。"""
        blocks = [{"kind": "paragraph", "text": text}] if text else []
        return {
            "page_number": page_number,
            "title_candidates": [],
            "content_blocks": blocks,
        }

    @staticmethod
    def summarize_vl_page_result(result: Dict[str, object]) -> Dict[str, object]:
        """为成功的 VL 页面结果构造紧凑诊断摘要。"""
        titles: List[str] = []
        for item in result.get("title_candidates", []):
            if not isinstance(item, dict):
                continue
            title = str(item.get("title", "") or "").strip()
            if title:
                titles.append(title[:80])

        block_kinds: List[str] = []
        content_previews: List[str] = []
        for block in result.get("content_blocks", []):
            if not isinstance(block, dict):
                continue
            kind = str(block.get("kind", "") or "")
            if kind:
                block_kinds.append(kind)
            text = re.sub(r"\s+", " ", str(block.get("text", "") or "")).strip()
            if text:
                content_previews.append(text[:120])
            if len(content_previews) >= 5:
                break
        return {
            "title_candidates": titles[:20],
            "content_block_kinds": block_kinds[:50],
            "content_previews": content_previews,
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
        started_at = time.monotonic()
        last_error = ""
        raw_response = ""
        attempts = 0
        for attempt in range(1, VL_PAGE_PARSE_ATTEMPTS + 1):
            attempts = attempt
            try:
                payload = {
                    "model": model,
                    "messages": self.build_vl_page_messages(str(page["image_url"]), page_number),
                    "temperature": 0,
                    "include_reasoning": False,
                    "enable_thinking": False
                }
                response = post_json_once(endpoint, payload, headers, timeout)
                try:
                    content = response.json().get("choices", [{}])[0].get("message", {}).get("content", "")
                    raw_response = content
                except Exception:
                    raw_response = getattr(response, "text", "")
                    raise
                result = normalize_vl_page_result(page_number, content, MAX_HEADING_LEVEL)
                diagnostics.append({
                    "page_number": page_number,
                    "timeout": timeout,
                    "attempts": attempts,
                    "status": "success",
                    "elapsed_seconds": round(time.monotonic() - started_at, 3),
                    "error": "",
                    "raw_response_preview": "",
                    "fallback_action": "",
                    **self.summarize_vl_page_result(result),
                })
                return result
            except Exception as exc:
                last_error = str(exc)
                should_retry = attempt < VL_PAGE_PARSE_ATTEMPTS and is_retryable_request_error(exc)
                fallback_action = "retry" if should_retry else "pending_fallback"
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
                if not should_retry:
                    break

        fallback_text = self.extract_pdf_page_text(pdf_path, page_number)
        fallback_action = "pdf_text_fallback" if fallback_text else "skip_empty_page"
        diagnostics.append({
            "page_number": page_number,
            "timeout": timeout,
            "attempts": attempts,
            "status": "fallback" if fallback_text else "failed",
            "elapsed_seconds": round(time.monotonic() - started_at, 3),
            "error": last_error,
            "raw_response_preview": self.preview_raw_response(raw_response),
            "fallback_action": fallback_action,
        })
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

    def parse_pages_with_vl(
        self,
        pdf_path: str,
        page_numbers: Optional[List[int]] = None,
    ) -> List[Dict[str, object]]:
        """调用远端 VL 解析 PDF 页面结构。

        若 parsed 输入本身已经是 VL 页面结果，则优先直接复用。
        """
        self.validate_runtime_config(require_vl=True)
        if is_vl_page_payload(self.parsed_payload):
            if page_numbers is None:
                return self.parsed_payload  # type: ignore[return-value]
            selected_pages = {
                int(page_number)
                for page_number in page_numbers
                if isinstance(page_number, int) and page_number > 0
            }
            if not selected_pages:
                return []
            return [
                page
                for page in self.parsed_payload  # type: ignore[union-attr]
                if int(page.get("page_number", 0) or 0) in selected_pages
            ]

        endpoint = self.get_config_value("vl", "endpoint")
        headers = self.get_config_value("vl", "headers") or {}
        timeout = self.get_config_int("vl", "timeout") or 120
        max_concurrency = max(1, min(5, self.get_config_int("vl", "max_concurrency") or 3))
        full_pdf_timeout = max(1, self.get_config_int("vl", "full_pdf_timeout") or 1800)
        model = self.get_config_value("vl", "model")
        requested_pages = (
            list(range(1, get_pdf_page_count(pdf_path) + 1))
            if page_numbers is None
            else sorted({
                int(page_number)
                for page_number in page_numbers
                if isinstance(page_number, int) and page_number > 0
            })
        )
        is_full_pdf = page_numbers is None
        started_at = time.monotonic()
        page_results: List[Dict[str, object]] = []
        diagnostics: List[Dict[str, object]] = []
        processed_pages: set[int] = set()

        def parse_rendered_page(
            page: Dict[str, Union[int, str]],
        ) -> Tuple[Dict[str, object], List[Dict[str, object]]]:
            page_diagnostics: List[Dict[str, object]] = []
            result = self.parse_single_vl_page(
                pdf_path, page, endpoint, headers, timeout, model, page_diagnostics,
            )
            return result, page_diagnostics

        for batch_start in range(0, len(requested_pages), max_concurrency):
            if is_full_pdf and time.monotonic() - started_at >= full_pdf_timeout:
                break
            batch_numbers = requested_pages[batch_start:batch_start + max_concurrency]
            batch_started_at = time.monotonic()
            try:
                page_images = render_pdf_pages(pdf_path, page_numbers=batch_numbers)
                batch_results, batch_diagnostics = run_page_batch(
                    page_images,
                    max_concurrency,
                    parse_rendered_page,
                )
                page_results.extend(batch_results)
                diagnostics.extend(batch_diagnostics)
                processed_pages.update(
                    int(item.get("page_number", 0) or 0)
                    for item in batch_results
                )
            except Exception as exc:
                logger.warning(
                    "task-[%s] %s vl batch failed: pages=%s error=%s",
                    self.doc_uuid,
                    self.file_name,
                    batch_numbers,
                    exc,
                )
                for page_number in batch_numbers:
                    fallback_text = self.extract_pdf_page_text(pdf_path, page_number)
                    fallback_action = "pdf_text_fallback" if fallback_text else "skip_empty_page"
                    page_results.append(self.build_vl_fallback_page(page_number, fallback_text))
                    diagnostics.append({
                        "page_number": page_number,
                        "timeout": timeout,
                        "attempts": 0,
                        "status": "fallback" if fallback_text else "failed",
                        "elapsed_seconds": round(time.monotonic() - batch_started_at, 3),
                        "error": str(exc),
                        "raw_response_preview": "",
                        "fallback_action": fallback_action,
                    })
                    processed_pages.add(page_number)

        unprocessed_pages = [page for page in requested_pages if page not in processed_pages]
        budget_elapsed = round(time.monotonic() - started_at, 3)
        for page_number in unprocessed_pages if is_full_pdf else []:
            fallback_text = self.extract_pdf_page_text(pdf_path, page_number)
            fallback_action = "pdf_text_fallback" if fallback_text else "skip_empty_page"
            page_results.append(self.build_vl_fallback_page(page_number, fallback_text))
            diagnostics.append({
                "page_number": page_number,
                "timeout": timeout,
                "attempts": 0,
                "status": "budget_exceeded",
                "elapsed_seconds": budget_elapsed,
                "error": "full PDF VL time budget exceeded",
                "raw_response_preview": "",
                "fallback_action": "full_pdf_budget_exceeded",
                "text_fallback_action": fallback_action,
            })

        if diagnostics:
            diagnostics.sort(key=lambda item: int(item.get("page_number", 0) or 0))
            self.save_json(self.vl_diagnostics_path, diagnostics)
        page_results.sort(key=lambda item: int(item.get("page_number", 0) or 0))
        failed_count = sum(1 for item in diagnostics if item.get("status") in {"failed", "budget_exceeded"})
        fallback_count = sum(1 for item in diagnostics if item.get("status") == "fallback")
        logger.info(
            "task-[%s] %s vl pages finished: total=%s completed=%s fallback=%s failed_or_unprocessed=%s elapsed_seconds=%.3f",
            self.doc_uuid,
            self.file_name,
            len(requested_pages),
            len(requested_pages) - len(unprocessed_pages),
            fallback_count,
            failed_count,
            time.monotonic() - started_at,
        )
        return page_results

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
        if hasattr(self, "candidates_path"):
            self.save_json(self.candidates_path, candidates)
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} vl page candidates={len(candidates)} filtered_body={filtered_count}")
        return candidates

    @staticmethod
    def looks_like_catalog_summary_line(text: str) -> bool:
        value = str(text or "").strip()
        if len(value) < 20:
            return False
        return len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]{1,12}篇[:：]", value)) >= 3

    def extract_sections(self, structured_lines: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, str]]:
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
            page_number = (
                structured_lines[index].get("page_number")
                if structured_lines is not None and index < len(structured_lines)
                else None
            )
            if not line:
                text_splits.append({"text": "", "kind": "body", "page_number": page_number})
                continue

            if kind in {"catalog", "cover_title"} or self.looks_like_catalog_summary_line(line):
                text_splits.append({"text": line, "kind": kind if kind in {"catalog", "cover_title"} else "catalog", "page_number": page_number})
                continue

            matched_known_title, trailing_content = split_known_title_prefix(line, known_titles)
            is_known_title = matched_known_title is not None
            is_title = kind == "title" or is_known_title or (not known_titles and is_title_line(line, prev_line, next_line))

            if is_title:
                if current_title is not None:
                    sections.append({"title": current_title, "content": "\n".join(current_content).strip()})
                current_title = matched_known_title or line
                current_content = []
                text_splits.append({"text": current_title, "kind": "title", "page_number": page_number})
                if trailing_content:
                    current_content.append(trailing_content)
                    text_splits.append({"text": trailing_content, "kind": "body", "page_number": page_number})
            else:
                current_content.append(line)
                text_splits.append({"text": line, "kind": "body", "page_number": page_number})

        if current_title is not None:
            sections.append({"title": current_title, "content": "\n".join(current_content).strip()})

        self.sections = sections
        self.text_splits = text_splits
        return sections

    @staticmethod
    def structured_line_is_title(item: Dict[str, Any], known_titles: set[str]) -> bool:
        """判断结构化行是否应按已确认标题处理。"""
        text = str(item.get("text", "")).strip()
        if not text:
            return False
        kind = str(item.get("kind", "body") or "body")
        if kind == "title":
            return True
        return normalize_title_text(text) in known_titles

    @staticmethod
    def layout_scope_matches(*items: Dict[str, Any]) -> bool:
        """判断若干结构化行是否处于同一 PDF/JSONL 版面范围。"""
        if not items:
            return False
        first_page = items[0].get("page_number")
        first_logical = items[0].get("logical_page")
        if first_page in {None, 0, ""}:
            return False
        return all(item.get("page_number") == first_page and item.get("logical_page") == first_logical for item in items[1:])

    @staticmethod
    def title_body_affinity(title: str, body: str) -> int:
        """用轻量词面重合判断正文更像属于哪个标题。"""
        title_norm = normalize_title_text(title)
        body_norm = normalize_title_text(body)
        if not title_norm or not body_norm:
            return 0
        terms = set(re.findall(r"[A-Za-z]{2,}", title_norm))
        for chunk in re.findall(r"[\u4e00-\u9fff]{2,}", title_norm):
            if len(chunk) <= 6:
                terms.add(chunk)
            for idx in range(max(0, len(chunk) - 1)):
                term = chunk[idx:idx + 2]
                if term not in {"管理", "发展", "工作", "本行", "报告"}:
                    terms.add(term)
        return sum(1 for term in terms if term and term in body_norm)

    def repair_consecutive_title_body_order(
        self,
        structured_lines: List[Dict[str, Any]],
        titles: List[Dict[str, Union[str, int]]],
    ) -> List[Dict[str, Any]]:
        """修复少量 JSONL/PDF 版面中“标题A、标题B、正文A”的错挂顺序。"""
        if len(structured_lines) < 3:
            return structured_lines
        known_titles = {
            normalize_title_text(str(item.get("title", "")).strip())
            for item in titles
            if str(item.get("title", "")).strip()
        }
        if not known_titles:
            return structured_lines

        repaired: List[Dict[str, Any]] = []
        moved_count = 0
        index = 0
        total = len(structured_lines)
        while index < total:
            current = structured_lines[index]
            next_item = structured_lines[index + 1] if index + 1 < total else None
            first_body = structured_lines[index + 2] if index + 2 < total else None
            if (
                next_item
                and first_body
                and self.structured_line_is_title(current, known_titles)
                and self.structured_line_is_title(next_item, known_titles)
                and not self.structured_line_is_title(first_body, known_titles)
                and self.layout_scope_matches(current, next_item, first_body)
            ):
                current_title = str(current.get("text", "")).strip()
                next_title = str(next_item.get("text", "")).strip()
                current_affinity = self.title_body_affinity(current_title, str(first_body.get("text", "")))
                next_affinity = self.title_body_affinity(next_title, str(first_body.get("text", "")))
                if current_affinity > next_affinity:
                    body_run: List[Dict[str, Any]] = []
                    cursor = index + 2
                    while cursor < total:
                        item = structured_lines[cursor]
                        if self.structured_line_is_title(item, known_titles) or not self.layout_scope_matches(current, item):
                            break
                        body_text = str(item.get("text", ""))
                        if self.title_body_affinity(current_title, body_text) < self.title_body_affinity(next_title, body_text):
                            break
                        body_run.append(item)
                        cursor += 1
                    if body_run:
                        repaired.append(current)
                        repaired.extend(body_run)
                        repaired.append(next_item)
                        moved_count += 1
                        index = cursor
                        continue
            repaired.append(current)
            index += 1

        if moved_count:
            logger.info(
                "task-[%s] %s repaired consecutive layout title/body order: moved=%s",
                self.doc_uuid,
                self.file_name,
                moved_count,
            )
        return repaired

    def build_candidate_context(self, texts: List[str], index: int) -> Tuple[str, str]:
        """为候选标题构造前后文窗口。"""
        before = [value for value in texts[max(0, index - 2):index] if value.strip()]
        after = [value for value in texts[index + 1:index + 4] if value.strip()]
        return "\n".join(before[-2:]), "\n".join(after[:3])

    def extract_title_candidates_from_text(
        self,
        structured_lines: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Union[str, int, None]]]:
        """从纯文本里直接抽取标题候选。"""
        self.ensure_parsed_text()
        if structured_lines is None:
            line_items = [{"text": line.strip(), "kind": "body", "visual_heading_score": 0.0} for line in self.parsed_file_str.splitlines()]
        else:
            line_items = [
                {
                    "text": str(item.get("text", "")).strip(),
                    "kind": str(item.get("kind", "body") or "body"),
                    "visual_heading_score": float(item.get("visual_heading_score", 0) or 0),
                    "font_size_max": float(item.get("font_size_max", 0) or 0),
                    "font_name_main": str(item.get("font_name_main", "") or ""),
                    "bold_signal": bool(item.get("bold_signal")),
                    "page_number": item.get("page_number"),
                    "logical_page": item.get("logical_page"),
                    "zone_id": item.get("zone_id"),
                    "local_column_id": item.get("local_column_id"),
                    "x0": item.get("x0"),
                    "x1": item.get("x1"),
                    "y0": item.get("y0"),
                    "y1": item.get("y1"),
                    "sort_index": item.get("sort_index"),
                    "jsonl_type": str(item.get("jsonl_type", "") or ""),
                    "jsonl_level": item.get("jsonl_level", 0),
                }
                for item in structured_lines
            ]
        lines = [item["text"] for item in line_items]
        has_primary_markers = any(re.match(r"^[一二三四五六七八九十百]+[、\.]", line) for line in lines if line)
        candidates = []
        filtered_count = 0
        skipped_catalog_count = 0
        visual_candidate_count = 0
        for index, line in enumerate(lines):
            if not line:
                continue
            line_kind = str(line_items[index].get("kind", "body") or "body")
            if line_kind in {"catalog", "cover_title"}:
                skipped_catalog_count += 1
                continue
            prev_line = lines[index - 1] if index > 0 else ""
            next_line = lines[index + 1] if index + 1 < len(lines) else ""
            rule_level = infer_title_level(line, prefer_nested_numeric=has_primary_markers)
            visual_score = float(line_items[index].get("visual_heading_score", 0) or 0)
            jsonl_type = str(line_items[index].get("jsonl_type", "") or "")
            try:
                jsonl_level = int(line_items[index].get("jsonl_level", 0) or 0)
            except (TypeError, ValueError):
                jsonl_level = 0
            is_weak_visual_heading = line_kind == "weak_visual_heading"
            is_semantic_heading = line_kind == "semantic_heading"
            is_visual_heading = visual_score >= PDF_VISUAL_HEADING_SCORE_THRESHOLD or is_weak_visual_heading or is_semantic_heading
            if is_likely_body_sentence(line) and rule_level <= 0 and not is_visual_heading:
                filtered_count += 1
                continue
            if rule_level <= 0 and not (is_title_line(line, prev_line, next_line) or is_visual_heading):
                continue
            context_before, context_after = self.build_candidate_context(lines, index)
            candidate_level = rule_level
            if is_semantic_heading:
                source_type = "pdf_layout_semantic_heading"
            elif is_weak_visual_heading:
                source_type = "pdf_layout_weak_visual"
            elif is_visual_heading:
                source_type = "pdf_layout_visual"
            else:
                source_type = "text"
            if source_type == "pdf_layout_visual":
                visual_candidate_count += 1
            candidates.append({
                "title": line,
                "rule_level": candidate_level,
                "context_before": context_before,
                "context_after": context_after,
                "source_type": source_type,
                "page_number": line_items[index].get("page_number"),
                "bbox": None,
                "visual_heading_score": round(visual_score, 3),
                "font_size_max": line_items[index].get("font_size_max"),
                "font_name_main": line_items[index].get("font_name_main", ""),
                "bold_signal": line_items[index].get("bold_signal"),
                "jsonl_type": jsonl_type,
                "jsonl_level": jsonl_level,
                "logical_page": line_items[index].get("logical_page"),
                "zone_id": line_items[index].get("zone_id"),
                "local_column_id": line_items[index].get("local_column_id"),
                "sort_index": line_items[index].get("sort_index"),
            })
        self.candidates = candidates
        self.save_json(self.candidates_path, candidates)
        logger.info(
            f"task-[{self.doc_uuid}] {self.file_name} text candidates={len(candidates)} "
            f"filtered_body={filtered_count} skipped_catalog={skipped_catalog_count} "
            f"visual_candidates={visual_candidate_count}"
        )
        return candidates

    def parse_native_docx_candidates(self, docx_path: str) -> List[Dict[str, Union[str, int, float, None]]]:
        """从无层级 docx 原生段落中抽取标题候选。"""
        paragraphs = docx_pipeline.extract_docx_paragraphs(docx_path)
        candidates = docx_pipeline.build_native_title_candidates(paragraphs)
        filtered_count = len(paragraphs) - len(candidates)
        self.candidates = candidates
        self.save_json(self.candidates_path, candidates)
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} native docx candidates={len(candidates)} filtered_body={filtered_count}")
        return candidates

    def run_native_docx_strategy(self) -> bool:
        """使用 DOCX 原生段落重构，并以平台 JSONL heading 增强标题候选。"""
        paragraphs = getattr(self, "docx_paragraphs", None) or docx_pipeline.extract_docx_paragraphs(self.working_docx_path)
        self.docx_paragraphs = paragraphs
        if not getattr(self, "document_title", ""):
            self.set_document_title(docx_pipeline.extract_document_title(paragraphs), "docx_opening_title")
        structured_lines = docx_pipeline.build_docx_structured_lines(paragraphs)
        native_candidates = docx_pipeline.build_native_title_candidates(paragraphs)
        jsonl_candidates = (
            build_title_candidates_from_jsonl(self.parsed_payload)
            if is_jsonl_element_list(self.parsed_payload)
            else []
        )
        candidates, merge_stats = docx_pipeline.merge_jsonl_heading_candidates(
            paragraphs,
            native_candidates,
            jsonl_candidates,
        )

        self.parsed_file_str = "\n".join(item["text"] for item in structured_lines)
        self.layout_structured_lines = structured_lines
        self.candidates = candidates
        self.save_json(self.candidates_path, candidates)
        logger.info(
            "task-[%s] %s native docx merge: paragraphs=%s native_candidates=%s "
            "jsonl_headings=%s candidates=%s matched=%s added=%s merged=%s "
            "unmatched=%s ambiguous=%s",
            self.doc_uuid,
            self.file_name,
            len(paragraphs),
            len(native_candidates),
            len(jsonl_candidates),
            len(candidates),
            merge_stats["matched"],
            merge_stats["added"],
            merge_stats["merged"],
            merge_stats["unmatched"],
            merge_stats["ambiguous"],
        )
        if candidates:
            return self.run_text_or_candidate_strategy(candidates, structured_lines=structured_lines)

        self.quality_manual_check_reason = "未识别到可信章节标题"
        self.useful_llm_response = []
        self.annotate_result = [
            {"content": item["text"], "level": "para"}
            for item in structured_lines
        ]
        self.save_json(self.useful_response_path, self.useful_llm_response)
        logger.warning(
            "task-[%s] %s no trusted docx headings, preserving native paragraphs",
            self.doc_uuid,
            self.file_name,
        )
        return self.finalize_output()

    @staticmethod
    def is_strong_title_candidate(title: str) -> bool:
        """返回候选对象是否带有明确的结构化标题标记。"""
        return title_pipeline.is_strong_title_candidate(title)

    @staticmethod
    def is_jsonl_heading_candidate(candidate: Dict[str, Any]) -> bool:
        """判断候选是否来自 JSONL heading 元素。"""
        return title_pipeline.is_jsonl_heading_candidate(candidate)

    @staticmethod
    def is_strong_jsonl_heading_candidate(candidate: Dict[str, Any]) -> bool:
        """判断候选是否是版面信号明确的 JSONL 标题。"""
        return title_pipeline.is_strong_jsonl_heading_candidate(candidate)

    @staticmethod
    def is_metric_or_table_like_heading(candidate: Dict[str, Any]) -> bool:
        """过滤指标值、金额、日期等表格型短文本。"""
        return title_pipeline.is_metric_or_table_like_heading(candidate)

    @staticmethod
    def is_reserved_jsonl_main_candidate(candidate: Dict[str, Any]) -> bool:
        """判断 JSONL heading 是否应保底进入 LLM 候选窗口。"""
        return title_pipeline.is_reserved_jsonl_main_candidate(candidate)

    @staticmethod
    def title_candidate_score(candidate: Dict[str, Union[str, int, None]], index: int) -> int:
        """给标题候选打分，用于决定哪些候选优先送给 LLM。"""
        return title_pipeline.title_candidate_score(candidate, index)

    @staticmethod
    def truncate_llm_context(value: object, limit: int = LLM_CONTEXT_LIMIT) -> str:
        """控制候选上下文长度，避免 prompt 过大影响层级判断。"""
        return title_pipeline.truncate_llm_context(value, limit)

    @staticmethod
    def refine_candidate_level_hint(candidate: Dict[str, Union[str, int, None]]) -> int:
        """基于版面信号给 LLM 一个参考层级，不覆盖规则初判。"""
        return title_pipeline.refine_candidate_level_hint(candidate)

    @staticmethod
    def is_scope_strong_visual(candidate: Dict[str, Any]) -> bool:
        """判断候选是否有足够强的 JSONL/PDF 版面标题信号。"""
        return title_pipeline.is_scope_strong_visual(candidate)

    @staticmethod
    def is_parallel_topic_title(candidate: Dict[str, Any]) -> bool:
        """判断候选是否像 A,B 形式的并列专题标题。"""
        return title_pipeline.is_parallel_topic_title(candidate)

    @staticmethod
    def safe_int(value: object, fallback: int = 0) -> int:
        """安全转换整数，用于读取版面排序字段。"""
        return title_pipeline.safe_int(value, fallback)

    def apply_section_scope_hints(
        self,
        candidates: List[Dict[str, Union[str, int, None]]],
    ) -> List[Dict[str, Union[str, int, None]]]:
        """给 LLM 候选增加版面作用域提示，不直接改最终层级。"""
        return title_pipeline.apply_section_scope_hints(candidates, self.doc_uuid, self.file_name)

    def prepare_llm_candidates(
        self,
        candidates: List[Dict[str, Union[str, int, None]]],
    ) -> List[Dict[str, Union[str, int, None]]]:
        """在进行层级推理前，对存在干扰信息的候选列表执行去重、排序与数量上限限制处理。"""
        return title_pipeline.prepare_llm_candidates(candidates, self.doc_uuid, self.file_name)

    def build_llm_messages(self, candidates: List[Dict[str, Union[str, int, None]]]) -> List[Dict]:
        """把统一候选结构转成远端 LLM 的 messages。"""
        serialized = []
        for index, candidate in enumerate(candidates, 1):
            serialized.append({
                "idx": index,
                "title": candidate["title"],
                "rule_level": candidate.get("rule_level", 0),
                "layout_level_hint": candidate.get("layout_level_hint", 0),
                "section_scope_hint": candidate.get("section_scope_hint", ""),
                "context_before": self.truncate_llm_context(candidate.get("context_before", "")),
                "context_after": self.truncate_llm_context(candidate.get("context_after", "")),
                "source_type": candidate.get("source_type", ""),
                "font_size_max": candidate.get("font_size_max", 0),
                "font_name_main": candidate.get("font_name_main", ""),
                "visual_heading_score": candidate.get("visual_heading_score", 0),
                "bold_signal": bool(candidate.get("bold_signal", False)),
                "jsonl_type": candidate.get("jsonl_type", ""),
                "page_number": candidate.get("page_number"),
                "logical_page": candidate.get("logical_page"),
                "zone_id": candidate.get("zone_id"),
                "local_column_id": candidate.get("local_column_id"),
            })
        candidates_json = json.dumps(serialized, ensure_ascii=False, indent=2)
        prompt, prompt_source = self.get_prompt_text("llm", candidates_json=candidates_json)
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} using {prompt_source}")
        return [
            {"role": "system", "content": '''你是一个专业的文档结构分析专家。具有卓越的文档篇章层级分析能力。
             能通过可能是标题的内容及其上下文信息，判断一个候选标题是否为真的标题，并判断出标题的层级。
             你的任务是对输入的文本列表进行严格的标题层级判定，并能准确的区分真正的标题与仅看起来是标题的正文内容。'''},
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
        timeout = self.get_config_int("llm", "timeout") or 180
        payload = {
            "model": self.get_config_value("llm", "model"),
            "messages": self.build_llm_messages(candidates),
            "temperature": 0,
            "enable_thinking": False,
            "include_reasoning": False
            # "chat_template_kwargs": {"enable_thinking": False}
        }
        try:
            response = post_json_with_retry(endpoint, payload, headers, timeout)
            content = response.json().get("choices", [{}])[0].get("message", {}).get("content", "")
            self.llm_response = content
        except Exception as exc:
            response = getattr(exc, "response", None)
            response_preview = ""
            if response is not None:
                response_preview = str(getattr(response, "text", "") or "")[:1000]
            logger.warning(
                "task-[%s] %s llm request failed: candidates=%s error=%s response_preview=%s",
                self.doc_uuid,
                self.file_name,
                len(candidates),
                exc,
                response_preview,
            )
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

        # 用 candidate 列表建立 title -> candidate 的映射，回填 VL 来源信息
        candidate_lookup: Dict[str, Dict[str, Any]] = {}
        vl_candidate_count = 0
        for candidate in candidates:
            normalized_title = normalize_title_text(str(candidate.get("title", "") or ""))
            source_type = str(candidate.get("source_type", "") or "")
            if source_type == "vl_page":
                vl_candidate_count += 1
            if normalized_title and normalized_title not in candidate_lookup:
                candidate_lookup[normalized_title] = candidate

        logger.info(
            "task-[%s] %s normalize_llm_response: total_candidates=%s vl_candidates=%s llm_returned=%s",
            self.doc_uuid,
            self.file_name,
            len(candidates),
            vl_candidate_count,
            len(parsed),
        )

        normalized = []
        vl_matched = 0
        for item in parsed:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title", "")).strip()
            try:
                level = int(item.get("level", 0))
            except (TypeError, ValueError):
                level = 0
            if title and 1 <= level <= MAX_HEADING_LEVEL:
                entry: Dict[str, Union[str, int]] = {"title": title, "level": level}
                source_candidate = candidate_lookup.get(normalize_title_text(title))
                if source_candidate and str(source_candidate.get("source_type", "") or "") == "vl_page":
                    page_number = source_candidate.get("page_number")
                    if page_number is not None:
                        entry["source_type"] = "vl_page"
                        entry["page_number"] = page_number
                        vl_matched += 1
                normalized.append(entry)
        logger.info(
            "task-[%s] %s normalize_llm_response: normalized=%s vl_matched=%s",
            self.doc_uuid,
            self.file_name,
            len(normalized),
            vl_matched,
        )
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

    @staticmethod
    def visual_font_group_key(font_size: object, font_name: object = "") -> Optional[Tuple[float, str]]:
        """把 PDF 视觉标题字号归入稳定分组。"""
        return title_pipeline.visual_font_group_key(font_size, font_name)

    def normalize_visual_heading_levels(
        self,
        titles: List[Dict[str, Union[str, int]]],
        candidates: List[Dict[str, Any]],
    ) -> List[Dict[str, Union[str, int]]]:
        """对同视觉样式的 PDF layout 标题做层级一致性修正。"""
        return title_pipeline.normalize_visual_heading_levels(titles, candidates, self.doc_uuid, self.file_name)

    def constrain_local_heading_levels(
        self,
        titles: List[Dict[str, Union[str, int]]],
        candidates: List[Dict[str, Any]],
    ) -> List[Dict[str, Union[str, int]]]:
        """约束局部标题误升，并保护明确编号的正文一级标题。"""
        return title_pipeline.constrain_local_heading_levels(titles, candidates, self.doc_uuid, self.file_name)

    @staticmethod
    def is_preservable_weak_visual_candidate(candidate: Dict[str, Any]) -> bool:
        """判断弱视觉标题候选是否可在 LLM 丢弃后保守补回。"""
        return title_pipeline.is_preservable_weak_visual_candidate(candidate)

    @staticmethod
    def default_preserved_visual_level(candidate: Dict[str, Any]) -> int:
        """给被模型漏掉的 PDF 视觉标题一个保守默认层级。"""
        return title_pipeline.default_preserved_visual_level(candidate)

    def preserve_weak_visual_titles(
        self,
        titles: List[Dict[str, Union[str, int]]],
        candidates: List[Dict[str, Any]],
    ) -> List[Dict[str, Union[str, int]]]:
        """把被 LLM 丢掉但版式明确的弱视觉短标题补回。"""
        return title_pipeline.preserve_weak_visual_titles(titles, candidates, self.doc_uuid, self.file_name)

    def title_line_index(
        self,
        structured_lines: List[Dict[str, Any]],
        title: str,
        start: int = 0,
    ) -> int:
        """查找标题在结构化行中的位置。"""
        target = normalize_title_text(title)
        if not target:
            return -1
        for index in range(max(0, start), len(structured_lines)):
            text = normalize_title_text(str(structured_lines[index].get("text", "")))
            if text == target:
                return index
        return -1

    def has_body_between_title_lines(
        self,
        structured_lines: List[Dict[str, Any]],
        start: int,
        end: int,
        known_titles: set,
    ) -> bool:
        """判断两个标题行之间是否已有正文。"""
        if start < 0 or end <= start:
            return False
        for item in structured_lines[start + 1:end]:
            text = str(item.get("text", "")).strip()
            if not text:
                continue
            if str(item.get("kind", "")) in {"catalog", "cover_title"}:
                continue
            if self.structured_line_is_title(item, known_titles):
                continue
            return True
        return False

    @staticmethod
    def is_layout_heading_candidate(candidate: Optional[Dict[str, Any]]) -> bool:
        """判断候选是否来自 PDF/JSONL 版面标题。"""
        return title_pipeline.is_layout_heading_candidate(candidate)

    def repair_layout_heading_levels(
        self,
        titles: List[Dict[str, Union[str, int]]],
        candidates: List[Dict[str, Any]],
        structured_lines: Optional[List[Dict[str, Any]]],
    ) -> List[Dict[str, Union[str, int]]]:
        """基于版面流修复连续标题导致的层级错挂。"""
        if not titles or not candidates or not structured_lines:
            return titles
        candidates_by_title: Dict[str, Dict[str, Any]] = {}
        for candidate in candidates:
            normalized = normalize_title_text(str(candidate.get("title", "")))
            if normalized and normalized not in candidates_by_title:
                candidates_by_title[normalized] = candidate

        known_titles = {
            normalize_title_text(str(item.get("title", "")))
            for item in titles
            if str(item.get("title", "")).strip()
        }
        repaired = [dict(item) for item in titles]
        title_lines: List[int] = []
        title_candidates: List[Optional[Dict[str, Any]]] = []
        search_from = 0
        for item in repaired:
            title = str(item.get("title", "")).strip()
            line_index = self.title_line_index(structured_lines, title, search_from)
            title_lines.append(line_index)
            if line_index >= 0:
                search_from = line_index + 1
            title_candidates.append(candidates_by_title.get(normalize_title_text(title)))

        nested_count = 0
        for index in range(len(repaired) - 1):
            current_candidate = title_candidates[index]
            next_candidate = title_candidates[index + 1]
            if not (
                self.is_layout_heading_candidate(current_candidate)
                and self.is_layout_heading_candidate(next_candidate)
            ):
                continue
            current_line = title_lines[index]
            next_line = title_lines[index + 1]
            if current_line < 0 or next_line < 0:
                continue
            if self.has_body_between_title_lines(structured_lines, current_line, next_line, known_titles):
                continue

            try:
                current_level = int(repaired[index].get("level", 1))
            except (TypeError, ValueError):
                current_level = 1
            try:
                next_level = int(repaired[index + 1].get("level", 1))
            except (TypeError, ValueError):
                next_level = 1
            current_level = max(1, min(current_level, MAX_HEADING_LEVEL))
            next_level = max(1, min(next_level, MAX_HEADING_LEVEL))

            if next_level > current_level and next_level <= current_level + 1:
                continue
            if not self.layout_scope_matches(structured_lines[current_line], structured_lines[next_line]):
                continue

            try:
                current_score = float(current_candidate.get("visual_heading_score", 0) or 0)
            except (TypeError, ValueError):
                current_score = 0
            try:
                next_score = float(next_candidate.get("visual_heading_score", 0) or 0)
            except (TypeError, ValueError):
                next_score = 0

            current_is_clear_parent = (
                current_score >= PDF_VISUAL_LEVEL_NORMALIZE_SCORE_THRESHOLD
                and current_level < MAX_HEADING_LEVEL
                and (
                    next_score < current_score
                    or str(next_candidate.get("source_type", "")) in {
                        "pdf_layout_weak_visual",
                        "pdf_layout_semantic_heading",
                    }
                )
            )
            if current_is_clear_parent and next_level <= current_level:
                repaired[index + 1]["level"] = current_level + 1
                nested_count += 1

        if nested_count:
            logger.info(
                "task-[%s] %s repaired layout heading levels: nested=%s",
                self.doc_uuid,
                self.file_name,
                nested_count,
            )
        return repaired

    def insert_confirmed_vl_title_lines(
        self,
        structured_lines: List[Dict[str, Any]],
        titles: List[Dict[str, Union[str, int]]],
        candidates: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """把 OCR/PDF 结构行缺失但已确认的 VL 结构性标题插回原页。"""
        if not structured_lines or not titles or not candidates:
            return structured_lines

        confirmed_titles = {
            normalize_title_text(str(item.get("title", "") or ""))
            for item in titles
            if str(item.get("title", "") or "").strip()
        }
        existing_titles = {
            normalize_title_text(str(item.get("text", "") or ""))
            for item in structured_lines
            if str(item.get("text", "") or "").strip()
        }
        if not confirmed_titles:
            return structured_lines

        output = [dict(item) for item in structured_lines]
        inserted = 0
        pending_subtitle_page: Optional[int] = None
        pending_subtitle_insert_after: Optional[str] = None
        inserted_subtitle_pages: set[int] = set()
        for candidate in candidates:
            title = str(candidate.get("title", "") or "").strip()
            normalized = normalize_title_text(title)
            if not normalized or normalized not in confirmed_titles or normalized in existing_titles:
                continue
            if str(candidate.get("source_type", "") or "") != "vl_page":
                continue
            try:
                page_number = int(candidate.get("page_number") or 0)
            except (TypeError, ValueError):
                page_number = 0
            if page_number <= 0:
                continue

            is_structural_vl_title = title_pipeline.is_structural_vl_heading_candidate(candidate)
            is_vl_subtitle = (
                not is_structural_vl_title
                and page_number == pending_subtitle_page
                and pending_subtitle_insert_after
                and page_number not in inserted_subtitle_pages
                and title_pipeline.is_reserved_vl_page_candidate(candidate)
            )
            if not is_structural_vl_title and not is_vl_subtitle:
                continue

            if is_vl_subtitle:
                insert_at = self.vl_subtitle_insert_position(output, pending_subtitle_insert_after)
            else:
                insert_at = self.vl_title_insert_position(output, candidate, page_number)
            if insert_at is None:
                continue
            line = {
                "text": title,
                "kind": "title",
                "page_number": page_number,
                "source_type": "vl_page",
            }
            if candidate.get("sort_index") is not None:
                line["sort_index"] = candidate.get("sort_index")
            output.insert(insert_at, line)
            existing_titles.add(normalized)
            inserted += 1
            if is_structural_vl_title:
                pending_subtitle_page = page_number
                pending_subtitle_insert_after = normalized
            elif is_vl_subtitle:
                inserted_subtitle_pages.add(page_number)

        if inserted:
            logger.info(
                "task-[%s] %s inserted confirmed vl title lines: count=%s",
                self.doc_uuid,
                self.file_name,
                inserted,
            )
        return output

    @staticmethod
    def vl_subtitle_insert_position(
        structured_lines: List[Dict[str, Any]],
        previous_title: str,
    ) -> Optional[int]:
        """将 VL 副标题插到对应结构性标题之后。"""
        for index, item in enumerate(structured_lines):
            normalized = normalize_title_text(str(item.get("text", "") or ""))
            if normalized == previous_title:
                return index + 1
        return None

    @staticmethod
    def vl_title_insert_position(
        structured_lines: List[Dict[str, Any]],
        candidate: Dict[str, Any],
        page_number: int,
    ) -> Optional[int]:
        """为 VL 标题在原页寻找稳定插入位置。"""
        same_page_indexes = [
            index
            for index, item in enumerate(structured_lines)
            if item.get("page_number") == page_number
        ]
        if not same_page_indexes:
            return None
        if title_pipeline.is_structural_vl_heading_candidate(candidate):
            return same_page_indexes[0]
        try:
            candidate_sort = float(candidate.get("sort_index"))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            candidate_sort = None

        if candidate_sort is not None:
            for index in same_page_indexes:
                try:
                    line_sort = float(structured_lines[index].get("sort_index"))  # type: ignore[arg-type]
                except (TypeError, ValueError):
                    continue
                if line_sort > candidate_sort:
                    return index
        return same_page_indexes[0]

    @staticmethod
    def reorder_titles_by_structured_lines(
        titles: List[Dict[str, Union[str, int]]],
        structured_lines: List[Dict[str, Any]],
    ) -> List[Dict[str, Union[str, int]]]:
        """让已确认标题顺序尽量贴合结构化正文中的真实顺序。"""
        if not titles or not structured_lines:
            return titles
        line_index_by_title: Dict[str, int] = {}
        for index, item in enumerate(structured_lines):
            if str(item.get("kind", "") or "") in {"catalog", "cover_title"}:
                continue
            normalized = normalize_title_text(str(item.get("text", "") or ""))
            if normalized and normalized not in line_index_by_title:
                line_index_by_title[normalized] = index

        def sort_key(item_with_index: Tuple[int, Dict[str, Union[str, int]]]) -> Tuple[int, int]:
            original_index, item = item_with_index
            normalized = normalize_title_text(str(item.get("title", "") or ""))
            line_index = line_index_by_title.get(normalized)
            if line_index is None:
                return len(structured_lines) + original_index, original_index
            return line_index, original_index

        return [item for _, item in sorted(enumerate(titles), key=sort_key)]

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
            entry: Dict[str, Union[str, int]] = {"title": title, "level": level}
            # 保留 VL 来源信息，供 inject_unmatched_vl_structural_titles 使用
            if str(item.get("source_type", "") or "") == "vl_page":
                entry["source_type"] = "vl_page"
                page_number = item.get("page_number")
                if page_number is not None:
                    entry["page_number"] = page_number
            deduped.append(entry)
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
        return outline_tree

    def insert_document_title_record(self) -> None:
        """在最终结构最前面写入文章总标题，避免参与章节层级重编号。"""
        title = str(getattr(self, "document_title", "") or "").strip()
        if not title:
            return
        if not self.annotate_result:
            self.annotate_result = [{"content": title, "level": "title"}]
            return

        first = self.annotate_result[0]
        first_content = str(first.get("content", "")).strip()
        if str(first.get("level")) == "title":
            return
        if first_content and normalize_title_text(first_content) == normalize_title_text(title):
            first["level"] = "title"
            first["content"] = title
            return
        self.annotate_result.insert(0, {"content": title, "level": "title"})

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

            if split_kind in {"title", "body"} and title_index < len(titles):
                search_end = len(titles) if split_kind == "title" else min(len(titles), title_index + 3)
                matched_index = next(
                    (
                        index
                        for index in range(title_index, search_end)
                        if titles_match(str(titles[index]["title"]), current_text)
                    ),
                    None,
                )
                if matched_index is not None:
                    self.annotate_result.append({"content": titles[matched_index]["title"], "level": titles[matched_index]["level"]})
                    title_index = matched_index + 1
                    matched_count += 1
                    continue

            self.annotate_result.append({"content": current_text, "level": "para"})

        unmatched_count = len(titles) - matched_count
        logger.info(
            f"task-[{self.doc_uuid}] {self.file_name} matched_titles={matched_count} unmatched_titles={unmatched_count}"
        )
        for idx, item in enumerate(titles):
            logger.debug(
                "task-[%s] %s match_and_rename titles[%s]: title='%s' level=%s source_type=%s page_number=%s",
                self.doc_uuid,
                self.file_name,
                idx,
                str(item.get("title", "")),
                item.get("level"),
                str(item.get("source_type", "") or "none"),
                str(item.get("page_number", "") or "none"),
            )

        self.inject_unmatched_vl_structural_titles(titles)

    def inject_unmatched_vl_structural_titles(
        self,
        titles: List[Dict[str, Union[str, int]]],
    ) -> None:
        """把 OCR/text_splits 未匹配到的 VL 结构性标题按 page_number 注入 annotate_result。

        VL 从图片中识别出的"篇/章/专题"等结构性标题，可能 OCR 完全没抓到。
        这些标题在 LLM 确认后仍因 text_splits 中无对应文本而匹配失败。
        这里按 page_number 就近插入到该页内容的开头位置。
        """
        if not self.useful_llm_response or not self.text_splits:
            logger.debug(
                "task-[%s] %s inject_unmatched_vl: skipped, useful_llm_response=%s text_splits=%s",
                self.doc_uuid,
                self.file_name,
                bool(self.useful_llm_response),
                bool(self.text_splits),
            )
            return
        matched_titles_in_result = {
            normalize_title_text(str(item.get("content", "")))
            for item in self.annotate_result
        }
        vl_titles: List[Dict[str, Any]] = []
        for item in self.useful_llm_response:
            title = str(item.get("title", "")).strip()
            if not title:
                continue
            normalized_title = normalize_title_text(title)
            if normalized_title in matched_titles_in_result:
                logger.debug(
                    "task-[%s] %s inject_unmatched_vl: title '%s' already matched in annotate_result",
                    self.doc_uuid,
                    self.file_name,
                    title,
                )
                continue
            source_type = str(item.get("source_type", "") or "")
            if source_type != "vl_page":
                continue
            page_number = item.get("page_number")
            if not title_pipeline.is_structural_vl_heading_candidate(item):
                logger.debug(
                    "task-[%s] %s inject_unmatched_vl: vl title '%s' page=%s not structural heading",
                    self.doc_uuid,
                    self.file_name,
                    title,
                    page_number,
                )
                continue
            vl_titles.append(item)

        logger.info(
            "task-[%s] %s inject_unmatched_vl: useful_llm_response=%s matched_in_result=%s vl_titles=%s",
            self.doc_uuid,
            self.file_name,
            len(self.useful_llm_response),
            len(matched_titles_in_result),
            len(vl_titles),
        )
        if not vl_titles:
            return

        # 从 text_splits 中收集各 page 的 title split 的 index，用于确定插入位置
        page_title_positions: Dict[int, int] = {}
        first_body_by_page: Dict[int, int] = {}
        for index, split_item in enumerate(self.text_splits):
            page_number = split_item.get("page_number") if isinstance(split_item, dict) else None
            if page_number is None or not isinstance(page_number, int):
                continue
            kind = str(split_item.get("kind", "") or "")
            if kind == "title" and page_number not in page_title_positions:
                page_title_positions[page_number] = index
            if page_number not in first_body_by_page:
                first_body_by_page[page_number] = index

        injected = 0
        for vl_item in vl_titles:
            title = str(vl_item.get("title", "")).strip()
            level = vl_item.get("level", 2)
            page_number = vl_item.get("page_number")
            if not isinstance(page_number, int) or page_number <= 0:
                continue

            # 找最近的插入位置：该页的第一个 title split 或第一个 body split
            insert_position = page_title_positions.get(page_number) or first_body_by_page.get(page_number)
            if insert_position is None:
                # 该页在 text_splits 中没有任何内容，跳过
                continue

            # 在 annotate_result 中找对应的插入位置
            # insert_position 是 text_splits 中的 index，annotate_result 的 items 顺序与 text_splits 一致
            annotate_index = next(
                (i for i, item in enumerate(self.annotate_result)
                 if normalize_title_text(str(item.get("content", ""))) == normalize_title_text(
                     str(self.text_splits[insert_position].get("text", ""))
                 )),
                None,
            )
            if annotate_index is not None:
                self.annotate_result.insert(annotate_index, {"content": title, "level": int(level)})
                injected += 1

        if injected > 0:
            logger.info(
                "task-[%s] %s injected unmatched vl structural titles: count=%s",
                self.doc_uuid,
                self.file_name,
                injected,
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
                    # 使用完整数字路径，方便下游切片器识别多级章节边界。
                    number_parts = [str(rank_recorder[index]) for index in range(level) if rank_recorder[index] > 0]
                    content = ".".join(number_parts) + " " + content
            record["content"] = content
            output_json.append(record)
        self.annotate_result = output_json
        return output_json

    def finalize_output(self) -> bool:
        """统一写出中间 JSON 和最终 docx。"""
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} writing output artifacts")
        self.insert_document_title_record()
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
            catalog_aware_lines = self.build_catalog_aware_lines(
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

    def run_text_or_candidate_strategy(
        self,
        candidates: List[Dict[str, Union[str, int, None]]],
        structured_lines: Optional[List[Dict[str, Any]]] = None,
    ) -> bool:
        """fallback 主链：候选 -> 判级 -> 目录树 -> 正文重构。"""
        if not candidates:
            logger.warning(f"task-[{self.doc_uuid}] {self.file_name} no title candidates found")
            return False
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} candidate strategy start: candidates={len(candidates)}")
        hierarchy_candidates = self.prepare_llm_candidates(candidates)
        titles = self.request_title_hierarchy_llm(hierarchy_candidates) or self.apply_rule_fallback_levels(hierarchy_candidates)
        titles = self.preserve_weak_visual_titles(titles, hierarchy_candidates)
        titles = self.normalize_visual_heading_levels(titles, hierarchy_candidates)
        titles = self.constrain_local_heading_levels(titles, hierarchy_candidates)
        if structured_lines is None:
            catalog_aware_lines = self.build_catalog_aware_lines(
                [str(item.get("title", "")).strip() for item in titles],
            )
        else:
            catalog_aware_lines = self.repair_consecutive_title_body_order(structured_lines, titles)
            titles = self.repair_layout_heading_levels(titles, hierarchy_candidates, catalog_aware_lines)
            line_count_before_vl_insert = len(catalog_aware_lines)
            catalog_aware_lines = self.insert_confirmed_vl_title_lines(
                catalog_aware_lines,
                titles,
                hierarchy_candidates,
            )
            if len(catalog_aware_lines) != line_count_before_vl_insert:
                titles = self.reorder_titles_by_structured_lines(titles, catalog_aware_lines)
        self.build_outline_tree_from_candidates(titles)
        self.extract_sections(catalog_aware_lines)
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
            complex_pdf = self.is_complex_pdf_layout(self.original_file_path)
            has_jsonl = self.has_jsonl_payload()
            if not complex_pdf:
                if has_jsonl and self.run_jsonl_layout_strategy("parsed_jsonl"):
                    return True
                if self.run_pdf_text_strategy(self.parsed_file_str, "parsed"):
                    return True
                pdf_text = self.extract_pdf_text(self.original_file_path)
                if self.run_pdf_text_strategy(pdf_text, "pymupdf"):
                    return True
            else:
                if has_jsonl and self.run_jsonl_layout_strategy("complex_pdf_jsonl"):
                    return True
                if self.run_pdf_layout_strategy(self.original_file_path):
                    return True
            pdf_text = self.extract_pdf_text(self.original_file_path)
            if self.run_pdf_text_strategy(pdf_text, "pymupdf"):
                return True
            logger.error(
                "task-[%s] %s pdf text unavailable and no platform OCR JSONL is available",
                self.doc_uuid,
                self.file_name,
            )
            raise RuntimeError("PDF has no usable text layer; platform OCR JSONL is required for scanned PDF reconstruction")
        if source_type == "docx":
            return self.run_native_docx_strategy()
        return False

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
        if self.detect_file_type(self.working_docx_path) == "docx":
            self.docx_paragraphs = docx_pipeline.extract_docx_paragraphs(self.working_docx_path)
            self.set_document_title(self.extract_docx_document_title(self.working_docx_path), "docx_title_style")
            toc = self.extract_docx_toc(self.working_docx_path)
            if self.has_at_least_n_levels(2, toc):
                logger.info(f"task-[{self.doc_uuid}] {self.file_name} detected toc levels={len({item['level'] for item in toc})}")
                return self.docx_title_strategy()
        logger.info(f"task-[{self.doc_uuid}] {self.file_name} no stable toc detected, switching to fallback")
        return self.fallback_strategy()


# ---------------------------------------------------------------------------
# 2. 算子任务入口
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
    task_id_value = inputs.get("task_id")
    task_id = build_task_id(raw_uri, None if task_id_value in (None, "") else str(task_id_value))
    local_paths = build_local_paths(
        str(obs_config.get("temp_root") or "temp"),
        task_id,
        raw_uri,
        parsed_uri,
    )
    keep_temp_on_failure = bool(obs_config.get("keep_temp_on_failure", True))
    keep_temp_on_success = bool(obs_config.get("keep_temp_on_success", False))
    runtime_config_path = write_runtime_config(local_paths["task_root"], runtime_config)
    storage = ObsStorageClient(obs_config)

    logger.info("single task start: task_id=%s raw_uri=%s output_uri=%s", task_id, raw_uri, output_uri)
    try:
        previous_config_path = os.environ.get(CONFIG_ENV_VAR, "")
        os.environ[CONFIG_ENV_VAR] = runtime_config_path
        raw_path = storage.download_file(raw_uri, local_paths["raw_path"])
        parsed_result = try_read_parsed_text(storage, parsed_uri, local_paths["parsed_path"])
        annotator = FileAssetAnnotator(raw_path, parsed_result["parsed_raw"], local_paths["output_dir"])
        if not annotator.annotate():
            raise RuntimeError(f"annotate failed for task {task_id}")
        if not Path(annotator.result_docx_path).exists():
            raise RuntimeError(f"result docx not found: {annotator.result_docx_path}")
        storage.upload_file(annotator.result_docx_path, output_uri)
        quality_eval_kwargs: Dict[str, Any] = {
            "annotate_result_path": annotator.annotate_result_path,
            "raw_file_path": raw_path,
            "output_dir": local_paths["output_dir"],
            "fallback_reference_text": annotator.get_quality_reference_text(),
            "preferred_reference_source": getattr(annotator, "preferred_quality_reference_source", "raw_file"),
        }
        manual_check_reason = str(getattr(annotator, "quality_manual_check_reason", "") or "").strip()
        if manual_check_reason:
            quality_eval_kwargs["manual_check_reason"] = manual_check_reason
        quality_eval = run_quality_eval_for_reconstruct(
            **quality_eval_kwargs,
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
            cleanup_task_directory(local_paths)
        return result
    except Exception:
        if not keep_temp_on_failure:
            cleanup_task_directory(local_paths)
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
    task_id_value = inputs.get("task_id")
    batch_task_id = build_task_id(raw_uri, None if task_id_value in (None, "") else str(task_id_value))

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
