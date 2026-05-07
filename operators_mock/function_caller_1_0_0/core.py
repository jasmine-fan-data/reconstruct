# -*- coding: utf-8 -*-
from __future__ import annotations

import difflib
import json
import time
import requests
from typing import Any

from loguru import logger

# 直接导入所有场景配置
from few_shots.cwfx_func_shots import cwfx_function_list, cwfx_few_shots
from few_shots.cwfxkq_func_shots import cwfxkq_function_list, cwfxkq_few_shots
from few_shots.tj_ty_func_shots import tj_ty_function_list, tj_ty_few_shots
from few_shots.ncma_func_shots import ncma_function_list, ncma_few_shots
from few_shots.jg_func_shots import jg_function_list, jg_few_shots

# 直接导入所有场景提示词
from prompts.cwfx_prompt import prompt_cwfx_system, prompt_cwfx_user
from prompts.cwfxkq_prompt import prompt_cwfxkq_system, prompt_cwfxkq_user
from prompts.tj_ty_prompt import prompt_tj_ty_system, prompt_tj_ty_user
from prompts.ncma_prompt import prompt_ncma_system, prompt_ncma_user
from prompts.jg_prompt import prompt_jg_system, prompt_jg_user

# ---------------------------------------------------------------------------
# 模块常量
# ---------------------------------------------------------------------------
_LLM_MAX_RETRIES = 3
_LLM_RETRY_DELAY = 1.0  # 秒
_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

_DEFAULT_USER_PROMPT = "用户问题：{query_input}\n参考指标：{index_list}\n回答："

# 内置场景配置映射表（避免每次调用重新构建）
_BUILTIN_SCENE_CONFIGS: dict[str, dict[str, Any]] = {
    "cwfx": {"function_list": cwfx_function_list, "few_shots": cwfx_few_shots},
    "cwfxkq": {"function_list": cwfxkq_function_list, "few_shots": cwfxkq_few_shots},
    "tj_ty": {"function_list": tj_ty_function_list, "few_shots": tj_ty_few_shots},
    "ncma": {"function_list": ncma_function_list, "few_shots": ncma_few_shots},
    "jg": {"function_list": jg_function_list, "few_shots": jg_few_shots},
}

_BUILTIN_SCENE_PROMPTS: dict[str, dict[str, str]] = {
    "cwfx": {"system": prompt_cwfx_system, "user": prompt_cwfx_user},
    "cwfxkq": {"system": prompt_cwfxkq_system, "user": prompt_cwfxkq_user},
    "tj_ty": {"system": prompt_tj_ty_system, "user": prompt_tj_ty_user},
    "ncma": {"system": prompt_ncma_system, "user": prompt_ncma_user},
    "jg": {"system": prompt_jg_system, "user": prompt_jg_user},
}


# ---------------------------------------------------------------------------
# 自定义场景注册表
# ---------------------------------------------------------------------------
class CustomSceneRegistry:
    """
    自定义场景注册表，管理用户配置的自定义场景。
    自定义场景优先于内置场景。
    """

    def __init__(self) -> None:
        self._scenes: dict[str, dict[str, Any]] = {}

    def clear(self) -> None:
        self._scenes = {}

    def register(self, scene_config: dict[str, Any]) -> bool:
        """注册单个自定义场景，返回是否成功"""
        scene_id = scene_config.get("scene_id", "")
        if not scene_id:
            logger.warning("自定义场景缺少 scene_id，跳过注册")
            return False

        scene_key = scene_id.replace("_index", "")

        # 解析 functions（支持字符串或字典）
        function_list = _parse_json_field(scene_config.get("functions", {}), f"场景 {scene_id} 的 functions")
        few_shots = _parse_json_field(scene_config.get("few_shots", {}), f"场景 {scene_id} 的 few_shots")

        self._scenes[scene_key] = {
            "scene_id": scene_id,
            "scene_name": scene_config.get("scene_name", scene_id),
            "function_list": function_list,
            "few_shots": few_shots,
            "system_prompt": scene_config.get("system_prompt", ""),
            "user_prompt": scene_config.get("user_prompt", _DEFAULT_USER_PROMPT),
        }

        logger.info(f"成功注册自定义场景: {scene_id} ({scene_config.get('scene_name', '')})")
        return True

    def register_all(self, custom_scenes: list[dict[str, Any]]) -> int:
        """批量注册自定义场景，返回成功数量"""
        self.clear()
        count = 0
        for scene_config in custom_scenes or []:
            if self.register(scene_config):
                count += 1
        return count

    def get_config(self, scene: str) -> dict[str, Any] | None:
        """获取自定义场景配置，未找到返回 None"""
        scene_key = scene.replace("_index", "")
        return self._scenes.get(scene_key)

    def has_scene(self, scene: str) -> bool:
        scene_key = scene.replace("_index", "")
        return scene_key in self._scenes

    def list_scenes(self) -> list[str]:
        return list(self._scenes.keys())


