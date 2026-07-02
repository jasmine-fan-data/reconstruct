import base64
import json
import numpy as np
from Cryptodome.Cipher import AES
from Cryptodome.Util.Padding import unpad
# from log import loggers
from log import trace_log

@trace_log
def decrypt_license(license_str,aes_key = base64.b64decode("YOGzIwUprLGuknUriwkVyw==")):
    # 解码license
    try:
        b1 = base64.b64decode(license_str)
        cipher = AES.new(aes_key, AES.MODE_ECB)
        decrypted = unpad(cipher.decrypt(b1), AES.block_size, style="pkcs7")
        decoded_json = base64.b64decode(decrypted).decode("utf-8")
        decoded_dict = json.loads(decoded_json)
        return decoded_dict
    except Exception:
        # logger.error("decrypt_vector_retreve_license_failed")
        raise Exception("license解析失败,请填写正常的license")

# if __name__ =="__main__":
#     a = decrypt_license("nysyo+OHfp5HPzEqFnIIyPoq78bg2kmoGPigJlXHIpExzj50iSyjVv44ZCpnB3bLPntcHXo0C3QOEQKN9Ihc9/jHPYspDelSGW08XWeEwBhZi1IJcGRNFhjyfq1m03HnchUddj6hkMT2QBh/YPnJjQ==")
#     print(a)