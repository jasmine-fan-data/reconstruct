import base64
import docx
import json
import openpyxl
import os
import pandas as pd
import re
import requests
import time
from openpyxl.utils import get_column_letter
from pprint import pprint
from tqdm import tqdm, trange
from pandas import json_normalize
import pandas as pd
import logging
from langchain_text_splitters import RecursiveCharacterTextSplitter
import shutil
from tenacity import retry, stop_after_attempt, retry_if_exception_type, wait_fixed
import random
import uuid

os.environ['TZ'] = 'Asia/Shanghai'
time.tzset()
# sfs配置
# 测试
base_url = "https://kep.spdb.com/llmops/llm/kep-uat-llmops/tenants/kep-uat-assets/gateway"
sfs_headers = {
    "accept": "application/json",
    "Authorization": "Bearer eyJhbGciOiJIUzUxMiIsInR5cCI6IkpXVCJ9.eyJleHAiOjQ4MDk5ODIwNzUsImlhdCI6MTY1NjM4MjA3NSwicm9sZXMiOiJbXCJTT1BIT05fQURNSU5cIixcImFkbWluXCIsXCJST0xFX0FETUlOXCJdIiwic2NvcGUiOiJleHRlcm5hbCIsInVzZXJuYW1lIjoidGhpbmdlciJ9.NAl4iMaAwMiiFRdc35pRRjdyZYzFuJvJMd9lnvz8M3xDzj8ThtokDXqFVE6SXG0vwe20UMwJtpfZJEhvfYgjHQ"
}
# # 生产
# base_url = "https://kep.spdb.com/llmops/llm/kep-llmops/tenants/kep-assets/gateway"
# sfs_headers = {
#     "accept": "application/json",
#     "Authorization": "Bearer eyJhbGciOiJIUzUxMiIsInR5cCI6IkpXVCJ9.eyJleHAiOjQ4OTcwMTY1MjMsImlhdCI6MTc0MzQxNjUyMywiaXNzIjoiIiwicm9sZXMiOiJbXSIsInNjb3BlIjoiZXh0ZXJuYWwiLCJzdWIiOiIiLCJ1c2VybmFtZSI6ImtscCJ9.6qvaABln9jmZ-tvRZs9sZxXkrgZ-dwBjdKWASfTZvaIBK0UfD-GuomM-tLGh657kxhMOsOVtwQArL1IOWVlQqA"
# }

# 大模型配置
# 测试
qwen72b_gen_url = 'http://10.144.48.55:8080/09t2ly/v1/chat/completions'
qwen72b_headers = {"Host": "msmp-llm.spdbbiz.com", "Authorization": "c7cm48uo238l9v07j6fuqh3i8dp94d7t"}
deepseek32b_gen_url = 'http://10.144.48.55:8080/dcaf3h/v1/chat/completions'
deepseek32b_headers = {"Host": "msmp-llm.spdbbiz.com", "Authorization": "tai4cxw09l415dorj3pvrr59u26z88kh"}
# 生产
# qwen72b_gen_url = 'http://21.12.144.154:30502/09t2ly/v1/chat/completions'
# qwen72b_headers = {"Host": "msmp-llm.spdbbiz.com", "Authorization": "rwb4xmc9rwezwtgyet0v6okcniqh716a"}
# deepseek32b_gen_url = 'http://21.12.144.154:30502/dcaf3h/v1/chat/completions'
# deepseek32b_headers = {"Host": "msmp-llm.spdbbiz.com", "Authorization": "jzo4he20rjrxjhjvisyzjvm8bcdc9y60"}
# deepseek671b_gen_url = 'http://21.12.144.154:30502/bxk0a4/v1/chat/completions'
# deepseek671b_headers = {"Host": "msmp-llm.spdbbiz.com", "Authorization": "s8p4sz1nskikp9zu2elnl3ck9q4wjv7n"}

#切分策略配置
MAX_CONTENT_LEN = 1365

# 元信息策略配置
default_dict_nozd = {
    "scene": "knowledge_merge_qa",
    "knowledge_base": "knowledge_merge_qa_kb",
    "field": "",
    "1stlabel": "",
    "2ndlabel": "",
    "2ndlabelid": "",
    "3rdlabel": "",
    "4thlabel": "",
    "dept": "",
    "is_valid": 1,
    "main_dept": "",
    "nameid": "",
    "no": "",
    "noid": "",
    "type": "",
    "field": ""
}
force_key_list_nozd = []

default_dict_zd = {
    "scene": "knowledge_merge_qa",
    "knowledge_base": "knowledge_merge_qa_kb",
    "field": "",
    "1stlabel": "",
    "2ndlabel": "",
    "2ndlabelid": "",
    "3rdlabel": "",
    "4thlabel": "",
    "dept": "",
    "is_valid": 1,
    "main_dept": "",
    "name": "",
    "nameid": "",
    "no": "",
    "noid": "",
    "type": ""
}


force_key_list_zd = ["name"]

def get_file_list(url):
    # 获取相对路径下文件列表（此处默认一批文件小于五千个）
    path = url #"测试-知识加工"
    url = sfs_path_parse(base_url,url,"view")
    # print(url)
    # &pageNumber=1&pageSize=15
    response = requests.get(url=url, headers=sfs_headers,verify=False)
    if response.status_code == 200:
        # print(1)
        # result = [ f for f in response.json()['list'] if (f['isDir'] != True)&((f['name'].endswith(".txt"))|(f['name'].endswith(".xls"))|(f['name'].endswith(".xlsx")))]
        result = [ f for f in response.json()['list'] if (f['isDir'] != True)&((f['name'].endswith(".docx")))]
    else:
        # print(2)
        result = {"error": f"【error occured when find files in sfs】:\nwith response text:{response.text}"}
    return result

# 测试
def sfs_path_parse(base_url,sfs_rel_path,function):
    # 分类映射相对路径到sfs请求路径，上传需要单独配置
    if function == "upload":
        result_url = f"{base_url}/datamgr/api/v1/datamgr/file?project_id=assets&tenantId=kep-assets&clusterId=default"
        return result_url
    elif function == "download":
        result_url = f"{base_url}/datamgr/api/v1/datamgr/file?project_id=assets&tenantId=kep-assets&clusterId=default&path=corpus/{sfs_rel_path}"
        return result_url
    elif function == "view":
        result_url = f"{base_url}/resource/api/files/nfs/folderFilePage?project_id=assets&tenantId=kep-assets&clusterId=default&path={sfs_rel_path}&location=tenants%2Fkep-uat-assets%2Fprojs%2Fassets%2Fcorpus&pageNumber=1&pageSize=15"
        return result_url

# # 生产
# def sfs_path_parse(base_url,sfs_rel_path,function):
#     # 分类映射相对路径到sfs请求路径，上传需要单独配置
#     if function == "upload":
#         result_url = f"{base_url}/datamgr/api/v1/datamgr/file?project_id=assets&tenantId=kep-assets&clusterId=default"
#         return result_url
#     elif function == "download":
#         result_url = f"{base_url}/datamgr/api/v1/datamgr/file?project_id=assets&tenantId=kep-assets&clusterId=default&path=corpus/{sfs_rel_path}"
#         return result_url
#     elif function == "view":
#         result_url = f"{base_url}/resource/api/files/nfs/folderFilePage?project_id=assets&tenantId=kep-assets&clusterId=default&path={sfs_rel_path}&location=tenants%2Fkep-assets%2Fprojs%2Fassets%2Fcorpus&pageNumber=1&pageSize=500"
#         return result_url

