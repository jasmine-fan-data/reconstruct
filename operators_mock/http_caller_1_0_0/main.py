from log import logger
from core import http_request
from response import ResponseCode, ResponseMessage
import json

def run(inputs):
    """
    主入口函数：发送 HTTP 请求，返回标准格式的响应。
    """
    url = inputs.get('url')
    headers = inputs.get('headers') or {}
    data = inputs.get('data') or {}
    method = inputs.get('method', 'POST')

    try:
        # 输入校验
        if not url:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {}
            }
        
        
        if headers:
            try:
                # 尝试将 JSON 字符串解析为字典
                parsed_headers = json.loads(headers)
                if not isinstance(parsed_headers, dict):
                    raise ValueError("headers必须为字典")
            except Exception:
                logger.warning("解析headers失败, 返回空字典")
                parsed_headers = {}


        # 调用核心逻辑
        result = http_request(url, method,  parsed_headers, data)

        # 成功返回
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": result
        }

    except Exception as e:
        # 记录异常堆栈
        logger.exception("run() 函数执行异常")
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": ResponseMessage.BUSINESS_FAIL,
            "data": {}
        }


if __name__ == '__main__':

    demo_input = {
        "url": "https://httpbin.org/post",
        "headers": """{
            \"Content-Type\": \"application/json\",
            \"User-Agent\": \"MyApp/1.0\"
        }""",
        "body": "{\"name\": \"test\", \"value\": 123}",
        "method": "POST"
    }

    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))

