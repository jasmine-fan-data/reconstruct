import json
import time
import requests
from loguru import logger

from conf.all_params import *
from error_tracker import add_error
from utils import log_execution_time, log_generator_execution_time


class Chat:
    @staticmethod
    def create_chat(chat_model_name, session_id='999', stream=False, messages=None, token_consume=0,
                    temperature=temperature_llm, top_p=top_p_llm):
        if chat_model_name == 'qwen2-72b-910B':
            return Qwen2910BChat(session_id=session_id, stream=stream, messages=messages, token_consume=token_consume)
        # elif chat_model_name == 'qwen3-8b':
        #     return Qwen3Chat(session_id=session_id, stream=stream, messages=messages, token_consume=token_consume)
        # elif chat_model_name == 'qwen3-32b':
        #     return Qwen332BChat(session_id=session_id, stream=stream, messages=messages, token_consume=token_consume,
        #                       temperature=temperature, top_p=top_p)
        # elif chat_model_name == 'deepseek-qwen-32b':
        #     return DeepSeekChat(session_id=session_id, stream=stream, messages=messages, token_consume=token_consume,
        #                         temperature=temperature, top_p=top_p)
        # elif chat_model_name == 'deepseek-r1':
        #     return DeepSeek671b(session_id=session_id, stream=stream, messages=messages, token_consume=token_consume,
        #                         temperature=temperature, top_p=top_p)
        else:
            raise ValueError("Invalid chat model")


