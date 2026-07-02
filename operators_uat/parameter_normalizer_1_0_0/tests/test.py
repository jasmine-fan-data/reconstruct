import json

a = """[{\"where\": \"d:\\\\Users\\\\c-wus8\\\\Desktop\\\\问答组件项目相关文档\\\\【问答组件】code\\\\znwd_index_qa\\\\parameter_normalizer_1
_0_1\\\\index_qa_ke\\\\core.py:283\", \"type\": \"Exception\", \"msg\": \"license解析失败,请填写正常的license\", \"stack\": [\"Traceback (most recent call las
t):\\n\", \"  File \\\"d:\\\\Users\\\\c-wus8\\\\Desktop\\\\问答组件项目相关文档\\\\【问答组件】code\\\\znwd_index_qa\\\\parameter_normalizer_1_0_1\\\\index_qa
_ke\\\\utils\\\\decrypt_license.py\\\", line 13, in decrypt_license\\n    decrypted = unpad(cipher.decrypt(b1), AES.block_size, style=\\\"pkcs7\\\")\\n\", \"
 File \\\"D:\\\\python\\\\Py310\\\\lib\\\\site-packages\\\\Cryptodome\\\\Cipher\\\\_mode_ecb.py\\\", line 196, in decrypt\\n    raise ValueError(\\\"Data must
 be aligned to block boundary in ECB mode\\\")\\n\", \"ValueError: Data must be aligned to block boundary in ECB mode\\n\", \"\\nDuring handling of the above
exception, another exception occurred:\\n\\n\", \"Traceback (most recent call last):\\n\", \"  File \\\"d:\\\\Users\\\\c-wus8\\\\Desktop\\\\问答组件项目相关文
档\\\\【问答组件】code\\\\znwd_index_qa\\\\parameter_normalizer_1_0_1\\\\index_qa_ke\\\\core.py\\\", line 279, in normalizer_router\\n    scene_result = norma
lizer_func(items)\\n\", \"  File \\\"d:\\\\Users\\\\c-wus8\\\\Desktop\\\\问答组件项目相关文档\\\\【问答组件】code\\\\znwd_index_qa\\\\parameter_normalizer_1_0
_1\\\\index_qa_ke\\\\src\\\\cwfxkq_index\\\\cwfxkq_normalizer.py\\\", line 573, in batch_cwfxkq_normalize\\n    normalize_scene_result = [cwfxkq_normalize(que
ry_excutable_item) for query_excutable_item in query_excutable_items]\\n\", \"  File \\\"d:\\\\Users\\\\c-wus8\\\\Desktop\\\\问答组件项目相关文档\\\\【问答组
件】code\\\\znwd_index_qa\\\\parameter_normalizer_1_0_1\\\\index_qa_ke\\\\src\\\\cwfxkq_index\\\\cwfxkq_normalizer.py\\\", line 573, in <listcomp>\\n    norma
lize_scene_result = [cwfxkq_normalize(query_excutable_item) for query_excutable_item in query_excutable_items]\\n\", \"  File \\\"d:\\\\Users\\\\c-wus8\\\\Des
ktop\\\\问答组件项目相关文档\\\\【问答组件】code\\\\znwd_index_qa\\\\parameter_normalizer_1_0_1\\\\index_qa_ke\\\\src\\\\cwfxkq_index\\\\cwfxkq_normalizer.py\
\\", line 544, in cwfxkq_normalize\\n    function_args_list_new, index_dict_new, index_meter_dict_new, function_args_list_new_all = cwfxkq_param_std(\\n\", \"
  File \\\"d:\\\\Users\\\\c-wus8\\\\Desktop\\\\问答组件项目相关文档\\\\【问答组件】code\\\\znwd_index_qa\\\\parameter_normalizer_1_0_1\\\\index_qa_ke\\\\log.p
y\\\", line 76, in wrapper\\n    result = func(*args, **kwargs)\\n\", \"  File \\\"d:\\\\Users\\\\c-wus8\\\\Desktop\\\\问答组件项目相关文档\\\\【问答组件】cod
e\\\\znwd_index_qa\\\\parameter_normalizer_1_0_1\\\\index_qa_ke\\\\src\\\\cwfxkq_index\\\\cwfxkq_normalizer.py\\\", line 504, in cwfxkq_param_std\\n    item_n
ew, index_dict_new, index_meter_dict_new, item_all = param_std_string(emp_id, item, index_dict, chat_label,\\n\", \"  File \\\"d:\\\\Users\\\\c-wus8\\\\Deskto
p\\\\问答组件项目相关文档\\\\【问答组件】code\\\\znwd_index_qa\\\\parameter_normalizer_1_0_1\\\\index_qa_ke\\\\src\\\\cwfxkq_index\\\\cwfxkq_normalizer.py\\\"
, line 481, in param_std_string\\n    hy_id_list, hy_name_list = hy_stand(emp_id, function_args_new[\\\"hy_name\\\"], chat_label, vector_store, embedding_serv
ice, index_config)\\n\", \"  File \\\"d:\\\\Users\\\\c-wus8\\\\Desktop\\\\问答组件项目相关文档\\\\【问答组件】code\\\\znwd_index_qa\\\\parameter_normalizer_1_
0_1\\\\index_qa_ke\\\\src\\\\cwfxkq_index\\\\cwfxkq_normalizer.py\\\", line 431, in hy_stand\\n    hy, hy_id = retrieve_org(emp_id, hy_name, r'extra:\\\"knowl
edge_type\\\\\\\"\\\\: \\\\\\\"HY\\\"', vector_store, embedding_service, index_config)\\n\", \"  File \\\"d:\\\\Users\\\\c-wus8\\\\Desktop\\\\问答组件项目相关
文档\\\\【问答组件】code\\\\znwd_index_qa\\\\parameter_normalizer_1_0_1\\\\index_qa_ke\\\\utils\\\\logger_config.py\\\", line 15, in wrapper\\n    result = fu
nc(*args, **kwargs)\\n\", \"  File \\\"d:\\\\Users\\\\c-wus8\\\\Desktop\\\\问答组件项目相关文档\\\\【问答组件】code\\\\znwd_index_qa\\\\parameter_normalizer_1
_0_1\\\\index_qa_ke\\\\src\\\\Hybase_retrieve_func.py\\\", line 420, in retrieve_org\\n    res = Hybase_retrieve(emp_id, org_name, filter_expr, retrieve_n, ve
ctor_store, embedding_service, index_config=index_config)\\n\", \"  File \\\"d:\\\\Users\\\\c-wus8\\\\Desktop\\\\问答组件项目相关文档\\\\【问答组件】code\\\\z
nwd_index_qa\\\\parameter_normalizer_1_0_1\\\\index_qa_ke\\\\log.py\\\", line 76, in wrapper\\n    result = func(*args, **kwargs)\\n\", \"  File \\\"d:\\\\Use
rs\\\\c-wus8\\\\Desktop\\\\问答组件项目相关文档\\\\【问答组件】code\\\\znwd_index_qa\\\\parameter_normalizer_1_0_1\\\\index_qa_ke\\\\src\\\\Hybase_retrieve_fu
nc.py\\\", line 134, in Hybase_retrieve\\n    credentials = decrypt_license(license_str)\\n\", \"  File \\\"d:\\\\Users\\\\c-wus8\\\\Desktop\\\\问答组件项目相
关文档\\\\【问答组件】code\\\\znwd_index_qa\\\\parameter_normalizer_1_0_1\\\\index_qa_ke\\\\utils\\\\decrypt_license.py\\\", line 19, in decrypt_license\\n
 raise Exception(\\\"license解析失败,请填写正常的license\\\")\\n\", \"Exception: license解析失败,请填写正常的license\\n\"]}]"""

print(json.loads(a))