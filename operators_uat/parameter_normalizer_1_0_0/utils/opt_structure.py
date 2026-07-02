import json

import pandas as pd
from loguru import logger


def res2df(receive_code, excu_result):
    """
    查询结果转dataframe
    :param receive_code: 返回码
    :param excu_result: 执行结果
    :return: dataframe
    """
    receive_data = None
    for res_code, res_excu in zip(receive_code, excu_result):
        # 创建一个pandas DataFrame
        if res_code == 200 or res_code == 106 or res_code == 107:
            excu_result_json = json.loads(res_excu)
            receive_data_temp = excu_result_json['data']
            logger.info(f"receive_data_temp:{receive_data_temp}")
            if receive_data_temp and len(receive_data_temp) != 0:
                # 增强过滤：排除空字典
                receive_data_temp = [
                    sub_data for sub_data in receive_data_temp
                    if isinstance(sub_data, dict) and sub_data  # 排除空字典
                ]
                # receive_data_temp = [sub_data for sub_data in receive_data_temp if isinstance(sub_data, dict)]
                try:
                    # 转为表格结构
                    receive_data = pd.DataFrame(receive_data_temp)
                    # 填充 NaN 为 None
                    receive_data = receive_data.replace('NaN', None)
                    #　去除空列
                    for receive_data_col in receive_data.columns:
                        if receive_data[receive_data_col].isna().all() or receive_data[receive_data_col].eq('').all():
                            receive_data = receive_data.drop(columns=[receive_data_col],axis =1)
                    logger.info(f"receive_data:{receive_data}")
                except ValueError:
                    logger.warning("dataframe转换失败")
        # 获取最后结果
    return receive_data


def flatten_dict(data, num=0):
    def add_value(sub_d, key_name, n):
        for sd in sub_d:
            if key_name in sd.values():
                continue
            else:
                sd[f"对应名称{n}"] = key_name

    new_data = []
    num += 1
    if isinstance(data, dict):
        for key, sub_data in data.items():
            if isinstance(sub_data, dict):
                sub_data = flatten_dict(sub_data, num)
            if isinstance(sub_data, list):
                add_value(sub_data, key, num)
            new_data += sub_data
    else:
        new_data = data
    return new_data