class _ChatModel:
    def __init__(self,
                 llm_name,
                 url,
                 host,
                 authorization,
                 session_id,
                 model_name,
                 stream=False,
                 messages=None,
                 token_consume=0,
                 temperature=temperature_llm,
                 top_p=top_p_llm,
                 max_tokens=12000,
                 new_message_max_token=3000,
                 talk_num=talk_num_llm,
                 request_body_json=None,
                 ):
        if request_body_json is None:
            request_body_json = {}
        if messages is None:
            messages = []
        self.llm_name = llm_name
        self.url = url
        self.headers = {"Content-Type": "application/json"}
        self.host = host
        self.authorization = authorization
        self.session_id = session_id
        self.model_name = model_name
        self.stream = stream
        self.temperature = temperature
        self.top_p = top_p
        self.max_tokens = max_tokens
        self.new_message_max_token = new_message_max_token
        self.messages = messages
        self.talk_num = talk_num
        self.request_body_json = request_body_json
        self.token_consume = token_consume
        if self.host:
            self.headers.update({"Host": host})
        if self.authorization:
            self.headers.update({"Authorization": authorization})

    def _get_request_body(self, query: str):
        self.request_body_json = {}

    def _res_json_loads(self, response):
        if self.stream:
            res = {}
        else:
            res = {}
        return res

    def _long_history(self):
        long_history_content = ''
        long_history_prompt = "请总结之前的对话中user和assistant的内容，用自然语言输出"
        long_history_request = self.messages[1:]
        long_history_request.append({"role": "user", "content": long_history_prompt})
        print(long_history_request)
        long_history_request_body = {
            "model": self.model_name,
            "messages": long_history_request,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "stream": False,
            # "max_tokens": self.max_tokens
        }
        long_history_request_body_json = json.dumps(long_history_request_body)
        print(long_history_request_body_json)
        long_history_response = requests.post(self.url, headers=self.headers, data=long_history_request_body_json,
                                              stream=False)
        if long_history_response.status_code == 200:
            try:
                long_history_content, long_history_token_usage = self._res_json_loads(long_history_response.json())
            except Exception as e:
                raise e
        else:
            logger.info(f"chat_id:{self.session_id} - LLM_Error:{long_history_response.status_code}")
        return long_history_content

    def _chat_history(self, content: str, role: str):
        if self.token_consume > (self.max_tokens - self.new_message_max_token):
            try:
                del self.messages[1:]
                logger.info(f"toekn过长，删除一轮对话，成功")
            except Exception as e:
                add_error(e)
                logger.warning(f"没得删，只剩system的内容。{e}")
        if len(self.messages) > self.talk_num:
            del self.messages[1:]
            logger.info(f"对话轮数过长，删除一轮对话，成功")
        history = {"role": role, "content": content}
        self.messages.append(history)

    def _get_non_stream_ans(self) -> str:
        try:
            logger.info(
                f"非流式：chat_id:{self.session_id} - 请求体:{self.request_body_json.encode('utf-8').decode('unicode_escape')}")
            response = requests.post(self.url, headers=self.headers, data=self.request_body_json, stream=False, timeout=50)
            retry_time = 0
            content = "LLM_Error"
            if CHAT_MAX_RETRY:
                while retry_time < CHAT_MAX_RETRY and response.status_code != 200:
                    retry_time += 1
                    if len(self.messages) > 2:
                        self.messages = [self.messages[0],self.messages[-1]]
                        request_body_json = json.loads(self.request_body_json)
                        request_body_json['messages'] = self.messages
                        self.request_body_json = json.dumps(request_body_json)
                    response = requests.post(self.url, headers=self.headers, data=self.request_body_json, stream=False)
                    logger.info(
                        f"chat_id:{self.session_id} - 第{retry_time + 1}次发起chat请求")
                    time.sleep(5)
            if response.status_code == 200:
                try:
                    content, self.token_consume = self._res_json_loads(response.json())
                except Exception as e:
                    add_error(e)
                    raise e
            else:
                logger.warning(f"chat_id:{self.session_id} - LLM_Error:{response.status_code}")
            yield content
        except requests.exceptions.Timeout as e:
            add_error(e)
            yield "LLM_Error"
            logger.warning(f"chat_id:{self.session_id} - 超时返回: 算力紧张")
        except Exception as e:
            add_error(e)
            yield "LLM_Error"
            logger.warning(f"chat_id:{self.session_id} - LLM_Error")

    def _get_stream_ans(self) -> str:
        try:
            timeout = 50
            start = time.time()
            # logger.info(
            #     f"流式：chat_id:{self.session_id} - 请求体:{self.request_body_json.encode('utf-8').decode('unicode_escape')}")
            response = requests.post(self.url, headers=self.headers, data=self.request_body_json, stream=True, timeout=50)
            retry_time = 0
            if CHAT_MAX_RETRY:
                while retry_time < CHAT_MAX_RETRY and response.status_code != 200:
                    retry_time += 1
                    if len(self.messages) >= 2:
                        self.messages = [self.messages[0],self.messages[-1]]
                        request_body_json = json.loads(self.request_body_json)
                        request_body_json['messages'] = self.messages
                        self.request_body_json = json.dumps(request_body_json)
                    response = requests.post(self.url, headers=self.headers, data=self.request_body_json, stream=False)
                    logger.info(
                        f"chat_id:{self.session_id} - 第{retry_time + 1}次发起chat请求")
                    time.sleep(5)
            if response.status_code == 200:
                for line in response.iter_lines():
                    if time.time() - start > timeout:
                        yield "LLM_Error"
                        logger.warning(f"chat_id:{self.session_id} - 超时返回: 算力紧张")
                        break
                    if line:
                        decoded_line = line.decode('utf-8')
                        prefix, suffix = 'data:', '[DONE]'
                        if decoded_line.startswith(prefix) and not decoded_line.endswith(suffix):
                            try:
                                response_json = json.loads(decoded_line[len(prefix):])
                                yield self._res_json_loads(response_json)
                            except Exception as e:
                                add_error(e)
                                raise e
                        elif decoded_line.endswith(suffix):
                            pass
                    else:
                        pass
            else:
                yield "LLM_Error"
                logger.warning(f"chat_id:{self.session_id} - LLM_Error:{response.status_code}")
        except requests.exceptions.Timeout as e:
            add_error(e)
            yield "LLM_Error"
            logger.warning(f"chat_id:{self.session_id} - 超时返回: 算力紧张")
        except Exception as e:
            add_error(e)
            yield "LLM_Error"
            logger.warning(f"chat_id:{self.session_id} - LLM_Error{e}")

    @log_generator_execution_time
    def get_llm_ans_api(self, query: str) -> str:
        self._chat_history(content=query, role="user")
        self._get_request_body(query)
        if self.stream:
            res = self._get_stream_ans()
        else:
            res = self._get_non_stream_ans()

        res_list = []
        for item in res:
            if item:
                yield str(json.dumps({"text": item}, ensure_ascii=False)) + "\n\n"
                res_list.append(item)
        res_text = ''.join(res_list)
        self._chat_history(content=res_text, role="assistant")

    @log_execution_time
    def get_llm_ans(self, query):
        ans = self.get_llm_ans_api(query)
        ans_list = []
        for item in ans:
            ans_json = json.loads(item)
            ans_list.append(ans_json['text'])
        return ''.join(ans_list)


