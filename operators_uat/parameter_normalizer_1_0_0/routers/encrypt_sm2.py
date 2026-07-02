import base64

from fastapi import APIRouter, Request
from gmssl import sm2
from loguru import logger

from conf.all_params import mysql_pub_key, mysql_pri_key

router = APIRouter()

public_key, private_key = (mysql_pub_key, mysql_pri_key)
# 生成SM2对象
sm2_crypt = sm2.CryptSM2(private_key=private_key, public_key=public_key)


@router.post("/encrypt_python_sm2")
async def encrypt_python_sm2(request: Request):
    input_json = await request.json()
    data = input_json['data']
    encrypted_data_base64 = []
    try:
        # 对原始消息进行Base64编码
        data_encode = data.encode()
        data_encode_base64 = base64.b64encode(data_encode)
        # 加密
        encrypted_data = sm2_crypt.encrypt(data_encode_base64)
        # 对加密结果进行Base64编码
        encrypted_data_base64 = base64.b64encode(encrypted_data)

    except Exception as e:
        logger.warning(f"加密报错信息：{e}")
        encrypted_data_base64 = e
    finally:
        return {"res": encrypted_data_base64}
