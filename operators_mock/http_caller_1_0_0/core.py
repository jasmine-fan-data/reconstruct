import requests
from typing import Dict, Any, Optional

def http_request(
    url: str, 
    method: str, 
    headers: Optional[Dict[str, str]], 
    body: Optional[str]) -> Dict[str, Any]:
    """
    发送 HTTP 请求。
    """  
    try:
        # response = requests.request(
        #     method=method.upper(), 
        #     url=url, 
        #     headers=headers, 
        #     data=data,
        #     timeout=60)

        # total_time = response.elapsed.total_seconds()

        # response_size = len(response.content)

        # return {
        #     'status_code': response.status_code,
        #     'content': response.text,
        #     'total_time': total_time,
        #     'response_size': response_size
        # }

        return {
            "status": 200,
            "result": "{\n  \"args\": {}, \n  \"data\": \"{\\\"name\\\": \\\"test\\\", \\\"value\\\": 123}\", \n  \"files\": {}, \n  \"form\": {}, \n  \"headers\": {\n    \"Content-Type\": \"application/json\", \n    \"User-Agent\": \"MyApp/1.0\", \n    ...\n  }, \n  \"json\": {\n    \"name\": \"test\", \n    \"value\": 123\n  }, \n  \"url\": \"https://httpbin.org/post\"\n}\n",
            "total_time": 0.234,
            "response_size": 408    
        }

    
    except Exception as e:
        logger.exception("http_request_failed")
        raise e
    