# import pymysql
import base64
# from pymysql.cursors import DictCursor
import json
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

def decrypt_license(license_b64: str) -> dict:
    """
    使用 AES-ECB 模式解密 License 字符串
    Args:
        license_b64: Base64 编码的加密 License 字符串
    """
    aes_key_base64 = "YOGzIwUprLGuknUriwkVyw=="
    try:

        b1 = base64.b64decode(trs_params["license"]) # 解码 License 字符串
        aes_key = base64.b64decode(aes_key_base64) # 解码 AES 密钥
        cipher = AES.new(aes_key, AES.MODE_ECB) #初始化 AES 解密器
        # 执行解密并去除填充
        decrypted = unpad(cipher.decrypt(b1), AES.block_size, style="pkcs7") 
        decoded_json = base64.b64decode(decrypted).decode("utf-8")
        decoded_dict = json.loads(decoded_json)
        return result_dict
        
    except Exception as e:
        raise ValueError(f"License 解密失败: {str(e)}") from e

def execute_query(goldendb_config, sql):
    """
    核心查询函数：根据参数连接数据库，执行 SQL，返回结果字典。
    """

    try:
        # decoded_password = decrypt_license(goldendb_config['password'])
        
        # conn = pymysql.connect(
        #     host=goldendb_config['host'],
        #     port=goldendb_config['port'],
        #     user=goldendb_config['user'],
        #     password=decoded_password,
        #     database=goldendb_config['database'],
        #     charset="utf8mb4",
        #     cursorclass=DictCursor
        # )

        
        # with conn.cursor() as cursor:
        #     cursor.execute(query)
        #     rows = cursor.fetchall()
        #     rowcount = cursor.rowcount

        #     columns = [desc[0] for desc in cursor.description] if cursor.description else []

        #     # 将每行转换为字典
        #     result_rows = [dict(zip(columns, row)) for row in rows]
        

        # return { 
        #     "rows": json.dumos(result_rows),
        #     "rowCount": rowcount
        #     }
        

        # return {
        #     "rows": "[{\"id\": 101, \"name\": \"Alice\", \"salary\": 95000}, {\"id\": 102, \"name\": \"Bob\", \"salary\": 88000}]",
        #     "rowCount": 2
        # }
        
        return {
            "rows": json.dumps([
                {"id": 101, "name": "Alice", "salary": 95000}, 
                {"id": 102, "name": "Bob", "salary": 88000}
            ]),
            "rowCount": 2
        }



    except Exception as e:
        logger.exception("execute_query failed")
        raise e

    # finally:
    #     conn.close()
    