class Qwen2910BChat(_ChatModel):
    def __init__(self,
                 llm_name='qwen2-72b-token',
                 url=url_qwen2_72b_910b,
                 host=host_qwen2_72b_token,
                 authorization=authorization_qwen2_72b,
                 session_id='999',
                 model_name=qwen2_72b_model_name,
                 stream=False,
                 messages=None,
                 token_consume=0
                 ):
        super().__init__(llm_name, url, host, authorization, session_id, model_name, stream, messages, token_consume)
        if messages is None:
            messages = []
        self.messages = messages

    def _get_request_body(self, query: str) -> json:
        messages_json = self.messages.copy()
        messages_json.append({"role": "user", "content": query})
        request_body = {
            "model": self.model_name,
            "messages": messages_json,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "stream": self.stream,
            # "max_tokens": self.max_tokens
        }
        request_body_json = json.dumps(request_body)
        self.request_body_json = request_body_json

    def _res_json_loads(self, response):
        if not self.stream:
            res = response.get("choices", [{}])[0].get("message", "").get("content", "")
            consume = response.get("usage", {}).get("total_tokens", 0)
            return res, consume
        else:
            res = response.get("choices", [{}])[0].get("delta", "").get("content", "")
            return res


# class Qwen2CodeChat(_ChatModel):
#     """
#     curl  http://10.144.48.55:8080/jodvkv/v1/chat/completions -H
#     "Host:msmp-llm.spdbbiz.com"  -H
#     "Content-Type: application/json" -H
#     "Authorization:635fo1etlyc00lggzq8892xgbrm53h93" -d
#     '{"model": "qwen2.5-coder-7b-instruct","messages": [{"role": "user","content": "介绍一下北京"}],"stream": false,"top_p": 1.0}'
#     """
#
#     def __init__(self,
#                  llm_name=llm_use2,
#                  url=url_qwen2_5_7b_code,
#                  host=host_qwen2_72b_token,
#                  authorization=authorization_qwen2_72b_token,
#                  model_name=llm_use2,
#                  stream=False,
#                  session_id='999',
#                  top_p=1.0,
#                  messages=None,
#                  token_consume=0
#                  ):
#         """
#                  llm_name,
#                  url,
#                  host,
#                  authorization,
#                  session_id,
#                  model_name,
#                  stream=False,
#                  messages=None,
#                  token_consume=0,
#                  temperature=temperature_llm,
#                  top_p=top_p_llm,
#                  max_tokens=8000,
#                  new_message_max_token=3000,
#                  talk_num=talk_num_llm,
#                  request_body_json=None,
#                  ):
#         """
#         super().__init__(llm_name, url, host, authorization, session_id, model_name, stream, messages, token_consume,
#                          top_p)
#         if messages is None:
#             messages = []
#         self.messages = messages
#
#     def _get_request_body(self, query: str) -> json:
#         messages_json = self.messages.copy()
#         messages_json.append({"role": "user", "content": query})
#         request_body = {
#             "model": self.model_name,
#             "messages": messages_json,
#             "top_p": self.top_p,
#             "stream": self.stream,
#         }
#         request_body_json = json.dumps(request_body)
#         self.request_body_json = request_body_json
#
#     def _res_json_loads(self, response):
#         if not self.stream:
#             res = response.get("choices", [{}])[0].get("message", "").get("content", "")
#             consume = response.get("usage", {}).get("total_tokens", 0)
#             return res, consume
#         else:
#             res = response.get("choices", [{}])[0].get("delta", "").get("content", "")
#             return res


# class DeepSeekChat(_ChatModel):
#     """
#     http://21.36.112.246:1025/v1/chat/completions
#     deepseek-qwen-32b
#     """
#
#     def __init__(self,
#                  llm_name=llm_deepseek_qwen_32b,
#                  url=url_deepseek_qwen_32b,
#                  host=None,
#                  authorization=None,
#                  model_name=llm_deepseek_qwen_32b,
#                  stream=False,
#                  session_id='999',
#                  messages=None,
#                  token_consume=0,
#                  temperature=temperature_llm,
#                  top_p=top_p_llm
#                  ):
#
#         super().__init__(llm_name, url, host, authorization, session_id, model_name, stream, messages, token_consume,
#                          temperature, top_p)
#         if messages is None:
#             messages = []
#         self.messages = messages
#
#     def _get_request_body(self, query: str) -> json:
#         messages_json = self.messages.copy()
#         messages_json.append({"role": "user", "content": query})
#         request_body = {
#             "model": self.model_name,
#             "messages": messages_json,
#             "temperature": self.temperature,
#             "top_p": self.top_p,
#             "stream": self.stream
#         }
#         request_body_json = json.dumps(request_body)
#         self.request_body_json = request_body_json
#
#     def _res_json_loads(self, response):
#         if not self.stream:
#             res = response.get("choices", [{}])[0].get("message", "").get("content", "")
#             consume = response.get("usage", {}).get("total_tokens", 0)
#             return res, consume
#         else:
#             res = response.get("choices", [{}])[0].get("delta", "").get("content", "")
#             return res