def download_files_from_sfs(download_sfs_dir,file_list,temp_dir):
    # 从sfs中批量下载文件到临时文件夹
    # # print(download_sfs_dir,file_list,temp_dir)
    result_file_path_list = []
    for file_name_dict in file_list:
        file_name = file_name_dict["name"]
        sfs_rel_path = file_name_dict["path"]
        url = sfs_path_parse(base_url,sfs_rel_path,"download")
        local_path = os.path.join(temp_dir,file_name)
        # # print(url,sfs_headers)
        response = requests.get(url=url, headers=sfs_headers,verify=False,stream=True)
        if response.status_code == 200:
            with open(local_path,'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            # # print("文件下载成功:", local_path)
            result_file_path_list.append(local_path)
        else:
            print(f"下载失败，状态码: {response.status_code}, 错误信息: {response.text}")
    # print(f"本次任务需下载{len(file_list)}个文件，实际下载{len(result_file_path_list)}个文件")
    return result_file_path_list
        
def upload_file_to_sfs(local_file,sfs_path,base_url):
    # 单个上传文件到sfs
    url = f"{base_url}/datamgr/api/v1/datamgr/file?project_id=assets&tenantId=kep-uat-assets&clusterId=default"
    with open(local_file, "rb") as f:
        files = {"testfile": f}
        data = {"location": f"corpus/{sfs_path}"}
        response = requests.post(url, headers=sfs_headers, files=files,data=data,verify=False)
    if response.status_code == 200:
        return response.json(), 200
    else:
        return response.text, response.status_code

class ModelError(Exception):
    def __init__(self,message="model error: not supported model"):
        super().__init__(message)

#文档切分
class paragraph_cutter:
    def __init__(self):
        self.zh_num = [
            '一', '二', '三', '四', '五', '六', '七', '八', '九', '十',
            '十一', '十二', '十三', '十四', '十五', '十六', '十七', '十八', '十九', '二十',
            '二十一', '二十二', '二十三', '二十四', '二十五', '二十六', '二十七', '二十八', '二十九', '三十', '三十一',
            '三十二',
            '三十三', '三十四', '三十五', '三十六', '三十七', '三十八', '三十九', '四十', '四十一', '四十二', '四十三',
            '四十四',
            '四十五', '四十六', '四十七', '四十八', '四十九', '五十', '五十一', '五十二', '五十三', '五十四', '五十五',
            '五十六',
            '五十七', '五十八', '五十九', '六十', '六十一', '六十二', '六十三', '六十四', '六十五', '六十六', '六十七',
            '六十八',
            '六十九', '七十', '七十一', '七十二', '七十三', '七十四', '七十五', '七十六', '七十七', '七十八', '七十九',
            '八十',
            '八十一', '八十二', '八十三', '八十四', '八十五', '八十六', '八十七', '八十八', '八十九', '九十', '九十一',
            '九十二',
            '九十三', '九十四', '九十五', '九十六', '九十七', '九十八', '九十九']

        self.circle_num = ['①', '②', '③', '④', '⑤', '⑥', '⑦', '⑧', '⑨']

        self.title_prefix_list = [
            # r'\d+\.\d+\.\d+(?!\.)',
            # r'\d+\.\d+(?!\.)',

            # r'\d*\.(?!\d)',
            # r'\(\d*\)',
            # r'（\d+）',
            # r'\d+\)',
            # r'\d+）',
            # r'\(' + r'(?:' + r'|'.join(self.zh_num) + r')' + r'\)',
            # r'(?:' + r'|'.join(self.zh_num) + r')' + r'\)',
            # r'（' + r'(?:' + r'|'.join(self.zh_num) + r')' + r'）',
            # r'(?:' + r'|'.join(self.zh_num) + r')' + r'）',
            # r'\d、',

            # r'第' + r'(?:' + r'|'.join(self.zh_num) + r')' + r'章',
            # r'第' + r'(?:' + r'|'.join(self.zh_num) + r')' + r'节',
            # r'第' + r'(?:' + r'|'.join(self.zh_num) + r')' + r'条',
            # r'第' + r'\d' + r'章',
            # r'第' + r'\d' + r'节',
            # r'第' + r'\d' + r'条',

            # r'(?:' + r'|'.join(self.circle_num) + r')',

            # r'\d\n',
            r'(?:' + r'|'.join(self.zh_num) + r')、',
            r'\d+\.\d+(?!\d\.|\.)'
        ]

        for i in range(len(self.title_prefix_list)):
            self.title_prefix_list[i] = r'^' + self.title_prefix_list[i]

        self.title_prefix = r'(' + r'|'.join(self.title_prefix_list) + r')'

    def get_cutted_paragraphs(self, doc_obj, file_name):
        # paragraph_list = [p for p in doc_obj.paragraphs]

        # # 切分文章
        # episode_group = []  # 文章列表(文档内一般含有多篇文章)
        # cur_episode = []
        # for paragraph in paragraph_list:
        #     if re.search(pattern=r'^附{0,1}件[\d一二三四]{0,1}.*[:：] *$', string=paragraph.text):
        #         episode_group.append(cur_episode)
        #         cur_episode = []
        #     else:
        #         cur_episode.append(paragraph)
        # episode_group.append(cur_episode)

        # # print(episode_group)
        # # 获取文章标题、标题对应内容
        # title_list, content_list = self._get_title_content_list(episode_group)
        # # print(title_list)
        # # print(content_list)

        title_list = [file_name.replace('.docx', '').strip()]
        content = ''
        flag = False
        index = 0
        for i, p in enumerate(doc_obj.paragraphs):
            if p.text.strip().startswith('一、'):
                index = i
        for p in doc_obj.paragraphs[index:]:
            content = content + p.text + '\n'
        # for p in doc_obj.paragraphs:
        #     content = content + p.text + '\n'
        content_list = [content]
        # 切分段落
        title_content_list = [(t, e) for t, e in zip(title_list, content_list)]
        cut_slices = []
        for title, content in title_content_list:
            if not title and (not content):
                continue
            
            title = title.replace('/', '_')
            title = title.replace('\n', '')
            title = title.replace('\t', '')
            
            cut_slices += self._get_cutted_str(content, [title])


            if '附件' or '附则' in title:
                continue
            if not title:
                continue

            # try:
            #     with open(os.path.join(save_dir, title + '.txt'), 'w', encoding='utf-8') as f:
            #         for slice in self._get_cutted_str(content, [title]):
            #             f.write('|'.join(slice[0]) + '|' + slice[1].replace('\n', ' '))
            #             f.write('\n')
            # except:
            #     pass
        # # print(cut_slices)
        # 段落拼接
        # res = ['|'.join(slice[0]) + '|' + slice[1] + '\n' for slice in cut_slices]
        res = ['|'.join(slice[0]) + '|' + slice[1] + '\n' for slice in cut_slices]

        return res

    def get_cutted_paragraphs_with_list(self, text_list, file_name="@@!.docx"):
        title_list = [file_name.replace('.docx', '').strip()]
        content = ''
        flag = False
        index = 0
        for i, p in enumerate(text_list):
            if p.strip().startswith('一、'):
                index = i
        for p in text_list[index:]:
            content = content + p + '\n'
        # for p in doc_obj.paragraphs:
        #     content = content + p.text + '\n'
        content_list = [content]
        # print("first_cut_content_list",content_list)
        # 切分段落
        title_content_list = [(t, e) for t, e in zip(title_list, content_list)]
        cut_slices = []
        for title, content in title_content_list:
            if not title and (not content):
                continue
            cut_slices += self._get_cutted_str(content, [title])

            title = title.replace('/', '_')
            title = title.replace('\n', '')
            title = title.replace('\t', '')

            if '附件' or '附则' in title:
                continue
            if not title:
                continue

            # try:
            #     with open(os.path.join(save_dir, title + '.txt'), 'w', encoding='utf-8') as f:
            #         for slice in self._get_cutted_str(content, [title]):
            #             f.write('|'.join(slice[0]) + '|' + slice[1].replace('\n', ' '))
            #             f.write('\n')
            # except:
            #     pass
        # # print(cut_slices)
        # 段落拼接
        # res = ['|'.join(slice[0]) + '|' + slice[1] + '\n' for slice in cut_slices]
        res = [{"title":'|'.join(slice[0]),"content":slice[1]} for slice in cut_slices]

        return res

    def _get_cutted_str(self, block_str, upper_title_list):
        """递归切分block_str至长度满足要求"""
        cut_slices = []
        # print(block_str, upper_title_list)
        cur_upper_title_list = [e for e in upper_title_list]
        first_patt = self._get_first_match_patt(block_str)
        # 若无标题，则视为最终模块
        if not block_str:
            return [(cur_upper_title_list[:-1], self.clean_text(cur_upper_title_list[-1]))]
        if not first_patt:
            return [(cur_upper_title_list, self.clean_text(block_str))]
        # 若有标题，递归切分至最终模块，同时在title_list中加入子标题

        inside_title, blocks = self._split_block_new(first_patt, block_str)

        for prefix, block in blocks:
            block_lines = block.split('\n')
            subtitle = prefix + block_lines[0]
            content = '\n'.join(block_lines[1:])

            if inside_title:
                cut_slices += self._get_cutted_str(content, cur_upper_title_list + [inside_title, subtitle])
            else:
                cut_slices += self._get_cutted_str(content, cur_upper_title_list + [subtitle])

        return cut_slices

    def _process_previous_title_block_window(self, cut_slices, cur_upper_title_list, title_window, block_window,
                                             title_block_window, title_block_window_str):
        if not block_window:
            return
        if 1 == len(title_block_window):
            cut_slices.append((cur_upper_title_list[0] if len(cur_upper_title_list) > 0 else '',
                               ' '.join(cur_upper_title_list + title_window), block_window))
        elif len(title_block_window) > 1:
            cut_slices.append((cur_upper_title_list[0] if len(cur_upper_title_list) > 0 else '',
                               ' '.join(cur_upper_title_list), [title_block_window_str]))

    def _get_cutted_str_without_title(self, s_without_title, upper_title_list):
        """
        将 s_without_title 作为无title文本切分
        """
        sents = re.sub(r' +', ' ', s_without_title)
        if len(sents) <= MAX_PARAGRAPH_LEN:
            return [(upper_title_list[0] if len(upper_title_list) > 0 else '',
                     ' '.join(upper_title_list), [sents])]

        sents_list = [e for e in re.split('\n', sents) if e]
        seg_list = []
        cur_seg = ''
        for sent in sents_list:
            if len(sent) > MAX_PARAGRAPH_LEN:
                sent = sent[:MAX_PARAGRAPH_LEN]
                seg_list.append(sent)
                continue

            if len(cur_seg) <= MAX_PARAGRAPH_LEN and len(cur_seg + '\n' + sent) > MAX_PARAGRAPH_LEN:
                seg_list.append(cur_seg)
                cur_seg = sent
                continue
            elif len(cur_seg) <= MAX_PARAGRAPH_LEN and len(cur_seg + '\n' + sent) <= MAX_PARAGRAPH_LEN:
                cur_seg = cur_seg + '\n' + sent

        return [(upper_title_list[0] if len(upper_title_list) > 0 else '', ' '.join(upper_title_list), [seg]) for seg in
                seg_list]

    def _split_block(self, patt, block_str):
        """
        用patt切分block_str
        """

        # 按patt切分（包含切分点）
        blocks = re.split(pattern=r'(' + patt + r')', string=block_str, flags=re.M)
        res_blocks = []
        prefix = ''
        for i in range(len(blocks)):
            block = blocks[i]

            if not block:
                continue
            try:
                if re.match(patt, block):
                    if not prefix:
                        prefix = block
                    else:
                        res_blocks.append(prefix)
                        prefix = block
                else:
                    res_blocks.append(prefix + block)
                    prefix = ''
            except Exception as e:
                # print(blocks)
                raise e

        # 区分标题和内容（或无标题、无内容）
        res = []
        for block in res_blocks:
            para_list = block.split('\n')

            if 1 == len(para_list):
                res.append(('', block))
            elif len(para_list[0]) > 30:
                res.append(('', block))
            else:
                res.append((para_list[0], '\n'.join(para_list[1:])))

        result = []
        for t, c in res:
            content = re.sub(r'\n{1,}', '\n', c)
            result.append((t, content))

        return result

    def _split_block_new(self, patt, block_str):
        """
        用patt切分block_str
        """
        # 按patt切分（包含切分点）
        res_blocks = []
        blocks = re.split(pattern=r'(' + patt + r')', string=block_str, flags=re.M)

        blocks_head = blocks[0]
        if blocks_head.endswith('\n'):
            blocks_head = blocks_head[:-1]
        title = [title.strip() for title in blocks_head.split('\n') if title.strip()]
        title = ''.join(title)
        # title = blocks_head.split('\n')[-1]

        cur_subtitle_content_pair = []
        for i in range(1, len(blocks)):
            block = blocks[i]

            if not cur_subtitle_content_pair:
                cur_subtitle_content_pair.append(block)
            elif len(cur_subtitle_content_pair) == 1:
                cur_subtitle_content_pair.append(block)
                res_blocks.append((cur_subtitle_content_pair[0], cur_subtitle_content_pair[1]))
                cur_subtitle_content_pair = []

        return title, res_blocks

    def _get_first_match_patt(self, string):
        """获取string中第一个出现的标题模式"""
        match_res = re.search(pattern=self.title_prefix, string=string, flags=re.M)
        if match_res:
            matched = match_res.group(0)
            for prefix in self.title_prefix_list:
                temp_match = re.search(prefix, string, flags=re.M)
                if temp_match and temp_match.group(0) == matched:
                    return prefix
        else:
            return None

    def _get_title_content_list(self, episode_group):
        title_list = []
        content_list = []
        for episode in episode_group:
            start = False  # 标题是否已经开始
            title = ''
            pre_size = 0  # 上一个段落的字号

            paragraph_idx = 0
            for i in range(len(episode)):
                p = episode[i]
                paragraph_idx = i

                if 0 == len(p.runs) and start:
                    break
                if 0 == len(p.runs) and not start:
                    continue
                cur_size = p.runs[0].font.size
                if start and (
                        not p.text or (re.search(pattern=self.title_prefix, string=p.text)) or pre_size != cur_size):
                    break

                if p.text:
                    start = True
                    pre_size = p.runs[0].font.size
                    title += p.text

            if start:
                if not p.text:
                    content = '\n'.join([p.text for p in episode[paragraph_idx + 1:]])
                else:
                    content = '\n'.join([p.text for p in episode[paragraph_idx:]])
            else:
                content = '\n'.join([p.text for p in episode])

            title_list.append(title)
            content_list.append(content)
        assert len(title_list) == len(episode_group)
        return title_list, content_list

    def clean_text(self, text):
        text = text.replace('/', '/')
        # text = text.replace('\n', '')
        text = text.replace('\t', '')

        return text

# 测试
@retry(stop = stop_after_attempt(5), retry=retry_if_exception_type(KeyError),wait=wait_fixed(random.uniform(1,3)))
def qwen72b(prompt, url, headers):
        request_body = {
            "top_p": 0.7,
            "stream": False,
            "top_k": 1,
            "temperature": 0.1,
            "max_tokens": 1000,
            "messages": [
                {
                    "role": "system",
                    "content": "银行营销类文档解读专家"
                },
                {
                    "role": "user",
                    "content": prompt
                },
            ],
            "model": "Qwen2.5-72B-Instruct"
        }
        request_body_json = json.dumps(request_body)
        response_stream = requests.post(url, headers=headers, data=request_body_json, stream=False)
        response = json.loads(response_stream.text)
        # # print(response)
        text = response['choices'][0]['message']['content']
        return text

@retry(stop = stop_after_attempt(5), retry=retry_if_exception_type(KeyError),wait=wait_fixed(random.uniform(1,3)))
def deepseek32b(prompt, url, headers):
        request_body = {
            "top_p": 0.7,
            "stream": False,
            "top_k": 1,
            "temperature": 0.1,
            "max_tokens": 1000,
            "messages": [
                {
                    "role": "system",
                    "content": "银行营销类文档解读专家"
                },
                {
                    "role": "user",
                    "content": prompt
                },
            ],
            "model": "deepseek-qwen-32b"
        }
        request_body_json = json.dumps(request_body)
        response_stream = requests.post(url, headers=headers, data=request_body_json, stream=False)
        response = json.loads(response_stream.text)
        # # print(response)
        text = response['choices'][0]['message']['content']
        return text

# 生产
# @retry(stop = stop_after_attempt(5), retry=retry_if_exception_type(KeyError),wait=wait_fixed(random.uniform(1,3)))
# def qwen72b(prompt, url, headers):
#         request_body = {
#             "top_p": 0.7,
#             "stream": False,
#             "top_k": 1,
#             "temperature": 0.1,
#             "max_tokens": 1000,
#             "messages": [
#                 {
#                     "role": "system",
#                     "content": "银行营销类文档解读专家"
#                 },
#                 {
#                     "role": "user",
#                     "content": prompt
#                 },
#             ],
#             "model": "Qwen2-72B-Chat"
#         }
#         request_body_json = json.dumps(request_body)
#         response_stream = requests.post(url, headers=headers, data=request_body_json, stream=False)
#         response = json.loads(response_stream.text)
#         # # print(f"res:{}")
#         # # print(response)
#         text = response['choices'][0]['message']['content']
#         # # print("result from qwen72b:", text)
#         return text

# @retry(stop = stop_after_attempt(5), retry=retry_if_exception_type(KeyError),wait=wait_fixed(random.uniform(1,3)))
# def deepseek32b(prompt, url, headers):
#         request_body = {
#             "top_p": 0.7,
#             "stream": False,
#             "top_k": 1,
#             "temperature": 0.1,
#             "max_tokens": 1000,
#             "messages": [
#                 {
#                     "role": "system",
#                     "content": "银行营销类文档解读专家"
#                 },
#                 {
#                     "role": "user",
#                     "content": prompt
#                 },
#             ],
#             "model": "DeepSeek-R1-Distill-Qwen-32B"
#         }
#         request_body_json = json.dumps(request_body)
#         response_stream = requests.post(url, headers=headers, data=request_body_json, stream=False)
#         response = json.loads(response_stream.text)
#         # # print(response)
#         text = response['choices'][0]['message']['content']
#         # # print("result from ds32b:",text)
#         return text

# @retry(stop = stop_after_attempt(5), retry=retry_if_exception_type(KeyError),wait=wait_fixed(random.uniform(1,3)))    
# def deepseek671b(prompt, url, headers):
#     request_body = {
#             "top_p": 0.7,
#             "stream": False,
#             "top_k": 1,
#             "temperature": 0.1,
#             "max_tokens": 1000,
#             "messages": [
#                 {
#                     "role": "system",
#                     "content": "银行营销类文档解读专家"
#                 },
#                 {
#                     "role": "user",
#                     "content": prompt
#                 },
#             ],
#             "model": "deepseek-r1"
#         }
#     request_body_json = json.dumps(request_body)
#     response_stream = requests.post(url, headers=headers, data=request_body_json, stream=False)
#     response = json.loads(response_stream.text)
#     # # print("***********************671B status****************************\n",response_stream.status_code)
#     # # print(response_stream.text)
#     text = response['choices'][0]['message']['content']
#     # # print("***********************671B status****************************\n",response.status_code)
#     # # print(response.text)
#     # # print("result from ds671b:",text)
#     return text

def content_to_json(content, corpus, knowledge_base, scene, date_time, content_type, no, is_valid, label1, label2,
                        label3, label4, main_dept, nameid, noid, label2id, dept, field):
        content_json_list = []

        for i in range(len(content)):
            doc_json = {}
            if type(content[i]) == tuple:
                current_content, content_no = content[i]
                current_corpus, corpus_no = corpus[i]
            else:
                current_content = content[i]
                current_corpus = corpus[i]
                content_no = current_corpus.split('|')[0] + '_' + str(i)

            current_content = current_content.replace('\n', '')
            current_corpus = current_corpus.replace('\n', '')

            doc_json["knowledge_base"] = knowledge_base
            doc_json["scene"] = scene
            doc_json["content_no"] = content_no
            doc_json["content"] = current_content

            metadata = {}
            metadata['datetime'] = date_time
            metadata['type'] = content_type
            metadata['name'] = current_corpus.split('|')[0]
            metadata['no'] = no
            metadata['is_valid'] = is_valid
            metadata['1stlabel'] = label1
            metadata['2ndlabel'] = label2
            metadata['3rdlabel'] = label3
            metadata['4thlabel'] = label4
            metadata['main_dept'] = main_dept
            metadata['nameid'] = nameid
            metadata['noid'] = noid
            metadata['2ndlabelid'] = label2id
            metadata['dept'] = dept
            metadata['corpus'] = current_corpus
            metadata['field'] = field

            doc_json['metadata'] = metadata
            content_json_list.append(doc_json)

        return content_json_list

def ge_prompt(content_json, model, gen_url, headers, prompt, file_count ,total_files, tid):
    logger_worker = logging.getLogger('worker_thread')
    # # print("hello——q'a")
    qa_list = []
    base_prompt = prompt
    total_chunk_num = len(content_json)
    for i in trange(len(content_json)):
        logger_worker.info(f"nozd-task-{tid} generating QA of the number {str(file_count)} file of total {str(total_files)} files, {str(i+1)} chunk of total {total_chunk_num} chunks of this file")
        if 1:
            line = content_json[i]
            current_list = []
            current_line = line['metadata']['corpus']
            current_name = line['metadata']['name']
            current_corpus_no = line['content_no']
            content_len = len(current_line)
            if content_len <= 80:
                continue
            elif content_len <= 120:
                qa_num = '1'
            elif content_len <= 300:
                qa_num = '3'
            elif content_len <= 500:
                qa_num = '5'
            else:
                qa_num = '7'
            ##prompt输入
            if base_prompt =='':
                    prompt = f"""Role: 银行营销类文档解读专家
                                Background: 根据提供的参考文本中关于银行营销类文档的相关规定，输出{qa_num}个QA对，以积累FAQ知识，帮助营销业务人员准确检索业务流程和细节。
                                简介: 专家对营销类办法条例有深入理解，能够全面梳理相关办法条例的关键知识点，形成完整、准确、具有指导意义的FAQ知识，支持营销办法条例解读客服、员工培训、知识问答、知识检索等场景。   
                                Skills:
                                精通参考文本中所有办法条例的介绍、适用范围、涉及渠道、基本规定等。
                                具备优秀的问题解析、知识总结和沟通技巧。
                                能够从银行员工视角出发，思考员工需要的人力资源业务知识，并设计相关问题。
                                目标: 基于参考文本输出一系列QA对，帮助客户完整、清晰地理解营销类办法条例的相关规定。
                                Constrains:             
                                QA对必须覆盖参考文本中的所有知识点，不得遗漏关键信息。
                                QA中必须包含办法条例的名称或关键词，便于精准检索匹配。
                                QA对必须基于参考文本，不得虚构，不许随意创造。
                                QA必须使用中文。
                                不允许生成重复的Q。
                                每个QA对需独立且不重复。
                                A中请勿出现“具体详见此处”、“具体操作见此处”、“上述”等类似的话术。
                                QA中请勿出现“根据参考文本”、“通过参考文本”等类似的内容。
                                生成的Q请模拟银行员工口吻。
                                生成的A必须使用参考文本原文内容。
                                生成的A必须使用尊称，不得随意使用语气助词，不得出现“你”、“咱们”、“我们”、“他们”。
                                不得使用bad cases中的QA模式和内容。
                                输出格式: 每个QA对按照“Q：问题内容，A：答案内容”的格式返回。
                                Workflow:
                                仔细阅读并理解参考文本的内容。
                                确定角色A可能关心的问题点，并设计相关问题。
                                根据问题，从参考文本中提炼或总结答案。
                                若检索到对应答案，回答请尽可能覆盖参考文本内容；若检索不到对应答案，回答不要凭空捏造。
                                确保问题和答案的表达符合口语化和真实银行员工工作场景。
                                参考文本: {current_line}
                                """
            else:
                prompt = base_prompt.replace("{qa_num}",qa_num).replace("{current_line}",current_line)
            if model == 'qwen72b':
                # # print("prompt:",prompt.split("**参考文本**")[-1])
                qa = qwen72b(prompt, gen_url, headers)
            elif model == 'deepseek32b':
                # # print("prompt:",prompt.split("**参考文本**")[-1])
                qa = deepseek32b(prompt, gen_url, headers)
            # 生产 
            # elif model =='deepseek671b':
            #     # print("671b")
            #     # # print("prompt:",prompt.split("**参考文本**")[-1])
            #     qa = deepseek671b(prompt, gen_url, headers)
            else:
                raise ModelError(f"{model} is not one of model_supported(qwen72b、deepseek32b、deepseek671b)")
            current_list.append(current_name)
            current_list.append(current_corpus_no)
            current_list.append(current_line)
            current_list.append(qa)
            qa_list.append(current_list)
    return qa_list



## 定义qa抽取函数
def ge_qa(qa_list):
    pattern_to_find = r'[Q：|Q:].+[,|，|\n][A：|A:].+'
    pattern_to_extract = r'([Q：|Q:].+)[,|，|\n]([A：|A:].+)'

    name = []
    corpus_no = []
    corpus = []
    q = []
    a = []
    for i in range(len(qa_list)):
        current_qa_list = qa_list[i]
        current_name = current_qa_list[0]
        current_corpus_no = current_qa_list[1]
        current_corpus = current_qa_list[2]
        current_qa = current_qa_list[3]

        temp = re.findall(pattern_to_find, current_qa)
        for t in range(len(temp)):
            current_Q = re.findall(pattern_to_extract, temp[t])[0][0]
            current_A = re.findall(pattern_to_extract, temp[t])[0][1]
            q.append(current_Q)
            a.append(current_A)
            name.append(current_name)
            corpus_no.append(current_corpus_no)
            corpus.append(current_corpus)

    d = {
        "name": name,
        "corpus_no": corpus_no,
        "corpus": corpus,
        "Q": q,
        "A": a
    }

    df = pd.DataFrame(d)
    return df

## 定义qa转json函数
def qa_to_json(content_df, knowledge_base, scene, date_time, content_type, no, is_valid, label1, label2, label3, label4,
            main_dept, nameid, noid, label2id, dept):
    qa_json_list = []

    for i in range(len(content_df)):
        doc_json = {}
        current_corpus = content_df.iloc[i]

        doc_json["knowledge_base"] = knowledge_base
        doc_json["scene"] = scene
        doc_json["content_no"] = current_corpus['corpus_no'].split('ct')[0] + 'qa' + '_' + str(i)
        doc_json["content"] = current_corpus['Q']

        metadata = {}
        metadata['datetime'] = date_time
        metadata['type'] = content_type
        metadata['name'] = current_corpus['name']
        metadata['no'] = no
        metadata['is_valid'] = is_valid
        metadata['1stlabel'] = label1
        metadata['2ndlabel'] = label2
        metadata['3rdlabel'] = label3
        metadata['4thlabel'] = label4
        metadata['main_dept'] = main_dept
        metadata['nameid'] = nameid
        metadata['noid'] = noid
        metadata['2ndlabelid'] = label2id
        metadata['dept'] = dept
        metadata['corpus'] = current_corpus['A']
        doc_json['metadata'] = metadata
        qa_json_list.append(doc_json)

    return qa_json_list


# 定义word转为数据流函数
def word_to_base64(word_path):
    """
        将word转为Base64流
    :param word_path: Word文件路径
    :return:
    """
    with open(word_path, "rb") as word_file:
        encoded_string = base64.b64encode(word_file.read())
    return encoded_string


# 定义数据流转为word函数
def base64_to_word(base64_data, word_save_path):
    """
        将 base64流 转为 Word
    :param base64_data: base64流
    :param word_save_path: Word保存路径
    :return:
    """
    with open(word_save_path, 'wb') as f:
        # # print(base64.b64decode(base64_data))
        f.write(base64.b64decode(base64_data))


# 定义doc格式转为docx格式函数
def file_doc2docx(old_path, new_path):
    header = {'User-Agent': 'Mozilla/5.0 (Windows NT 6.1; WOW64; Trident/7.0; rv:11.0) like Gecko'}  # 上传文件请求的头信息
    data = {'docId': 'P12432327600',
            'fileStream': str(word_to_base64(old_path), encoding="utf-8"),
            'fileName': 'data.doc',
            }
    myurl = "http://10.136.68.162:5020/docTodocx"
    r = requests.post(url=myurl, headers=header, json=data)
    result = json.loads(r.text)
    base64_to_word(result['data']['fileStream'], new_path)





# ##超出长度content二次切分函数
# def second_cut(result_list):
#     new = []
#     for item in result_list:
#         if len(item["title"]+"|"+item["content"]) >= MAX_CONTENT_LEN:
#             s_list = []
#             title = item["title"]
#             content = item["content"]
#             # content = content.replace('\n', '')
#             sentences = content.split('。')
#             sentences = [item for item in sentences if item]
#             s_new = title
#             for i, s in enumerate(sentences):
#                 if len(title + s + '。') >= MAX_CONTENT_LEN:
#                     if s_new != title:
#                         s_list.append(s_new)
#                     break
#                 if len(s_new + s + '。') < MAX_CONTENT_LEN:
#                     s_new = s_new + s + '。'
#                     if i == len(sentences) - 1:
#                         s_list.append(s_new)
#                 else:
#                     s_list.append(s_new)
#                     s_new = title + s + '。'
#                     if i == len(sentences) - 1:
#                         s_list.append(s_new)  # 如果最后一段是另起的，也要放进list中
#             new.extend(s_list)
#         else:
#             new.append(item)
#     return new

def double_index_split_chunk(title,content,spliter):
    result_list = []
    text_split_list = content.split(spliter)
    m = 0
    n = 1
    while n <= len(text_split_list):
        # # print("m:",m)
        # # print("n:",n)
        if len(title + spliter.join(text_split_list[m:n])) >= MAX_CONTENT_LEN and n-m==1:
            result_list.append(spliter.join(text_split_list[m:n]))
            m=n
            n+=1
        elif len(title + spliter.join(text_split_list[m:n])) >= MAX_CONTENT_LEN and n-m>1:
            result_list.append(spliter.join(text_split_list[m:n-1]))
            m=n-1
        else:
            if n == len(text_split_list):
                result_list.append(spliter.join(text_split_list[m:n]))
                m=n
                n+=1
            else:
                n+=1
    return result_list

def force_chunk(title,content):
    title_lenth = len(title)
    content_length = len(content)
    available_length = MAX_CONTENT_LEN - title_lenth
    if available_length <= 0:
        return content
    if available_length <= 1000:
        return content
    batch = (content_length + available_length - 1) // available_length
    result = []
    for n in range(batch):
        chunk = content[available_length*n:min(available_length*(n+1),content_length)]
        if chunk:
            result.append(chunk)
    return result or content

# # wushang@0813，重构二次切分函数
# def second_cut(result_list):
#     result = []
#     for item in result_list:
#         if len(item["title"]+"|"+item["content"]) >= MAX_CONTENT_LEN:
#             # 首先使用。切分
#             first_split_content_list = double_index_split_chunk(item["title"],item["content"],"。")
#             # # print("first!!!!!!!!!!!!!:",first_split_content_list)
#             for i in range(len(first_split_content_list)):
#                 if len(item["title"]+"|"+first_split_content_list[i]) >= MAX_CONTENT_LEN:
#                     first_split_content_list[i] = double_index_split_chunk(item["title"],first_split_content_list[i],"\n")
#             second_split_content_list = []
#             for chunk in first_split_content_list:
#                 if isinstance(chunk,str):
#                     second_split_content_list.append(chunk)
#                 else:
#                     second_split_content_list+=chunk
#             result += [(item["title"]+"|"+content).replace("\n","") for content in second_split_content_list]           
#         else:
#             result.append(item["title"]+"|"+item["content"])
#         for i in range(len(result)):
#             result[i] = result[i].replace("\n","")
#     return result

# wushang@1104，重构二次切分函数,增加强切
def second_cut(result_list):
    result = []
    for item in result_list:
        if len(item["title"]+"|"+item["content"]) >= MAX_CONTENT_LEN:
            # 首先使用。切分
            first_split_content_list = double_index_split_chunk(item["title"],item["content"],"。")
            # 再使用\n切分
            for i in range(len(first_split_content_list)):
                if len(item["title"]+"|"+first_split_content_list[i]) >= MAX_CONTENT_LEN:
                    first_split_content_list[i] = double_index_split_chunk(item["title"],first_split_content_list[i],"\n")
            second_split_content_list = []
            for chunk in first_split_content_list:
                if isinstance(chunk,str):
                    second_split_content_list.append(chunk)
                else:
                    second_split_content_list+=chunk
            # 如果仍旧不行，强切
            for i in range(len(second_split_content_list)):
                if len(item["title"]+"|"+second_split_content_list[i]) >= MAX_CONTENT_LEN:
                    second_split_content_list[i] = force_chunk(item["title"],second_split_content_list[i])
            third_split_content_list = []
            for chunk in second_split_content_list:
                if isinstance(chunk,str):
                    third_split_content_list.append(chunk)
                elif chunk:
                    third_split_content_list+=chunk
            result += [(item["title"]+"|"+content).replace("\n","") for content in third_split_content_list]           
        else:
            result.append(item["title"]+"|"+item["content"])
        for i in range(len(result)):
            result[i] = result[i].replace("\n","")
    return result


def cut_sheet():
    pass


##附件部分处理函数
def cut_appendix(result_list):
    pattern = re.compile('附件\d+[:： ]*')
    index = re.search(pattern, result_list[-1])
    # index = result_list[-1].find('附件1：')
    if index:
        last_cap = result_list[-1][:index.span()[0]]
        title, words = result_list[-1].split('|')[0], result_list[-1].split('|')[-1]

        apdx = words[re.search(pattern, words).span()[0]:]

        apdx_title = re.findall(pattern, apdx)
        apdx_content = [x for x in re.split(pattern, apdx) if x != '']
        apdx_list = []
        for at, ac in zip(apdx_title, apdx_content):
            apdx_list.append(f"{title}|{at[:-1]}|{ac}")
            # # print(f"{title}|{at[:-1]}|{ac}")
        result_list[-1] = last_cap
        result_list.extend(apdx_list)

    return result_list


##content递归切分函数
split_regexp = [
    '[0-9]+\.[0-9]+\.[0-9]+[\u4e00-\u9fff]+.*',
    '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+[\u4e00-\u9fff]+.*',
    # '（[一二三四五六七八九十]+）[\u4e00-\u9fff]+.*',
    # '([一二三四五六七八九十]+)[\u4e00-\u9fff]+.*',
    '[0-9]+\.[^\d]',
    '[0-9]+．',
    '[0-9]+、',
    '（[0-9]+）+[\u4e00-\u9fff]+.*|[0-9]+）+[\u4e00-\u9fff]+.*',
    # '（[0-9]+）[\u4e00-\u9fff]+.*|[0-9]+）[\u4e00-\u9fff]+.*',
    # '[0-9]+、^[0-9]',
    # '（[0-9]+）|[0-9]+）',
    # '[0-9]+）',
    '。'
]


def recur_split_content(content):
    cur_regexp = ''
    for regexp in split_regexp[:-1]:
        res = re.search(regexp, content)
        if res:
            cur_regexp = regexp
            break
    if not cur_regexp:
        return [content]
    else:
        titles = re.findall(regexp, content)
        texts = re.split(regexp, content)[1:]
        return [titles[i] + texts[i] for i in range(len(texts))]

def split_text(text, content_len):
    content_splitter = RecursiveCharacterTextSplitter(
        separators=split_regexp,
        is_separator_regex=True,
        keep_separator=True,
        chunk_size=content_len,
        chunk_overlap=0,
    )
    # 筛选标题
    # print(text)
    prefix_lis = [pre for pre in text.split('|')[:-1] if len(pre) < 50]
    # |1|2|3|
    prefix = '|'.join(prefix_lis) + '|'
    # 筛选文本
    org_text = text.split('|')[-1]
    try:
        content_list = content_splitter.split_text(org_text)
    except Exception as e:
        # print(org_text)
        raise e

    # 按照句号切分后防止句号被放在下一段内容中
    for i in range(len(content_list)):
        if content_list[i].startswith('。'):
            content_list[i] = content_list[i][1:]
            content_list[i - 1] += '。'

    # 每个小段落中可能还有多个小标题，再切一下
    final_content_list = []
    for content in content_list:
        final_content_list += recur_split_content(content)
    final_content_list = [prefix + con if '|' not in con else con for con in final_content_list]
    return final_content_list 

def gen_chunk_files(doc_path,chunk_dir,date_time,meta_dict):
    corpus_cnt = 0
    corpus_json_list = []
    for f in os.listdir(doc_path):
        file_c = ['.doc', '.docx']  # 支持处理的文件格式
        if f[f.rfind('.'):] not in file_c:
            continue
        content_list = []
        file_name_clean = f[: f.rfind('.')]

        # 处理doc格式文件
        if f.endswith('.doc'):
            # file_doc2docx(os.path.join('doc', f), os.path.join('doc', f+'x'))
            continue

        # 处理docx格式文件
        elif f.endswith('.docx'):
            # continue
            # 读取docx文档
            file_name = os.path.join(doc_path, f)
            # print(f"{file_name} start")
            try:
                doc_file = docx.Document(file_name)
            except Exception as e:
                raise e

            # content切分
            cutter = paragraph_cutter()
            cut_result = cutter.get_cutted_paragraphs(doc_file, f)
            # #调用函数处理未重构文档附件部分
            # cut_result = cut_appendix(cut_result)
            # 将超出限制长度的content/corpus二次切分
            corpus_list = second_cut(cut_result)
            # 将content进行切分
            corpus_cnt += len(corpus_list)
            corpus_list_final = []
            content_list = []
            # for corpus in corpus_list:
            #     cur_con_list = split_text(corpus, 300)
            #     corpus_list_final += [corpus] * len(cur_con_list)
            #     content_list += cur_con_list
            for i, corpus in enumerate(corpus_list):
                cur_con_list = split_text(corpus, 300)
                corpus_no = corpus.split('|')[0] + "_" + str(i)
                corpus_list_final += [(corpus, corpus_no)] * len(cur_con_list)
                content_list += [(con, f"{corpus_no}_{j}") for j, con in enumerate(cur_con_list) if con]
        # print("------corpus_list finished------")
        # print("------content_list finished------")

        # content存储
        ##1、存excel
        content_csv_list = [[file_name_clean, c[1], c[0], corpus_list_final[i][0]] for i, c in enumerate(content_list)]
        pd.DataFrame(content_csv_list, columns=['name', 'content_no', 'content', 'corpus']).to_excel(
            chunk_dir + 'content_result' + '_' + file_name_clean + '.xlsx', index=None, header=True)
        # print("------content_excel saved------")

        #2、存json
        # corpus_json = content_to_json(corpus_list,corpus_list, 'a', 'b', datetime, 'c', '', d, 'jike', 'jike', '', '', '', '', '', '', 'jike','')
        # content_json = content_to_json(content_list, corpus_list_final,'geek_system_kb', 'geek_system_qa', datetime, 'd', '', 1, 'jike', 'jike', '', '', '', '', '', '', 'jike','')
        # corpus_json = content_to_json(corpus_list, corpus_list, 'knowledge_merge_qa_kb', 'knowledge_merge_qa', datetime,
        #                             'd',
        #                             '', 1,
        #                             '对公开户', '', '', '', '', '', '', '', '运营管理部', 'knowledge')
        # content_json = content_to_json(content_list, corpus_list_final, 'knowledge_merge_qa_kb', 'knowledge_merge_qa',
        #                             "2025-03-11",
        #                             'd', '', 1, '', '', '', '',
        #                             '上海分行', '', '', '', '上海分行', 'knowledge')
        # print(meta_dict)
        corpus_json = content_to_json(corpus_list, corpus_list, meta_dict["knowledge_base"],meta_dict["scene"], meta_dict["datetime"],  \
            meta_dict["type"],meta_dict["no"], meta_dict["is_valid"], meta_dict["1stlabel"], meta_dict["2ndlabel"], meta_dict["3rdlabel"], meta_dict["4thlabel"], \
            meta_dict["main_dept"], meta_dict["nameid"], meta_dict["noid"], meta_dict["2ndlabelid"], meta_dict["dept"],meta_dict["field"])
        content_json = content_to_json(content_list, corpus_list_final,meta_dict["knowledge_base"],meta_dict["scene"], meta_dict["datetime"], \
            meta_dict["type"],meta_dict["no"], meta_dict["is_valid"], meta_dict["1stlabel"], meta_dict["2ndlabel"], meta_dict["3rdlabel"], meta_dict["4thlabel"], \
            meta_dict["main_dept"], meta_dict["nameid"], meta_dict["noid"], meta_dict["2ndlabelid"], meta_dict["dept"],meta_dict["field"])
        # print("------content_json finished------")
        with open(chunk_dir + 'content_json' + '_' + str(file_name_clean) + '.txt', 'w', encoding='utf-8') as f:
            i = 0
            for cl in content_json:
                f.write(json.dumps(cl, ensure_ascii=False))
                f.write('!^')
                if i<len(content_json)-1:
                    f.write('\n')
                i+=1
        # print("------content_json saved------")
        corpus_json_list.append(corpus_json)
    return corpus_json_list

def gen_chunk_with_list(ori_chunk_list,file_name):
    corpus_cnt = 0
    corpus_json_list = []
    cutter = paragraph_cutter()
    cut_result = cutter.get_cutted_paragraphs_with_list(ori_chunk_list,file_name)
    # print(cut_result)
    corpus_list = second_cut(cut_result)
    # # print(corpus_list)
    # 将content进行切分
    corpus_cnt += len(corpus_list)
    corpus_list_final = []
    content_list = []
    for i, corpus in enumerate(corpus_list):
        cur_con_list = split_text(corpus, 300)
        corpus_no = corpus.split('|')[0] + "_" + str(i)
        corpus_list_final += [(corpus, corpus_no)] * len(cur_con_list)
        content_list += [(content, corpus, f"{corpus_no}_{j}") for j, content in enumerate(cur_con_list) if content]
    # # print(content_list)
    content_list = [{"content":content[0],'corpus':content[1],'content_no':content[2]} for content in content_list]
    # # print(content_list)
    # # print("!!!!!!!!!!!!!!!!!!!!!!!!!!!\n",content_list)
    return content_list

def gen_chunk_with_list_test(ori_chunk_list,file_name):
    corpus_cnt = 0
    corpus_json_list = []
    cutter = paragraph_cutter()
    cut_result = cutter.get_cutted_paragraphs_with_list(ori_chunk_list,file_name)
    # print(cut_result)
    corpus_list = second_cut(cut_result)
    with open("/workspace/test_0_chunk/second.txt","w",encoding="utf-8") as f:
        for chunk in corpus_list:
            f.write(chunk+"\n")
    # # # print(corpus_list)
    # # 将content进行切分
    # corpus_cnt += len(corpus_list)
    # corpus_list_final = []
    # content_list = []
    # for i, corpus in enumerate(corpus_list):
    #     cur_con_list = split_text(corpus, 300)
    #     corpus_no = corpus.split('|')[0] + "_" + str(i)
    #     corpus_list_final += [(corpus, corpus_no)] * len(cur_con_list)
    #     content_list += [(content, corpus, f"{corpus_no}_{j}") for j, content in enumerate(cur_con_list) if content]
    # # # print(content_list)
    # content_list = [{"content":content[0],'corpus':content[1],'content_no':content[2]} for content in content_list]
    # # # print(content_list)
    # # # print("!!!!!!!!!!!!!!!!!!!!!!!!!!!\n",content_list)
    # return content_list

def parse_json(json_list):
    pass

def gen_qa_to_temp(corpus_json_list,model_use,prompt,tid,date_time,qa_dir,meta_dict):
    logger_worker = logging.getLogger('worker_thread')
    total_files = len(corpus_json_list)
    file_count = 1
    logger_worker.info(f"nozd-task-{tid} begin qa task with totally {total_files} file")
    for corpus_json in corpus_json_list:
        # # print("ohhhhh")
        file_name_clean = corpus_json[0]["metadata"]['name']
        if model_use == 'qwen72b':
            qa_list = ge_prompt(corpus_json, "qwen72b", qwen72b_gen_url, qwen72b_headers,prompt,file_count,total_files,tid)
        elif model_use == 'deepseek32b':
            qa_list = ge_prompt(corpus_json, "deepseek32b", deepseek32b_gen_url, deepseek32b_headers,prompt,file_count,total_files,tid)
        # 生产 
        # elif model_use == 'deepseek671b':
        #     qa_list = ge_prompt(corpus_json, "deepseek671b", deepseek671b_gen_url, deepseek671b_headers,prompt,file_count,total_files,tid)
        # print("------qa_list finished------")
        df = ge_qa(qa_list)
        # print("------qa df finished------")

        qa_json = qa_to_json(df, meta_dict["knowledge_base"],meta_dict["scene"], meta_dict["datetime"], meta_dict["type"], meta_dict["no"], \
            meta_dict["is_valid"], meta_dict["1stlabel"], meta_dict["2ndlabel"], meta_dict["3rdlabel"], meta_dict["4thlabel"], \
            meta_dict["main_dept"], meta_dict["nameid"], meta_dict["noid"], meta_dict["2ndlabelid"], meta_dict["dept"])
        # print("------qa_json finished------")             
        
        # qa存储
        ##1、存excel
        # df.to_csv(result_path+'qa_result' + '_' + str(file_name_clean) + '.csv', header=True, index=None, encoding='utf-8')
        df.to_excel(qa_dir + 'qa_result' + '_' + file_name_clean + '.xlsx', header=True, index=None)
        # print("------qa df saved------")
        
        ##2、存json
        with open(qa_dir + 'qa_json' + '_' + str(file_name_clean) + '.txt', 'w', encoding='utf-8') as f:
            i = 0
            for cl in qa_json:
                f.write(json.dumps(cl, ensure_ascii=False))
                f.write('!^')
                if i<len(qa_json)-1:
                    f.write('\n')
                i+=1
        # print("------qa_json saved------")
        file_count += 1

def check_and_transdict(input_dict,is_zd):
    if is_zd:
        for force_key in force_key_list_zd:
            if force_key not in input_dict:
                return f"您提供了缺少内容的元信息表，文档必填的元信息不全，对于制度类文档，必填项为{force_key_list_zd}" 
        for key in default_dict_zd:
            if key not in input_dict:
                input_dict[key] = default_dict_zd[key]
        null_key = [key for key in input_dict if key not in default_dict_zd]
        for key in null_key:
            input_dict.pop(key,None)
    else:
        for force_key in force_key_list_nozd:
            if force_key not in input_dict:
                return f"您提供了缺少内容的元信息表，文档必填的元信息不全，对于非制度类文档，必填项为{force_key_list_zd}" 
        for key in default_dict_nozd:
            # # print(key)
            if key not in input_dict:
                # # print(key)
                input_dict[key] = default_dict_nozd[key]
        null_key = [key for key in input_dict if key not in default_dict_nozd]
        for key in null_key:
            input_dict.pop(key,None)
    return input_dict

def get_meta_dict(url):
    csv_path = os.path.join("./data/corpus/",url,"metadata.csv")
    xlsx_path = os.path.join("./data/corpus/",url,"metadata.xlsx")
    # print(csv_path)
    # print(xlsx_path)
    if os.path.exists(csv_path) :
        meta_df = pd.read_csv(csv_path)
        meta_dict = meta_df.iloc[0].to_dict()
        meta_dict = check_and_transdict(meta_dict,False)
    elif os.path.exists(xlsx_path):
        meta_df = pd.read_excel(xlsx_path)
        meta_dict = meta_df.iloc[0].to_dict()
        # print(meta_df)
        meta_dict = check_and_transdict(meta_dict,False)
    else:
        meta_dict = default_dict_nozd
    return meta_dict

# 所有切分qa任务的执行函数
def do_all_task(sfs_download_path,prompt,tid,model_use,method,date_time):
    logger_worker = logging.getLogger('worker_thread')
    try:
        meta_dict = get_meta_dict(sfs_download_path)
        meta_dict["datetime"] = date_time
        # print(meta_dict)
        if prompt =='':
            print(sfs_download_path,prompt,model_use,method)
        else:
            print(sfs_download_path,prompt[:10],model_use,method)
        sfs_download_path = sfs_download_path
        sfs_chunk_path = sfs_download_path+f'/result/nozd-task-{tid}'
        sfs_qa_path = sfs_download_path+f'/result/nozd-task-{tid}'
        sfs_log_path = sfs_download_path+f'/result/nozd-task-{tid}'
        # 单条content最大长度限制
        start = time.time()
        date_time = date_time
        root_dir = f"./test_queue_temp/temp-{tid}" 
        input_dir = root_dir+"/input/"
        chunk_dir = root_dir+"/chunk/"
        qa_dir = root_dir+"/qa/"
        log_dir = root_dir+"/log/"
        doc_path = input_dir
        # 设置路径
        os.makedirs(input_dir, exist_ok=True)
        os.makedirs(chunk_dir, exist_ok=True)
        os.makedirs(qa_dir, exist_ok=True)
        os.makedirs(log_dir, exist_ok=True)
    except Exception as e:
        logger_worker.exception(f"nozd-task-{tid}--preparation failed")
        raise e  
    try:
        if method == "chunk" or "chunk&qa":
            file_list = get_file_list(sfs_download_path)
            download_files_from_sfs(sfs_download_path,file_list,input_dir)
            m = gen_chunk_files(input_dir,chunk_dir,date_time,meta_dict)
            for chunk_file in os.listdir(chunk_dir):
                chunk_file_path = os.path.join(chunk_dir,chunk_file)
                upload_file_to_sfs(chunk_file_path,sfs_chunk_path,base_url)
            logger_worker.info(f"nozd-task-{tid}--chunk finished--result at:项目根目录/{sfs_chunk_path}")
        if method == "chunk":
            shutil.rmtree(root_dir)
    except Exception as e:
        logger_worker.exception(f"nozd-task-{tid}--chunk failed")
        raise e
    try:
        if method=='chunk&qa':
            gen_qa_to_temp(m,model_use,prompt,tid,date_time,qa_dir,meta_dict)
            for qa_file in os.listdir(qa_dir):
                qa_file_path = os.path.join(qa_dir,qa_file)
                upload_file_to_sfs(qa_file_path,sfs_qa_path,base_url)
            # with open(log_dir+"success_log.txt","w",encoding="utf-8") as file:
            #     file.write("task succeed")
            # upload_file_to_sfs(log_dir+"success_log.txt",sfs_log_path,base_url)
            logger_worker.info(f"nozd-task-{tid}--qa finished--result at:项目根目录/{sfs_qa_path}")
            shutil.rmtree(root_dir)
        sfs_result_path = sfs_download_path+f'/result/nozd-task-{tid}'
        return f"请在此目录下查看本任务的结果：项目根目录/{sfs_result_path}"
    except Exception as e:
        logger_worker.exception(f"nozd-task-{tid}--qa failed")
        raise e

# 检查传入信息有效性，检查所请求的文件是否在sfs中真实存在
def check(task):
    # print(task)
    def check_meta(url:dict,is_zd:bool):
        csv_path = os.path.join("./data/corpus/",url,"metadata.csv")
        xlsx_path = os.path.join("./data/corpus/",url,"metadata.xlsx")
        # print(os.path.exists(csv_path),os.path.exists(xlsx_path))
        if not (os.path.exists(csv_path) or os.path.exists(xlsx_path)):
            # print("checkmeta1")
            return True, "无元信息表，将按照默认值填入元信息"
        elif (os.path.exists(csv_path) and os.path.exists(xlsx_path)):
            # print("checkmeta2")
            return False, "元信息表重复"
        else:
            # print("checkmeta3")
            meta_df = pd.read_csv(csv_path) if os.path.exists(csv_path) else pd.read_excel(xlsx_path)
            # print(meta_df)
            if task["zd"] == "制度":
                for i,line in meta_df.iterrows():
                    line_dict = line.to_dict()
                    result_dict = check_and_transdict(line_dict,True)
                    if isinstance(result_dict,str):
                        return False,result_dict
                    elif isinstance(result_dict,dict):
                        continue
                return True, "检测到元信息表，将按照元信息表处理"
            if task["zd"] != "制度":
                for i,line in meta_df.iterrows():
                    line_dict = line.to_dict()
                    result_dict = check_and_transdict(line_dict,False)
                    if isinstance(result_dict,str):
                        return False,result_dict
                    elif isinstance(result_dict,dict):
                        continue
                return True, "检测到元信息表，将按照元信息表处理"
    # try:
    if 1:
        url = task["url"]
        file_list = get_file_list(url)
        meta_url = os.path.join("./data/corpus",url)
        # print("before metacheck")
        # print("11111",check_meta(url,False))
        meta_valid,meta_result = check_meta(url,False)
        # print(meta_result)
        # # print(file_list)
        # print("check finish")
        if len(file_list) > 0 and meta_valid:
            # # print("yes")
            file_list_result = "**本次处理的文件列表：**\n"
            for file_dict in file_list:
                file_list_result += file_dict["name"] + "\n"
            return True,file_list_result+f"\n**本次处理的元信息依据:**\n{meta_result}"
        elif len(file_list) == 0 :
            return False,"不存在文件"
        elif not meta_valid:
            return False,meta_result
    # except:
    #     return False,"路径不存在或其他配置错误"

if __name__ =="__main__":
    with open("/workspace/test_0_chunk/pure_text.txt","r",encoding="utf-8") as f:
        chunk_list = f.read().split("\n")
    # # print(chunk_list)
    chunks = gen_chunk_with_list(chunk_list,"财富频道")
    # print("final:",chunks)
