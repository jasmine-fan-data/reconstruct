# -*- coding: utf-8 -*-

import json
import asyncio
from typing import Any, Awaitable, Callable, Dict, List, Optional

import httpx
from loguru import logger


ChunkCallback = Callable[[str], Awaitable[None]]


class LlmStreamExecutor:
    """内置大模型流式输出节点执行器（OpenAI 兼容协议）。

    与 operators/ 体系无关，作为模板编排的内置节点。
    所有参数（base_url / api_key / model / messages / 采样参数等）
    均通过节点 inputs 显式传入，与算子节点的传参方式保持一致。
    """

    @staticmethod
    async def execute(
        inputs: Dict[str, Any],
        chunk_callback: Optional[ChunkCallback] = None,
        timeout_seconds: float = 60.0,
    ) -> Dict[str, Any]:
        # 平台保留字段：llm_service。manager 会自动 str->object 转换，
        # 这里同时兼容 dict（标准）/ str（manager 未生效时的退路）/ 旧版分散字段。
        svc = inputs.get('llm_service')
        if isinstance(svc, str) and svc.strip():
            try:
                svc = json.loads(svc)
            except Exception as e:
                raise ValueError(f"llm_service 字段不是合法 JSON: {e}")
        if not isinstance(svc, dict):
            svc = {}

        base_url = (svc.get('base_url') or inputs.get('base_url') or '').strip()
        api_key = svc.get('api_key') or inputs.get('api_key') or ''
        # 兼容 model_name（平台约定）/ model（旧版直填）
        model = svc.get('model_name') or svc.get('model') or inputs.get('model')

        # base_url 既可能是完整 chat completions url，也可能是基础前缀
        if base_url.endswith('/chat/completions'):
            url = base_url
        else:
            url = base_url.rstrip('/') + '/chat/completions'

        if not base_url:
            raise ValueError("llm_stream 节点未配置 llm_service.base_url")
        if not model:
            raise ValueError("llm_stream 节点未配置 llm_service.model_name")

        messages = LlmStreamExecutor._build_messages(inputs)
        if not messages:
            raise ValueError("llm_stream 节点必须提供 prompt_context/messages 或 prompt")

        payload: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": True,
        }
        for k in ("temperature", "top_p", "max_tokens", "stop", "presence_penalty", "frequency_penalty"):
            if inputs.get(k) is not None:
                payload[k] = inputs[k]

        headers = {
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        }
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        connect_timeout = float(inputs.get('request_timeout_connect') or 10)
        timeout = httpx.Timeout(timeout_seconds, connect=connect_timeout)

        logger.info(f"llm_stream 请求: model={model}, url={url}, messages={len(messages)} 条")

        full_text_parts: List[str] = []
        finish_reason: Optional[str] = None
        usage: Optional[Dict[str, Any]] = None
        response_model: Optional[str] = None

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                async with client.stream("POST", url, json=payload, headers=headers) as resp:
                    if resp.status_code < 200 or resp.status_code >= 300:
                        body = (await resp.aread()).decode("utf-8", errors="replace")
                        raise RuntimeError(f"LLM 接口返回异常 status={resp.status_code}, body={body[:500]}")

                    async for raw_line in resp.aiter_lines():
                        if not raw_line:
                            continue
                        line = raw_line.strip()
                        if not line.startswith("data:"):
                            continue
                        data_str = line[5:].strip()
                        if not data_str or data_str == "[DONE]":
                            if data_str == "[DONE]":
                                break
                            continue
                        try:
                            chunk = json.loads(data_str)
                        except Exception as e:
                            logger.warning(f"llm_stream 解析 chunk 失败: {e}, line={data_str[:200]}")
                            continue

                        if not response_model:
                            response_model = chunk.get("model")
                        if chunk.get("usage"):
                            usage = chunk["usage"]

                        choices = chunk.get("choices") or []
                        if not choices:
                            continue
                        choice = choices[0]
                        delta_obj = choice.get("delta") or {}
                        delta_text = delta_obj.get("content")
                        if delta_text:
                            full_text_parts.append(delta_text)
                            chunk_count = len(full_text_parts)
                            if chunk_count <= 3 or chunk_count % 20 == 0:
                                logger.info(f"llm_stream 收到第 {chunk_count} 个 chunk，长度={len(delta_text)}")
                            if chunk_callback:
                                try:
                                    await chunk_callback(delta_text)
                                except Exception as cb_err:
                                    logger.error(f"llm_stream chunk_callback 抛出异常: {cb_err}")
                        if choice.get("finish_reason"):
                            finish_reason = choice["finish_reason"]
        except asyncio.CancelledError:
            logger.warning("llm_stream 执行被取消")
            raise
        except httpx.TimeoutException as e:
            raise TimeoutError(f"llm_stream 请求超时: {e}")
        except Exception:
            raise

        full_text = "".join(full_text_parts)
        logger.info(f"llm_stream 完成: chars={len(full_text)}, finish_reason={finish_reason}")

        return {
            "code": 200,
            "msg": "ok",
            "data": {
                "content": full_text,
                "finish_reason": finish_reason,
                "model": response_model or model,
                "usage": usage,
            },
        }

    @staticmethod
    def _build_messages(inputs: Dict[str, Any]) -> List[Dict[str, Any]]:
        """构造 OpenAI messages。

        新版前端只传一个 prompt 文本；该文本可以包含多个变量，
        如 ${messages}、${node_id.data.content}。ContextManager 会先完成变量渲染。

        同时兼容旧版 messages / prompt_context / prompt_parts 形态。
        """
        prompt = inputs.get("prompt")
        prompt_context = inputs.get("prompt_context")
        messages = inputs.get("messages")

        # prompt 如果完整填写 ${messages}，渲染后会是 list，直接作为 OpenAI messages 使用。
        if isinstance(prompt, list):
            messages = prompt
            prompt = None
        elif isinstance(prompt_context, list):
            messages = prompt_context

        if isinstance(messages, list) and messages:
            built = [m.copy() for m in messages if isinstance(m, dict) and m.get("role") and m.get("content") is not None]
            if prompt:
                prompt_text = str(prompt)
                for msg in reversed(built):
                    if msg.get("role") == "user":
                        msg["content"] = f"{msg.get('content', '')}\n{prompt_text}" if msg.get("content") else prompt_text
                        break
                else:
                    built.append({"role": "user", "content": prompt_text})
        else:
            built = []
            parts: List[str] = []
            if prompt_context is not None and prompt_context != "":
                parts.append(json.dumps(prompt_context, ensure_ascii=False) if isinstance(prompt_context, (dict, list)) else str(prompt_context))
            if prompt:
                parts.append(json.dumps(prompt, ensure_ascii=False) if isinstance(prompt, (dict, list)) else str(prompt))
            if parts:
                built.append({"role": "user", "content": "\n".join(parts)})

        system_prompt = inputs.get("system_prompt")
        if system_prompt:
            if not built or built[0].get("role") != "system":
                built.insert(0, {"role": "system", "content": str(system_prompt)})
        return built