# 全局实例
custom_scene_registry = CustomSceneRegistry()


# ---------------------------------------------------------------------------
# 内部辅助函数
# ---------------------------------------------------------------------------
def _parse_json_field(value: Any, desc: str) -> Any:
    """将可能是 JSON 字符串的字段解析为字典/列表"""
    if isinstance(value, str):
        try:
            return json.loads(value)
        except Exception as e:
            logger.error(f"解析 {desc} 失败: {e}")
            return {}
    return value if value else {}


def _normalize_scene_key(scene: str) -> str:
    """将场景标识标准化（去除 _index 后缀）"""
    return scene.replace("_index", "")


def _load_scene_config(scene: str) -> dict[str, Any]:
    """
    加载场景配置（函数列表和 few_shots），优先自定义场景。

    返回: {function_list: dict, few_shots: dict}
    """
    # 优先检查自定义场景
    custom_config = custom_scene_registry.get_config(scene)
    if custom_config:
        logger.info(f"使用自定义场景配置: {scene} ({custom_config.get('scene_name', '')})")
        return {
            "function_list": custom_config.get("function_list", {}),
            "few_shots": custom_config.get("few_shots", {}),
        }

    # 内置场景
    scene_key = _normalize_scene_key(scene)
    config = _BUILTIN_SCENE_CONFIGS.get(scene_key)
    if config:
        logger.info(f"使用内置场景配置: {scene}, {len(config['function_list'])} 个函数")
        return config

    logger.warning(
        f"未找到场景 {scene} 的配置，"
        f"支持的内置场景: {list(_BUILTIN_SCENE_CONFIGS.keys())}，"
        f"自定义场景: {custom_scene_registry.list_scenes()}"
    )
    return {"function_list": {}, "few_shots": {}}


def _load_scene_prompt(scene: str) -> dict[str, str]:
    """
    加载场景提示词，优先自定义场景。

    返回: {system: str, user: str}
    """
    # 优先检查自定义场景
    custom_config = custom_scene_registry.get_config(scene)
    if custom_config:
        logger.info(f"使用自定义场景提示词: {scene}")
        return {
            "system": custom_config.get("system_prompt", ""),
            "user": custom_config.get("user_prompt", _DEFAULT_USER_PROMPT),
        }

    # 内置场景
    scene_key = _normalize_scene_key(scene)
    prompt = _BUILTIN_SCENE_PROMPTS.get(scene_key)
    if prompt:
        logger.info(f"使用内置场景提示词: {scene}")
        return prompt

    logger.warning(f"未找到场景 {scene} 的提示词，支持的内置场景: {list(_BUILTIN_SCENE_PROMPTS.keys())}")
    return {"system": "", "user": ""}


def _build_prompt_with_context(
    scene: str,
    query: str,
    mapped_indices: list[dict[str, Any]],
    time_context: dict[str, str],
) -> tuple[str, str]:
    """
    根据场景构建提示词。

    返回: (system_prompt, user_prompt)
    """
    scene_config = _load_scene_config(scene)
    scene_prompt = _load_scene_prompt(scene)

    function_list = scene_config.get("function_list", {})
    few_shots = scene_config.get("few_shots", {})

    # 提取指标名称列表
    index_list = [idx.get("kpi_name", "") for idx in mapped_indices]

    # 构建 system prompt
    system_prompt_template = scene_prompt.get("system", "")
    function_list_str = json.dumps(function_list, ensure_ascii=False, indent=2)
    few_shots_str = json.dumps(few_shots, ensure_ascii=False, indent=2)

    system_prompt = system_prompt_template.format(
        function_list=function_list_str, few_shots=few_shots_str, **time_context
    )

    # 构建 user prompt
    user_prompt_template = scene_prompt.get("user", "")
    index_list_str = json.dumps(index_list, ensure_ascii=False)
    user_prompt = user_prompt_template.format(query_input=query, index_list=index_list_str)

    return system_prompt, user_prompt


