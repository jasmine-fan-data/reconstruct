# -*- coding: utf-8 -*-

import sys
import binascii
from gmssl.sm4 import CryptSM4, SM4_DECRYPT


def sm4_decrypt_hex(cipher_hex: str, key_hex: str = "2e1e2fe96e71e943971e0cacc74e4fe8") -> str:
    key = binascii.unhexlify(key_hex)
    cipher = binascii.unhexlify(cipher_hex)
    crypt_sm4 = CryptSM4()
    crypt_sm4.set_key(key, SM4_DECRYPT)
    plain = crypt_sm4.crypt_ecb(cipher)
    pad_len = plain[-1]
    if pad_len < 16:
        plain = plain[:-pad_len]
    return plain.decode('utf-8')


if __name__ == "__main__":
    """
    测试用例：python3 sm4_decrypt_helper.py 2cdf676969c03b87f5a5a6c8bd918cdd
    """
    if len(sys.argv) < 2:
        sys.exit(1)
    cipher = sys.argv[1].strip()
    key = sys.argv[2] if len(sys.argv) > 2 else "2e1e2fe96e71e943971e0cacc74e4fe8"
    try:
        result = sm4_decrypt_hex(cipher, key)
        print(result)
    except Exception as e:
        print("", file=sys.stderr)
        sys.exit(1)