# -*- coding: utf-8 -*-

import requests
import json
from typing import Dict, Any, Optional, Union
from log import logger
from response import LLMServiceException


class LLMClient:
    """LLM 客户端 - 调用 SiliconFlow API"""
    
    def __init__(self, llm_config: Dict[str, Any]):
        """
        初始化 LLM 客户端。  
        
        Args:
            llm_config: 包含 base_url, api_key, model_name 的配置字典
        """
        self.base_url = llm_config.get("base_url")
        self.api_key = llm_config.get("api_key")
        self.model_name = llm_config.get("model_name")
        
        if not self.base_url or not self.api_key or not self.model_name:
            raise ValueError("缺少 llm_service 配置项（base_url、api_key、model_name）")
    
        # 判断 base_url 是否已包含 /chat/completions 后缀
        base_url = self.base_url.rstrip("/")
        if base_url.endswith("/chat/completions"):
            self.url = base_url
        else:
            self.url = base_url + "/chat/completions"
        
        self.headers = {
            "Authorization": f"{self.api_key}",
            "Content-Type": "application/json",
            "Host": "msmp-llm.spdbbiz.com",
        }
    
    def invoke_text(self, system_prompt: str, user_prompt: str, 
                   temperature: float = 0.7, max_tokens: int = 2048) -> str:
        """
        调用 LLM API，返回文本响应
        
        Args:
            system_prompt: 系统提示词
            user_prompt: 用户提示词
            temperature: 温度参数（0-1）
            max_tokens: 最大生成令牌数
        
        Returns:
            LLM 生成的文本响应
        """
        return self._call_api(system_prompt, user_prompt, temperature, max_tokens)
    
    def invoke_json(self, system_prompt: str, user_prompt: str,
                   temperature: float = 0.7, max_tokens: int = 2048) -> Union[Dict, list]:
        """
        调用 LLM API，期望返回 JSON 格式
        
        Args:
            system_prompt: 系统提示词
            user_prompt: 用户提示词
            temperature: 温度参数（0-1）
            max_tokens: 最大生成令牌数
        
        Returns:
            解析后的 JSON 对象（字典或列表）
        """
        response_text = self._call_api(system_prompt, user_prompt, temperature, max_tokens)
        
        try:
            # 尝试直接解析 JSON
            result = json.loads(response_text)
            logger.info(f"[JSON解析成功]")
            return result
        except json.JSONDecodeError as e:
            logger.warning(f"[JSON解析失败] {str(e)[:50]}，尝试提取...")
            
            # 首先尝试列表格式 [...]  
            list_start = response_text.find('[')
            list_end = response_text.rfind(']')
            
            if list_start != -1 and list_end != -1 and list_end > list_start:
                try:
                    result = json.loads(response_text[list_start:list_end+1])
                    logger.info(f"[从列表格式提取JSON成功]")
                    return result
                except json.JSONDecodeError as e2:
                    logger.warning(f"[列表格式提取失败] {str(e2)[:50]}")
            
            # 再尝试对象格式 {...}
            obj_start = response_text.find('{')
            obj_end = response_text.rfind('}')
            
            if obj_start != -1 and obj_end != -1 and obj_end > obj_start:
                try:
                    result = json.loads(response_text[obj_start:obj_end+1])
                    logger.info(f"[从对象格式提取JSON成功]")
                    return result
                except json.JSONDecodeError as e3:
                    logger.warning(f"[对象格式提取失败] {str(e3)[:50]}")
            
            # 回退方案
            logger.error(f"[无法解析JSON] 响应文本: {response_text[:150]}")
            return []
    
    def _call_api(self, system_prompt: str, user_prompt: str,
                 temperature: float = 0.7, max_tokens: int = 2048) -> str:
        """
        内部 API 调用方法
        
        Args:
            system_prompt: 系统提示词
            user_prompt: 用户提示词
            temperature: 温度参数
            max_tokens: 最大生成令牌数
        
        Returns:
            API 响应文本
        """
        try:
            url = self.url
            
            payload = {
                "model": self.model_name,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "temperature": temperature,
                "max_tokens": max_tokens,
                "top_p": 0.9,
                "stream": False
            }
            
            logger.info(f"[调用LLM] {self.model_name}")
            
            response = requests.post(
                url,
                headers=self.headers,
                json=payload,
                timeout=60  # 增加超时时间至 60 秒
            )
            
            if response.status_code == 200:
                result = response.json()
                content = result.get("choices", [{}])[0].get("message", {}).get("content", "")
                logger.info(f"[LLM响应成功] 生成长度: {len(content)} 字符")
                return content
            else:
                error_msg = f"{response.status_code} - {response.text}"
                logger.error(f"{error_msg}")
                raise RuntimeError(error_msg)
        
        except requests.exceptions.Timeout as e:
            error_msg = f"[LLM API错误]: 调用超时（60秒）"
            logger.error(f"{error_msg}")
            raise LLMServiceException(error_msg)
        
        except requests.exceptions.RequestException as e:
            error_msg = f"[LLM API错误]: 调用异常: {str(e)}"
            logger.error(f"{error_msg}")
            raise LLMServiceException(error_msg)
        
        except Exception as e:
            error_msg = f"[LLM API错误]: 处理异常: {str(e)}"
            logger.error(f"{error_msg}")
            raise LLMServiceException(error_msg)
    
    # 移除 _fallback_response 方法 - 不再使用回退，所有错误直接抛出


def get_llm_client(llm_config: Dict[str, Any]) -> LLMClient:
    """
    获取 LLM 客户端实例
    
    Args:
        llm_config: LLM 配置字典，需包含：
            - base_url: API 基础 URL
            - api_key: API 密钥
            - model_name: 模型名称
    
    Returns:
        LLMClient 实例
    """
    return LLMClient(llm_config)