def _parse_function_call_response(response: dict[str, Any], index_list: list[str]) -> list[dict[str, Any]]:
    """
    解析 LLM 的 Function Call 响应，提取函数参数列表。

    支持两种响应格式：
    1. tool_calls（标准 OpenAI 格式）
    2. content 中的 JSON（回退解析）
    """
    function_params: list[dict[str, Any]] = []

    try:
        message = response.get("choices", [{}])[0].get("message", {})

        # 优先解析 tool_calls
        tool_calls = message.get("tool_calls", [])
        if tool_calls:
            for tool_call in tool_calls:
                func_info = tool_call.get("function", {})
                func_name = func_info.get("name", "")
                arguments_str = func_info.get("arguments", "{}")

                try:
                    arguments = json.loads(arguments_str)
                except json.JSONDecodeError:
                    logger.warning(f"无法解析函数参数: {arguments_str}")
                    arguments = {}

                if "kpi_name" in arguments:
                    arguments["kpi_name"] = _match_kpi_names(
                        arguments["kpi_name"], index_list, similarity_threshold=0.9,
                    )

                function_params.append({
                    "function": func_name,
                    "arguments": json.dumps(arguments, ensure_ascii=False),
                })
            return function_params

        # 回退：从 content 解析
        content = message.get("content", "")
        if content:
            logger.info(f"未找到 tool_calls，尝试从 content 解析")
            # 解析逻辑有修改
            parsed = _extract_json_from_content(content)
            if parsed is not None:
                function_params = _normalize_parsed_functions(parsed, index_list)

    except Exception as e:
        logger.error(f"解析 Function Call 响应失败: {str(e)}")

    return function_params


def _extract_json_from_content(content: str) -> Any:
    """从 LLM content 中提取 JSON（处理 Markdown 代码块）"""
    # 去除 Markdown 代码块
    if "```" in content:
        lines = content.split("\n")
        json_lines = []
        in_code_block = False
        for line in lines:
            if line.strip().startswith("```"):
                in_code_block = not in_code_block
                continue
            if in_code_block:
                json_lines.append(line)
        content = "\n".join(json_lines).strip()

    try:
        return json.loads(content)
    except json.JSONDecodeError:
        logger.warning(f"无法从 content 解析 JSON")
        return None


def _normalize_parsed_functions(parsed: Any, index_list: list[str]) -> list[dict[str, Any]]:
    """将解析后的 JSON 标准化为函数参数列表。"""
    results: list[dict[str, Any]] = []

    is_list = isinstance(parsed, list)
    threshold = 0.85 if is_list else 0.8
    items = parsed if is_list else [parsed]
    for item in items:
        if isinstance(item, dict) and "function" in item:
            func_name = item["function"]
            arguments = item["parameters"]
            if "kpi_name" in arguments:
                arguments["kpi_name"] = _match_kpi_names(
                    arguments["kpi_name"], index_list, similarity_threshold=threshold,
                )
            results.append({
                "function": func_name,
                "arguments": json.dumps(arguments, ensure_ascii=False),
            })

    return results


# ---------------------------------------------------------------------------
# LLM 请求（带重试）
# ---------------------------------------------------------------------------
def _request_llm(
    llm_service: dict[str, Any],
    messages: list[dict[str, str]],
    temperature: float = 0.1,
    tools: list[dict] | None = None,
) -> dict[str, Any]:
    """
    调用 LLM 服务，支持可重试状态码自动重试。

    非可重试错误（400/401/403）直接抛出，不做重试。
    """
    base_url = llm_service.get("base_url", "").rstrip("/")
    api_key = llm_service.get("api_key", "")
    model = llm_service.get("model_name") or llm_service.get("model", "")

    if not base_url or not api_key or not model:
        raise ValueError("缺少 llm_service 配置项（base_url、api_key、model_name）")

    # 自动补全路径
    url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"

    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "stream": False,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    logger.info(f"LLM request ===> url: {url}, model: {model}, tools: {len(tools) if tools else 0}")

    last_error: Exception | None = None
    for attempt in range(1, _LLM_MAX_RETRIES + 1):
        try:
            r = requests.post(url, headers=headers, json=payload, timeout=60)

            # 非可重试状态码直接报错
            if r.status_code in {400, 401, 403}:
                logger.error(f"LLM 请求不可重试错误 [{r.status_code}]: {r.text[:200]}")
                r.raise_for_status()

            # 可重试状态码
            if r.status_code in _RETRYABLE_STATUS_CODES:
                logger.warning(f"LLM 请求可重试错误 [{r.status_code}]，第 {attempt}/{_LLM_MAX_RETRIES} 次")
                last_error = requests.exceptions.HTTPError(f"HTTP {r.status_code}")
                if attempt < _LLM_MAX_RETRIES:
                    time.sleep(_LLM_RETRY_DELAY * attempt)
                continue

            r.raise_for_status()
            return r.json()

        except requests.exceptions.ConnectionError as e:
            logger.warning(f"LLM 网络连接失败，第 {attempt}/{_LLM_MAX_RETRIES} 次: {e}")
            last_error = e
            if attempt < _LLM_MAX_RETRIES:
                time.sleep(_LLM_RETRY_DELAY * attempt)
        except requests.exceptions.Timeout as e:
            logger.warning(f"LLM 请求超时，第 {attempt}/{_LLM_MAX_RETRIES} 次: {e}")
            last_error = e
            if attempt < _LLM_MAX_RETRIES:
                time.sleep(_LLM_RETRY_DELAY * attempt)
        except requests.exceptions.HTTPError:
            raise  # 不可重试错误直接抛出

    raise RuntimeError(f"LLM 请求在 {_LLM_MAX_RETRIES} 次重试后仍然失败: {last_error}")