# class DeepSeek671b(_ChatModel):
#     """
#     curl http://10.144.48.55:8080/bxk0a4/v1/chat/completions
#     -H "Content-Type: application/json"
#     -H "Authorization:8s1n5jp2s9arubqst24xz37ocq8e1g4g"
#     -H "Host:msmp-llm.spdbbiz.com"
#     -d '{ "model": "deepseek-r1", "messages": [{"role": "user", "content": "讲一个笑话"}] }'
#     """
#
#     def __init__(self,
#                  llm_name=llm_deepseek_671b,
#                  url=url_deepseek_671b,
#                  host=host_deepseek_671b,
#                  authorization=authorization_deepseek_671b,
#                  model_name=llm_deepseek_671b,
#                  stream=False,
#                  session_id='999',
#                  messages=None,
#                  token_consume=0,
#                  temperature=temperature_llm,
#                  top_p=top_p_llm
#                  ):
#
#         super().__init__(llm_name, url, host, authorization, session_id, model_name, stream, messages, token_consume,
#                          temperature, top_p)
#         if messages is None:
#             messages = []
#         self.messages = messages
#
#     def _get_request_body(self, query: str) -> json:
#         messages_json = self.messages.copy()
#         messages_json.append({"role": "user", "content": query})
#         request_body = {
#             "model": self.model_name,
#             "messages": messages_json,
#             "temperature": self.temperature,
#             "top_p": self.top_p,
#             "stream": self.stream
#         }
#         request_body_json = json.dumps(request_body)
#         self.request_body_json = request_body_json
#
#     def _res_json_loads(self, response):
#         if not self.stream:
#             res = response.get("choices", [{}])[0].get("message", "").get("content", "")
#             consume = response.get("usage", {}).get("total_tokens", 0)
#             return res, consume
#         else:
#             res = response.get("choices", [{}])[0].get("delta", "").get("content", "")
#             return res
#
#
# class QwQ32BChat(_ChatModel):
#     """
#     curl http://10.144.48.55:8080/lmnukt/v1/chat/completions
#     -H "Host:msmp-llm.spdbbiz.com"
#     -H "Content-Type: application/json"
#     -H "Authorization:e9kb1utcfyjhkmq2ubdd8v50fpppvyr2"
#     -d '{"model": "QwQ-32B","messages": [{"role": "user","content": " 介绍一下北京"}],"stream": false,"top_p": 1.0}'
#     """
#
#     def __init__(self,
#                  llm_name=llm_qwq_32b,
#                  url=url_qwq_32b,
#                  host=host_qwq_32b,
#                  authorization=authorization_qwq_32b_token,
#                  model_name=llm_qwq_32b,
#                  stream=False,
#                  session_id='999',
#                  messages=None,
#                  token_consume=0,
#                  temperature=temperature_llm,
#                  top_p=top_p_llm
#                  ):
#
#         super().__init__(llm_name, url, host, authorization, session_id, model_name, stream, messages, token_consume,
#                          temperature, top_p)
#         if messages is None:
#             messages = []
#         self.messages = messages
#
#     def _get_request_body(self, query: str) -> json:
#         messages_json = self.messages.copy()
#         messages_json.append({"role": "user", "content": query})
#         request_body = {
#             "model": self.model_name,
#             "messages": messages_json,
#             "temperature": self.temperature,
#             "top_p": self.top_p,
#             "stream": self.stream
#         }
#         request_body_json = json.dumps(request_body)
#         self.request_body_json = request_body_json
#
#     def _res_json_loads(self, response):
#         if not self.stream:
#             res = response.get("choices", [{}])[0].get("message", "").get("content", "")
#             consume = response.get("usage", {}).get("total_tokens", 0)
#             return res, consume
#         else:
#             res = response.get("choices", [{}])[0].get("delta", "").get("content", "")
#             return res
#
#
# class Qwen3Chat(_ChatModel):
#     """
#     curl http://10.144.48.55:8080/lmnukt/v1/chat/completions
#     -H "Host:msmp-llm.spdbbiz.com"
#     -H "Content-Type: application/json"
#     -H "Authorization:e9kb1utcfyjhkmq2ubdd8v50fpppvyr2"
#     -d '{"model": "QwQ-32B","messages": [{"role": "user","content": " 介绍一下北京"}],"stream": false,"top_p": 1.0}'
#     """
#
#     def __init__(self,
#                  llm_name=llm_qwen3,
#                  url=url_qwen3,
#                  host=host_qwen3,
#                  authorization=authorization_qwen3,
#                  model_name=llm_qwen3,
#                  stream=False,
#                  session_id='999',
#                  messages=None,
#                  token_consume=0,
#                  temperature=temperature_llm,
#                  top_p=top_p_llm
#                  ):
#
#         super().__init__(llm_name, url, host, authorization, session_id, model_name, stream, messages, token_consume,
#                          temperature, top_p)
#         if messages is None:
#             messages = []
#         self.messages = messages
#
#     @staticmethod
#     def _extract_after_think_closing(s):
#         closing_tag = '</think>'
#         index = s.rfind(closing_tag)  # 查找最后一个出现的</think>
#         if index != -1:
#             return s[index + len(closing_tag):].strip()
#         else:
#             return s  # 如果没找到标签，返回空字符串
#     def _get_request_body(self, query: str) -> json:
#         messages_json = self.messages.copy()
#         messages_json.append({"role": "user", "content": query+'/no_think'})
#         request_body = {
#             "model": self.model_name,
#             "messages": messages_json,
#             "temperature": self.temperature,
#             "top_p": self.top_p,
#             "stream": self.stream
#         }
#         request_body_json = json.dumps(request_body)
#         self.request_body_json = request_body_json
#
#     def _res_json_loads(self, response):
#         if not self.stream:
#             res = response.get("choices", [{}])[0].get("message", "").get("content", "")
#             consume = response.get("usage", {}).get("total_tokens", 0)
#             return self._extract_after_think_closing(res), consume
#         else:
#             res = response.get("choices", [{}])[0].get("delta", "").get("content", "")
#             return res
#
# class Qwen332BChat(_ChatModel):
#     """
#     curl http://10.144.48.55:8080/lmnukt/v1/chat/completions
#     -H "Host:msmp-llm.spdbbiz.com"
#     -H "Content-Type: application/json"
#     -H "Authorization:e9kb1utcfyjhkmq2ubdd8v50fpppvyr2"
#     -d '{"model": "QwQ-32B","messages": [{"role": "user","content": " 介绍一下北京"}],"stream": false,"top_p": 1.0}'
#     """
#
#     def __init__(self,
#                  llm_name=llm_qwen3_32b,
#                  url=url_qwen3_32b,
#                  host=host_qwen3_32b,
#                  authorization=authorization_qwen3_32b,
#                  model_name=llm_qwen3_32b,
#                  stream=False,
#                  session_id='999',
#                  messages=None,
#                  token_consume=0,
#                  temperature=temperature_llm,
#                  top_p=top_p_llm
#                  ):
#
#         super().__init__(llm_name, url, host, authorization, session_id, model_name, stream, messages, token_consume,
#                          temperature, top_p)
#         if messages is None:
#             messages = []
#         self.messages = messages
#
#     @staticmethod
#     def _extract_after_think_closing(s):
#         closing_tag = '</think>'
#         index = s.rfind(closing_tag)  # 查找最后一个出现的</think>
#         if index != -1:
#             return s[index + len(closing_tag):].strip()
#         else:
#             return s  # 如果没找到标签，返回空字符串
#     def _get_request_body(self, query: str) -> json:
#         messages_json = self.messages.copy()
#         messages_json.append({"role": "user", "content": query+'/no_think'})
#         request_body = {
#             "model": self.model_name,
#             "messages": messages_json,
#             "temperature": self.temperature,
#             "top_p": self.top_p,
#             "stream": self.stream
#         }
#         request_body_json = json.dumps(request_body)
#         self.request_body_json = request_body_json
#
#     def _res_json_loads(self, response):
#         if not self.stream:
#             res = response.get("choices", [{}])[0].get("message", "").get("content", "")
#             consume = response.get("usage", {}).get("total_tokens", 0)
#             return self._extract_after_think_closing(res), consume
#         else:
#             res = response.get("choices", [{}])[0].get("delta", "").get("content", "")
#             return res
