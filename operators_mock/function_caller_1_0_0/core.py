# -*- coding: utf-8 -*-

import json
import requests
from typing import Dict, Any, List, Optional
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


class CustomSceneRegistry:
    """
    自定义场景注册表

    用于管理用户配置的自定义场景，支持运行时注册和查询。
    自定义场景优先于内置场景。
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._scenes = {}
        return cls._instance

    def clear(self):
        """清空所有注册的自定义场景"""
        self._scenes = {}

    def register(self, scene_config: Dict[str, Any]) -> bool:
        """
        注册一个自定义场景

        参数:
        - scene_config: 场景配置字典，包含 scene_id, scene_name, functions, few_shots, system_prompt, user_prompt

        返回:
        是否注册成功
        """
        scene_id = scene_config.get("scene_id", "")
        if not scene_id:
            logger.warning("自定义场景缺少 scene_id，跳过注册")
            return False

        # 支持 _index 后缀，进行标准化
        scene_key = scene_id.replace("_index", "")

        # 处理 functions 和 few_shots，支持字符串形式的 JSON 输入
        function_list = scene_config.get("functions", {})
        if isinstance(function_list, str):
            try:
                function_list = json.loads(function_list)
            except Exception as e:
                logger.error(f"解析自定义场景 {scene_id} 的 functions 失败: {e}")
                function_list = {}

        few_shots = scene_config.get("few_shots", {})
        if isinstance(few_shots, str):
            try:
                few_shots = json.loads(few_shots)
            except Exception as e:
                logger.error(f"解析自定义场景 {scene_id} 的 few_shots 失败: {e}")
                few_shots = {}

        self._scenes[scene_key] = {
            "scene_id": scene_id,
            "scene_name": scene_config.get("scene_name", scene_id),
            "function_list": function_list,
            "few_shots": few_shots,
            "system_prompt": scene_config.get("system_prompt", ""),
            "user_prompt": scene_config.get("user_prompt", "用户问题：{query_input}\n参考指标：{index_list}\n回答："),
        }

        logger.info(f"成功注册自定义场景: {scene_id} ({scene_config.get('scene_name', '')})")
        return True

    def register_all(self, custom_scenes: List[Dict[str, Any]]) -> int:
        """
        批量注册自定义场景

        参数:
        - custom_scenes: 场景配置列表

        返回:
        成功注册的场景数量
        """
        self.clear()
        count = 0
        for scene_config in custom_scenes or []:
            if self.register(scene_config):
                count += 1
        return count

    def get_config(self, scene: str) -> Optional[Dict[str, Any]]:
        """
        获取自定义场景配置

        参数:
        - scene: 场景标识

        返回:
        场景配置字典，未找到返回 None
        """
        scene_key = scene.replace("_index", "")
        return self._scenes.get(scene_key)

    def has_scene(self, scene: str) -> bool:
        """
        检查是否存在指定的自定义场景

        参数:
        - scene: 场景标识

        返回:
        是否存在
        """
        scene_key = scene.replace("_index", "")
        return scene_key in self._scenes

    def list_scenes(self) -> List[str]:
        """获取所有注册的自定义场景标识列表"""
        return list(self._scenes.keys())


# 全局自定义场景注册表实例
custom_scene_registry = CustomSceneRegistry()


def load_scene_config(scene: str) -> Dict[str, Any]:
    """
    加载场景配置（函数列表和few_shots）

    优先查找自定义场景，若未找到再查找内置场景。

    参数:
    - scene: 场景标识，支持：
      - 自定义场景的 scene_id（优先）
      - cwfx_index/cwfx -> 财务分析
      - cwfxkq_index/cwfxkq -> 财务分析扩区
      - tj_ty_index/tj_ty -> 统计投研
      - ncma_index/ncma -> 农村
      - jg_index/jg -> 监管

    返回:
    配置字典 {function_list: dict, few_shots: dict}
    """
    # 场景名称映射（支持 _index 后缀）
    scene_key = scene.replace("_index", "")

    # 优先检查自定义场景
    custom_config = custom_scene_registry.get_config(scene)
    if custom_config:
        logger.info(f"使用自定义场景配置: {scene} ({custom_config.get('scene_name', '')})")
        return {
            "function_list": custom_config.get("function_list", {}),
            "few_shots": custom_config.get("few_shots", {}),
        }

    # 内置场景配置映射表
    scene_configs = {
        "cwfx": {"function_list": cwfx_function_list, "few_shots": cwfx_few_shots},
        "cwfxkq": {"function_list": cwfxkq_function_list, "few_shots": cwfxkq_few_shots},
        "tj_ty": {"function_list": tj_ty_function_list, "few_shots": tj_ty_few_shots},
        "ncma": {"function_list": ncma_function_list, "few_shots": ncma_few_shots},
        "jg": {"function_list": jg_function_list, "few_shots": jg_few_shots},
    }

    config = scene_configs.get(scene_key)
    if config:
        logger.info(f"使用内置场景配置: {scene}, {len(config['function_list'])} 个函数")
        return config
    else:
        logger.warning(
            f"未找到场景 {scene} 的配置，支持的内置场景: {list(scene_configs.keys())}，自定义场景: {custom_scene_registry.list_scenes()}"
        )
        return {"function_list": {}, "few_shots": {}}


def load_scene_prompt(scene: str) -> Dict[str, str]:
    """
    加载场景提示词

    优先查找自定义场景，若未找到再查找内置场景。

    参数:
    - scene: 场景标识，支持：
      - 自定义场景的 scene_id（优先）
      - cwfx_index/cwfx -> 财务分析
      - cwfxkq_index/cwfxkq -> 财务分析扩区
      - tj_ty_index/tj_ty -> 统计投研
      - ncma_index/ncma -> 农村
      - jg_index/jg -> 监管

    返回:
    提示词字典 {system: str, user: str}
    """
    # 场景名称映射（支持 _index 后缀）
    scene_key = scene.replace("_index", "")

    # 优先检查自定义场景
    custom_config = custom_scene_registry.get_config(scene)
    if custom_config:
        logger.info(f"使用自定义场景提示词: {scene}")
        return {
            "system": custom_config.get("system_prompt", ""),
            "user": custom_config.get("user_prompt", "用户问题：{query_input}\n参考指标：{index_list}\n回答："),
        }

    # 内置场景提示词映射表
    scene_prompts = {
        "cwfx": {"system": prompt_cwfx_system, "user": prompt_cwfx_user},
        "cwfxkq": {"system": prompt_cwfxkq_system, "user": prompt_cwfxkq_user},
        "tj_ty": {"system": prompt_tj_ty_system, "user": prompt_tj_ty_user},
        "ncma": {"system": prompt_ncma_system, "user": prompt_ncma_user},
        "jg": {"system": prompt_jg_system, "user": prompt_jg_user},
    }

    prompt = scene_prompts.get(scene_key)
    if prompt:
        logger.info(f"使用内置场景提示词: {scene}")
        return prompt
    else:
        logger.warning(f"未找到场景 {scene} 的提示词，支持的内置场景: {list(scene_prompts.keys())}")
        return {"system": "", "user": ""}


def group_indices_by_scene(
    mapped_indices: List[Dict[str, Any]], sense_list: List[Dict[str, str]] = None
) -> Dict[str, List[Dict[str, Any]]]:
    """
    将指标按场景分组，并根据 sense_list 过滤允许的口径

    参数:
    - mapped_indices: 指标映射结果列表
    - sense_list: 允许查询的口径列表，例如 [{"sense": "cwfx"}, {"sense": "cwfxkq"}, {"sense": "tj_ty"}, {"sense": "ncma"}, {"sense": "jg"}]
                  为空或 None 时代表可以查询所有口径
                  支持前缀匹配，例如 'cwfx' 可以匹配 'cwfx_index'、'cwfx_xxx' 等

    返回:
    场景到指标列表的字典 {scene: [indices]}
    """
    if not mapped_indices:
        return {}

    scene_groups = {}

    allowed_prefixes = []
    if sense_list:
        for sense_item in sense_list:
            # 从字典中提取 sense 字段
            sense = sense_item.get("sense", "")
            if sense:
                # 提取场景前缀（去除 _index 等后缀，但保留下划线分隔的前缀）
                # 例如 'cwfx_index' -> 'cwfx', 'cwfxkq_index' -> 'cwfxkq', 'tj_ty_index' -> 'tj_ty'
                prefix = sense.replace("_index", "")
                allowed_prefixes.append(prefix)
        logger.info(f"允许查询的口径前缀: {allowed_prefixes}")
    else:
        logger.info("未设置 sense_list，允许查询所有口径")

    # 分组并过滤
    filtered_count = 0
    for idx in mapped_indices:
        scene = idx.get("scene", "")
        if scene:
            # 如果设置了 sense_list，则检查 scene 是否以允许的前缀开头
            if allowed_prefixes:
                is_allowed = False
                for prefix in allowed_prefixes:
                    if scene.startswith(prefix):
                        is_allowed = True
                        break

                if not is_allowed:
                    filtered_count += 1
                    logger.debug(f"过滤场景 {scene}（不以允许的口径前缀开头）")
                    continue

            if scene not in scene_groups:
                scene_groups[scene] = []
            scene_groups[scene].append(idx)

    if filtered_count > 0:
        logger.info(f"根据 sense_list 过滤了 {filtered_count} 个指标")

    logger.info(f"检测到 {len(scene_groups)} 个场景: {list(scene_groups.keys())}")
    for scene, indices in scene_groups.items():
        logger.info(f"  场景 {scene}: {len(indices)} 个指标")

    return scene_groups


def request_llm(
    llm_service: Dict[str, Any], messages: List[Dict[str, str]], temperature: float = 0.1, tools: List[Dict] = None
) -> Dict[str, Any]:
    """
    调用 LLM 服务

    参数:
    - llm_service: LLM 服务配置
    - messages: 对话消息列表
    - temperature: 温度参数
    - tools: 函数工具列表

    返回:
    LLM 响应结果
    """
    base_url = llm_service.get("base_url")
    api_key = llm_service.get("api_key")
    model = llm_service.get("model_name") or llm_service.get("model")

    if not base_url or not api_key or not model:
        raise ValueError("缺少 llm_service 配置项（base_url、api_key、model_name）")

    # 判断 base_url 是否已包含 /chat/completions 后缀
    base_url = base_url.rstrip("/")
    if base_url.endswith("/chat/completions"):
        url = base_url
    else:
        url = base_url + "/chat/completions"

    payload = {"model": model, "messages": messages, "temperature": temperature, "stream": False}

    # 如果提供了 tools，则添加到请求中
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"

    logger.info(f"LLM request ===> url: {url}, model: {model}, tools: {len(tools) if tools else 0}")

    try:
        r = requests.post(
            url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=60,
        )
        r.raise_for_status()
        return r.json()
    except requests.exceptions.RequestException as e:
        logger.error(f"LLM 请求失败: {str(e)}")
        raise


def parse_function_call_response(response: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    解析 LLM 的 Function Call 响应

    参数:
    - response: LLM 响应

    返回:
    函数参数列表
    """
    function_params = []

    try:
        message = response.get("choices", [{}])[0].get("message", {})

        # 检查是否有 tool_calls
        tool_calls = message.get("tool_calls", [])

        if tool_calls:
            for tool_call in tool_calls:
                func_name = tool_call.get("function", {}).get("name", "")
                arguments_str = tool_call.get("function", {}).get("arguments", "{}")

                try:
                    arguments = json.loads(arguments_str)
                except json.JSONDecodeError:
                    logger.warning(f"无法解析函数参数: {arguments_str}")
                    arguments = {}

                function_params.append({"function": func_name, "arguments": json.dumps(arguments, ensure_ascii=False)})
        else:
            # 如果没有 tool_calls，尝试从 content 中解析
            content = message.get("content", "")
            if content:
                logger.info(f"未找到 tool_calls，尝试从 content 解析: {content}")
                # 尝试解析 JSON
                try:
                    # 处理可能的 markdown 代码块
                    if "```" in content:
                        lines = content.split("\n")
                        json_lines = []
                        in_code_block = False
                        for line in lines:
                            if line.strip().startswith("```"):
                                in_code_block = not in_code_block
                                continue
                            if in_code_block or not line.strip().startswith("```"):
                                json_lines.append(line)
                        content = "\n".join(json_lines).strip()

                    parsed = json.loads(content)
                    if isinstance(parsed, dict) and "function" in parsed:
                        # 提取函数名
                        func_name = parsed.get("function", "")
                        # 将除 function 外的其他字段作为 arguments
                        arguments = {k: v for k, v in parsed.items() if k != "function"}
                        function_params.append(
                            {"function": func_name, "arguments": json.dumps(arguments, ensure_ascii=False)}
                        )
                    elif isinstance(parsed, list):
                        for item in parsed:
                            if isinstance(item, dict) and "function" in item:
                                # 提取函数名
                                func_name = item.get("function", "")
                                # 将除 function 外的其他字段作为 arguments
                                arguments = {k: v for k, v in item.items() if k != "function"}
                                function_params.append(
                                    {"function": func_name, "arguments": json.dumps(arguments, ensure_ascii=False)}
                                )
                except json.JSONDecodeError:
                    logger.warning(f"无法从 content 解析函数调用: {content}")

    except Exception as e:
        logger.error(f"解析 Function Call 响应失败: {str(e)}")

    return function_params