# ---------------------------------------------------------------------------
# 导出函数
# ---------------------------------------------------------------------------
def group_indices_by_scene(
    mapped_indices: list[dict[str, Any]],
    sense_list: list[dict[str, str]] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """
    将指标按场景分组，并根据 sense_list 过滤允许的口径。

    sense_list 为空或 None 时代表可以查询所有口径。
    支持前缀匹配，例如 'cwfx' 可以匹配 'cwfx_index'。
    """
    if not mapped_indices:
        return {}

    # 构建允许的前缀集合
    allowed_prefixes: list[str] = []
    if sense_list:
        for sense_item in sense_list:
            sense = sense_item.get("sense", "")
            if sense:
                allowed_prefixes.append(sense.replace("_index", ""))
        logger.info(f"允许查询的口径前缀: {allowed_prefixes}")
    else:
        logger.info("未设置 sense_list，允许查询所有口径")

    # 分组并过滤
    scene_groups: dict[str, list[dict[str, Any]]] = {}
    filtered_count = 0

    for idx in mapped_indices:
        scene = idx.get("scene", "")
        if not scene:
            continue

        # 前缀匹配检查
        if allowed_prefixes:
            if not any(scene.startswith(prefix) for prefix in allowed_prefixes):
                filtered_count += 1
                logger.debug(f"过滤场景 {scene}（不以允许的口径前缀开头）")
                continue

        scene_groups.setdefault(scene, []).append(idx)

    if filtered_count > 0:
        logger.info(f"根据 sense_list 过滤了 {filtered_count} 个指标")

    logger.info(f"检测到 {len(scene_groups)} 个场景: {list(scene_groups.keys())}")
    for scene, indices in scene_groups.items():
        logger.info(f"  场景 {scene}: {len(indices)} 个指标")

    return scene_groups


def extract_function_params(
    llm_service: dict[str, Any],
    query: str,
    mapped_indices: list[dict[str, Any]],
    scene: str,
    time_context: dict[str, str],
) -> list[dict[str, Any]]:
    """
    使用 LLM Function Call 提取函数参数（每个场景选择最合适的函数）。

    返回: 函数参数列表，每个元素包含 function, arguments, scene
    """
    if not scene:
        logger.warning("未指定场景，返回空结果")
        return []

    # 加载场景函数列表
    scene_config = _load_scene_config(scene)
    function_list = scene_config.get("function_list", {})

    if not function_list:
        logger.warning(f"场景 {scene} 没有可用的函数列表")
        return []

    # 构建提示词
    system_prompt, user_prompt = _build_prompt_with_context(scene, query, mapped_indices, time_context)

    # 构建消息
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    # 将函数列表转换为 tools 格式
    tools = list(function_list.values())

    index_list = [idx.get("kpi_name","")for idx in mapped_indices]

    try:
        response = _request_llm(llm_service, messages, temperature=0.1, tools=tools)
        logger.info(f"LLM Function Call 响应: {json.dumps(response, ensure_ascii=False)}")

        # 解析响应
        function_params = _parse_function_call_response(response, index_list)

        # 为每个函数调用添加场景信息
        for param in function_params:
            param["scene"] = scene

        return function_params

    except Exception as e:
        logger.error(f"Function Call 提取失败: {str(e)}")
        return []

def _diff_match_kpi(kpi: str, index_list: list[str], similarity_threshold: float = 0.8) -> str | None:
    """对单个 kpi 在 index_list 中做模糊匹配，返回最接近的结果或 None。"""
    matches = difflib.get_close_matches(kpi, index_list, n=1, cutoff=similarity_threshold)
    return matches[0] if matches else None


def _match_kpi_names(
    kpi_names: list[str],
    index_list: list[str],
    similarity_threshold: float = 0.8,
) -> list[str]:
    """批量模糊匹配 kpi_name 列表，返回匹配成功的结果列表。"""
    matched: list[str] = []
    for kpi in kpi_names:
        if kpi in index_list:
            matched.append(kpi)
        else:
            result = _diff_match_kpi(kpi, index_list, similarity_threshold)
            if result:
                matched.append(result)
    return matched
