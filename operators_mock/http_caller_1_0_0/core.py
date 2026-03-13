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
            'status_code': 200,
            'content': '123',
            'total_time': 10,
            'response_size': 100
        }
    
    except Exception as e:
        logger.exception("http_request_failed")
        raise e
    