def build_prompt_with_context(
    scene: str, query: str, mapped_indices: List[Dict[str, Any]], time_context: Dict[str, str]
) -> tuple[str, str]:
    """
    根据场景构建提示词

    参数:
    - scene: 场景标识
    - query: 用户问题
    - mapped_indices: 指标映射结果
    - time_context: 时间上下文

    返回:
    (system_prompt, user_prompt)
    """
    # 加载场景配置
    scene_config = load_scene_config(scene)
    scene_prompt = load_scene_prompt(scene)

    function_list = scene_config.get("function_list", {})
    few_shots = scene_config.get("few_shots", {})

    # 提取指标名称列表
    index_list = [idx.get("kpi_name", "") for idx in mapped_indices]

    # 构建 system prompt
    system_prompt_template = scene_prompt.get("system", "")

    # 格式化函数列表和few_shots为JSON字符串
    function_list_str = json.dumps(function_list, ensure_ascii=False, indent=2)
    few_shots_str = json.dumps(few_shots, ensure_ascii=False, indent=2)

    # 替换模板变量
    system_prompt = system_prompt_template.format(
        function_list=function_list_str, few_shots=few_shots_str, **time_context
    )

    # 构建 user prompt
    user_prompt_template = scene_prompt.get("user", "")
    index_list_str = json.dumps(index_list, ensure_ascii=False)
    user_prompt = user_prompt_template.format(query_input=query, index_list=index_list_str)

    return system_prompt, user_prompt


