import json
from datetime import datetime

import pandas as pd


def excel2dict(milvus_storage, milvus_storage_list):
    for i, row in milvus_storage.iterrows():
        cur_info = {
            'statis_dt': row['日期'],
            'knowledge_type': row['知识类型'],
            'doc_id': row['文档编号'],
            'doc_name': row['文档名称'],
            'is_valid': row['是否有效'],
            'label_1_name': row['场景一级分类'],
            'label_1_id': row['场景一级编号'],
            'label_2_name': row['场景二级分类'],
            'label_2_id': row['场景二级编号'],
            'label_3_name': row['场景三级分类'],
            'label_3_id': row['场景三级编号'],
            'label_4_name': row['场景四级分类'],
            'label_4_id': row['场景四级编号'],
            'knowledge_id': row['知识编号'],
            'knowledge_content': row['知识内容'],
            'knowledge_sup': row['知识补充'],
            'knowledge_scope': row['知识口径'],
            'search_method': row['查询方式'],
            'data_source': row['数据来源'],
            'dep_name': row['主管部门'],
            'backup_field1': row['备用字段1'],
            'backup_field2': row['备用字段2'],
            'backup_field3': row['备用字段3'],
            'backup_field4': row['备用字段4'],
            'backup_field5': row['备用字段5'],
        }
        milvus_storage_list.append(cur_info)


def knowledge_data(excel_path):
    milvus_storage_list = []
    milvus_test = []
    knowledge_base = "指标知识问答应用"
    scene = "index_knowledge_qa"
    milvus_storage = pd.read_excel(io=excel_path, dtype=str)
    milvus_storage.fillna('', inplace=True)
    excel2dict(milvus_storage, milvus_storage_list)

    for i, item in enumerate(milvus_storage_list):
        cur_info = {
            "knowledge_base": knowledge_base,
            "scene": scene,
            "content_no": str(i + 1),
            "doc_no": item['doc_id'],
            "content": item['knowledge_content'],
            "metadata": item
        }
        cur_info_json = json.dumps(cur_info, ensure_ascii=False)
        milvus_test.append(cur_info_json)

    milvus_storage_index_alter_list = []
    milvus_storage_index_alter = pd.read_excel(io=excel_path, dtype=str)
    milvus_storage_index_alter = milvus_storage_index_alter.query('知识类型=="INDEX"')
    milvus_storage_index_alter = milvus_storage_index_alter[pd.notna(milvus_storage_index_alter["知识补充"])]
    milvus_storage_index_alter["知识补充"] = milvus_storage_index_alter["知识补充"].str.split(';')
    milvus_storage_index_alter = milvus_storage_index_alter.explode("知识补充").reset_index(drop=True)
    milvus_storage_index_alter["文档编号"] += '_ALTER'
    milvus_storage_index_alter.fillna('', inplace=True)

    excel2dict(milvus_storage_index_alter, milvus_storage_index_alter_list)

    now_len = len(milvus_test)
    for i, item in enumerate(milvus_storage_index_alter_list):
        cur_info = {
            "knowledge_base": knowledge_base,
            "scene": scene,
            "content_no": str(now_len + i + 1),
            "doc_no": item['doc_id'],
            "content": item['knowledge_sup'],
            "metadata": item
        }
        cur_info_json = json.dumps(cur_info, ensure_ascii=False)
        milvus_test.append(cur_info_json)

    # 获取当前日期并格式化
    formatted_date = datetime.now().strftime('%Y%m%d')

    with open(f'data/knowledge_data/INDEX_KNOWLEDGE_QA_BUILD_{formatted_date}.txt', 'w', encoding='utf-8') as f:
        # 遍历列表中的每个元素，并将其写入文件
        len_list = len(milvus_test)
        for i, item in enumerate(milvus_test):
            if i < len_list - 1:
                f.write("%s!^\n" % item)
            else:
                f.write("%s!^" % item)

    print("已生成")


if __name__ == "__main__":
    import os

    os.chdir("../")
    excel_path = "data/向量数据库加载内容0722.xlsx"
    knowledge_data(excel_path)