def extract_function_params(
    llm_service: Dict[str, Any],
    query: str,
    mapped_indices: List[Dict[str, Any]],
    scene: str,
    time_context: Dict[str, str],
) -> List[Dict[str, Any]]:
    """
    使用 LLM Function Call 提取函数参数

    参数:
    - llm_service: LLM 服务配置
    - query: 用户问题
    - mapped_indices: 指标映射结果
    - scene: 场景标识
    - time_context: 时间上下文

    返回:
    函数参数列表，每个元素包含 function, arguments, scene
    """
    # 场景参数必须指定
    if not scene:
        logger.warning("未指定场景，返回空结果")
        return []

    # 加载场景配置
    scene_config = load_scene_config(scene)
    function_list = scene_config.get("function_list", {})

    if not function_list:
        logger.warning(f"场景 {scene} 没有可用的函数列表")
        return []

    # 构建提示词
    system_prompt, user_prompt = build_prompt_with_context(scene, query, mapped_indices, time_context)

    # 构建消息
    messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]

    # 将函数列表转换为 tools 格式
    tools = list(function_list.values())

    # 调用 LLM
    try:
        response = request_llm(llm_service, messages, temperature=0.1, tools=tools)

        logger.info(f"LLM Function Call 响应: {json.dumps(response, ensure_ascii=False)}")

        # 解析响应
        function_params = parse_function_call_response(response)

        # 为每个函数调用添加场景信息
        for param in function_params:
            param["scene"] = scene

        return function_params

    except Exception as e:
        logger.error(f"Function Call 提取失败: {str(e)}")
        return []
