import re
import json
import time
import concurrent.futures as cf
import pandas as pd

import requests

from log import logger
from prompt_template import prompt_match, tree_prompt


# 总结分割符号
summary_split_methods =  [
    r'\n[一二三四五六七八九十]+、',
    r'\n[0-9]+\.[0-9]+[^\d]',
    r'\n[0-9]+\.[0-9]+\.[0-9]+[^\d]',
    r'。',
    r'\n\{'
]

def get_doc_type(doc_name):
    if "行业分析" in doc_name or "行业研究" in doc_name:
        doc_type = "industry"
    elif "区域经济发展报告" in doc_name:
        doc_type = "zone"
    elif "对公经营" in doc_name or "公司业务经营" in doc_name:
        doc_type = "operate"
    else:
        doc_type='other'
    return doc_type


def dumps_summary(data):
    """
    参数:
    data (dict): 总结摘要数据

    返回:
    具有约定格式的总结摘要文本，类型: str
    """
    items = []
    for k, v in data.items():
        if isinstance(v, list):
            # Format lists as Markdown lists
            v_str = '\n'.join(f'{item}' for item in v)
        else:
            v_str = str(v)
        # Use regex to find patterns like ".1", ".2", etc., and insert "\n" between "." and number
        # 句号后加数字，分号后加数字，在 数字前加 \n
        v_str = re.sub(r'([。；])(\d)', lambda m: f'{m.group(1)}\n{m.group(2)}', v_str)

        # 拼接
        items.append(f"### {k}\n{v_str}\n")

    return ''.join(items)


def qwen(llm_service, summary_type, usr_prompt, sys_prompt="你是一个强大的助手", log_prefix="", max_tokens="25000"):
    """
    调用qwen大模型接口进行推理

    参数：
    usr_prompt (str): 用户提示词内容
    sys_prompt (str): 系统提示词内容
    log_prefix (str): 日志前缀
    max_tokens (int): 请求参数max_tokens的值

    返回：
    qwen大模型的推理结果，类型：str
    """
    answer = _call_llm(llm_service, usr_prompt, sys_prompt)
    if summary_type == "tree":
        return answer
    answer = answer[answer.find("{"): answer.rfind("}") + 1]
    if answer.count('{') != answer.count('}'):
        s = _call_llm(f"请修改下面的json字串， 保证语法正确性。 ```json {answer} ```, 仅输出正确的json，不做任何解释",)
        answer = s[s.find("{"): s.rfind("}") + 1]
    return answer


def qwen_task(llm_service, summary_config,summary_type, usr_prompt, sys_prompt="你是一个强大的助手", task_id='', task_desc='', log_prefix=''):
    """
    调用qwen大模型接口进行推理的任务

    参数：
    usr_prompt (str): 用户提示词内容
    sys_prompt (str): 系统提示词内容
    task_id    (str): 任务ID
    task_desc  (str): 任务描述
    log_prefix (str): 日志前缀

    返回：
    qwen大模型的推理结果与任务ID，类型：tuple
    """
    tt = time.time()
    answer = qwen(llm_service, summary_type, usr_prompt, sys_prompt, log_prefix=log_prefix)
    try:
        if summary_type == "tree":
            logger.info(
                log_prefix + task_desc + f' -> 提示词长度：{len(usr_prompt)}，耗时：{round(time.time() - tt, 2)}秒')
            return answer, task_id
        result = json.loads(answer)
    except Exception as e:
        result = {}
        logger.error(log_prefix+f'json格式化错误,大模型返回:{answer}')
    logger.info(log_prefix + task_desc + f' -> 提示词长度：{len(usr_prompt)}，耗时：{round(time.time() - tt, 2)}秒')
    return result, task_id


def request_llm(llm, messages, stream=False, temperature=None, extra=None):
    base = llm.get("base_url")
    api_key = llm.get("api_key")
    model = llm.get("model_name") or llm.get("model")
    if not base or not api_key or not model:
        raise ValueError("缺少 llm_service 配置项（base_url、api_key、model_name）")

    url = base.rstrip("/")

    payload = {
        "model": model,
        "messages": messages,
        "stream": stream
    }
    if temperature is not None:
        payload["temperature"] = temperature
    if extra:
        payload.update(extra)

    logger.info(f"LLM request ===> url: {url}, payload: {payload}")
    payload = json.dumps(payload)
    headers = {
        "Host": "msmp-llm.spdbbiz.com",
        # "Authorization": f"Bearer {api_key}",
        "Authorization": api_key,
        "Content-Type": "application/json"
    }
    # 原始是json=payload
    r = requests.post(
        url,
        headers=headers,
        data=payload,
        timeout=120
    )
    if r.status_code != 200:
        logger.error(f"LLM request failed: {r.text}")
        raise RuntimeError(r.text)
    return r.json()


def _call_llm(llm_service, system_prompt, user_content):
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ]
    try:
        r = request_llm(llm_service, messages)
        return r["choices"][0]["message"]["content"]
    except Exception as e:
        logger.exception("_call_llm failed")
        raise e


def parse_markdown_to_tree(markdown, tree_level):
    # 1. 处理层数参数：确保是有效数字，且最多限制为5层，最少为1层
    try:
        # 转换为整数，防止传入字符串等非数字类型
        tree_level = int(tree_level)
        # 限制层数范围：1 <= tree_level <= 5
        tree_level = max(1, min(tree_level, 5))
    except (ValueError, TypeError):
        # 若参数无效，默认使用1层
        tree_level = 2

    lines = markdown.splitlines()
    tree = {"name": "Root", "children": []}
    stack = [tree]

    for line in lines:
        match = re.match(r"(#+)\s+(.*)", line)
        if match:
            # 2. 获取当前标题的层级（#的数量）
            current_level = len(match.group(1))
            title = match.group(2)

            # 3. 仅处理层级 <= 设定的tree_level的标题
            if current_level > tree_level:
                continue

            node = {"name": title, "children": []}

            # 修复原代码栈操作的bug：调整栈的长度到当前层级-1（原逻辑会重复append）
            while len(stack) > current_level:
                stack.pop()

            # 将当前节点添加到父节点的children中
            if stack:
                stack[-1]["children"].append(node)
            else:
                tree["children"].append(node)
            # 将当前节点入栈，供子节点使用
            stack.append(node)

    return tree


def generate_segments_summary(llm_service, summary_config, summary_type, contents, prompt, sys_prompt='你是一个强大的助手', log_prefix=''):
    """
    调用qwen大模型接口对指定文档切片进行分段推理总结

    参数：
    doc_id     (str): 文档uuid
    contents  (list): 文档切片
    prompt     (str): 用户提示词模板
    sys_prompt (str): 系统提示词内容
    log_prefix (str): 日志前缀

    返回：
    分段推理总结结果，类型：dict
    """
    segment_dic = {}
    all_knowledge_graphs = []
    summary_max_workers = int(summary_config['summary_max_workers'])
    tree_level = int(summary_config['tree_level'])

    # 串行
    if summary_max_workers <= 1:
        for index, content in enumerate(contents):
            usr_prompt = prompt.format(content=content)
            task_id = f'id-{index + 1}'
            task_desc = f'文档分段-总结（第{index + 1}个切片）'
            result, task_id = qwen_task(llm_service, summary_config, summary_type, usr_prompt, sys_prompt, task_id, task_desc, log_prefix)
            segment_dic[task_id] = result
            all_knowledge_graphs.append(result)
        if summary_type == "tree":
            data2 = "\n\n".join(all_knowledge_graphs)
            result2 = parse_markdown_to_tree(data2, tree_level)
            return [result2]
        else:
            return segment_dic

    # 并行
    max_workers = min(summary_max_workers, 3)
    with cf.ThreadPoolExecutor(max_workers=max_workers) as executor:
        tasks = []
        for index, content in enumerate(contents):
            usr_prompt = prompt.format(content=content)
            task_id = f'id-{index + 1}'
            task_desc = f'文档分段-总结（第{index + 1}个切片）'
            tasks.append(executor.submit(qwen_task, usr_prompt, sys_prompt, task_id, task_desc, log_prefix))

        for task in cf.as_completed(tasks):
            result, task_id = task.result()
            segment_dic[task_id] = result
            all_knowledge_graphs.append(result)

    if summary_type == "tree":
        data2 = "\n\n".join(all_knowledge_graphs)
        result2 = parse_markdown_to_tree(data2, tree_level)
        return [result2]
    else:
        return segment_dic


def generate_summary(doc_type, contents, summary_type, llm_service, summary_config):
    """
    调用qwen大模型推理生成总结

    参数：
    contents  (list): 文档切片

    返回：
    指定文档的总结摘要，类型：str
    """
    time1 = time.time()
    log_prefix = summary_type
    segment_cnt = len(contents)

    # 1. 获取提示模板
    if doc_type is None:
        doc_type = 'other'
    category, role, prompt, items, remove_dup_prompt = prompt_match(doc_type)
    if summary_type == "tree":
        prompt = tree_prompt
        log_prefix = "tree"

    # 2. 分段推理总结
    segment_dic = generate_segments_summary(llm_service, summary_config, summary_type, contents, prompt, sys_prompt=role, log_prefix=log_prefix)

    if summary_type == "tree":
        logger.info(f'文档要点总结处理完成，耗时：{round(time.time() - time1, 2)}')
        return segment_dic

    summary_dic = {item: [] for item in items}
    for idx in range(segment_cnt):
        result = segment_dic[f'id-{idx + 1}']
        if isinstance(result, list):
            # 将列表转为字典
            result = {str(i): item for i, item in enumerate(result)}
        for k in summary_dic.keys():
            data = result.get(k, "")
            text_tmp = '\n'.join([f'{i + 1}.{item}' for i, item in enumerate(data)]) if isinstance(data, list) else str(data)
            text = text_tmp.strip().replace('\\n', '\n')
            summary_dic[k].append(text)

    segment_summary = dumps_summary(summary_dic)
    if segment_cnt == 1:
        return segment_summary

    # 3. 总结推理总结
    rd_prompt = remove_dup_prompt.format(content=segment_summary)
    task_desc = f'文档总结'
    result, _ = qwen_task(llm_service, summary_config, summary_type, rd_prompt, task_desc=task_desc, log_prefix=log_prefix)
    return dumps_summary(result)


def parse_and_cut_for_summary(content, summary_config):
    """
    资讯文档解析、截断、切割处理

    参数：
    file_data (bytes): 文档二进制格式的内容
    file_name   (str): 文档名称
    max_len     (int): 段落最大字数
    max_words   (int): 文档最大字数
    min_words   (int): 文档最小字数

    返回：
    解析后文档的总字数，总字数是否小于文档最小字数限制，经过截断、切割后得到的文档段落列表，类型：tuple
    """
    min_words = int(summary_config['summary_min_words'])
    max_len = int(summary_config['summary_max_len'])
    max_words = int(summary_config['summary_max_words'])

    wds_cnt = len(content)
    if wds_cnt <= min_words:
        # return wds_cnt, True, []
        return wds_cnt, pd.DataFrame(columns=['content_no', 'content'])

    # 截断
    if max_words > 0 and wds_cnt > max_words:
        content = content[:max_words]

    # 切割
    contents = cut_for_summary(content, max_len)

    # 合并
    contents, idx_list = merge_for_summary(contents, max_len)
    df = pd.DataFrame({"content_no": idx_list, "content": contents})

    return wds_cnt, df


def recursive_cut_and_strip(text, patterns, depth, max_len):
    """
    递归分割文本，并删除分割得到的每个段落起始位置的换行符

    参数：
    text         (str): 待分割的文本
    patterns List[str]: 分割符列表
    depth        (int): 分割符在列表中的位置
    max_len      (int): 段落最大长度

    返回：
    文本分割并处理之后得到的段落列表，类型：List[str]
    """
    contents = recursive_cut(text, patterns, depth, max_len)
    for i, content in enumerate(contents):
        if len(content) > 0 and content[0] == '\n':
            contents[i] = content[1:]
    return contents


def recursive_cut(text, patterns, depth, max_len):
    """
    递归分割文本

    参数：
    text         (str): 待分割的文本
    patterns List[str]: 分割符列表
    depth        (int): 分割符在列表中的位置
    max_len      (int): 段落最大长度

    返回：
    分割后的段落列表，类型：List[str]
    """
    if depth == len(patterns):
        # 增加兜底切分措施，如果文本长度超过限制，强制按照长度切分
        if len(text) > max_len:
            result = []
            for i in range(0, len(text), max_len):
                result.append(text[i:i + max_len])
            return result
        return [text]

    chunks = []
    texts = []
    pattern = r'' + patterns[depth]
    matches = re.finditer(pattern, text)

    poses = [match.start() for match in matches]
    poses.append(len(text))
    poses = [0] + poses

    if len(poses) == 2:
        return recursive_cut(text, patterns, depth + 1, max_len)

    for i in range(len(poses) - 1):
        sub_text = text[poses[i]:poses[i + 1]]
        if len(sub_text) > 0:
            chunks.append(sub_text)

    n = len(chunks)
    pos = 0
    pre_text = ""
    while n:
        cur_text = chunks[pos]
        pre_len = len(pre_text)
        cur_len = len(cur_text)

        if pre_len == 0:
            if cur_len <= max_len:
                pre_text = cur_text
            else:
                texts.extend(recursive_cut(cur_text, patterns, depth + 1, max_len))
                pre_text = ""
        else:
            if pre_len + cur_len <= max_len:
                pre_text += cur_text
            else:
                texts.append(pre_text)
                pre_text = ""
                continue

        n -= 1
        pos += 1

    if len(pre_text) > 0:
        texts.append(pre_text)

    return texts


def truncate_for_summary(texts, max_len):
    """
    文档内容截断 - 总结
    参数：
    texts (List[str]): 文档分割得到的段落列表
    max_len     (int): 预先设定的文档最大长度
    返回：
    截断后的段落列表，类型List[str]
    """
    ans = []
    cnt = 0
    for text in texts:
        ans.append(text)
        cnt += len(text)
        if cnt >= max_len:
            break
    return ans


def merge_for_summary(contents, max_size):
    """
    文档切片合并

    参数：
    contents (list[str]): 待合并的切片列表
    max_size       (int):

    返回：
    合并后的切片列表，类型：list[str]
    """
    cnt = len(contents)
    if cnt < 2:
        content_no=''
        if cnt == 1:
            content_no=f'cut_1'
        return contents,content_no

    segments = []
    idx_list = []
    segment = ''
    idx = 0
    while idx < cnt:
        splitor = '\n' if len(segment) > 0 else ''
        segment += splitor + contents[idx]
        if idx == cnt - 1 or len(segment) + len(contents[idx + 1]) > max_size + 1:
            segments.append(segment)
            idx_list.append(f'cut_{idx+1}')
            segment = ''
        idx += 1
    return segments,idx_list


def cut_for_summary(text, size):
    """
    文档内容分割 - 总结

    参数：
    text (str): 待切割的文本
    size (int): 段落最大长度

    返回：
    文档各个段落列表，类型：List[str]
    """
    if len(text) < size:
        return [text]

    return recursive_cut_and_strip(text, summary_split_methods, 0, size)


def get_summary(summary_type, llm_service, contents, summary_config):
    summary_list = []

    for indx, content_dict in enumerate(contents):
        segment_summary_dict = {}
        content = content_dict['content']
        doc_name = content_dict['doc_name']
        # 1、长文本切分
        wds_cnt, content_df = parse_and_cut_for_summary(content, summary_config)
        logger.info(summary_type + f'文档字数：{wds_cnt}，切片数：{len(content_df)}')
        contents = content_df['content']
        # 2、调用大模型生成推理总结
        doc_type = get_doc_type(content_dict['doc_name'])
        segment_summary = generate_summary(doc_type, contents, summary_type, llm_service, summary_config)
        segment_summary_dict['doc_name'] = doc_name
        segment_summary_dict['segment_summary'] = segment_summary
        summary_str = json.dumps(segment_summary_dict, ensure_ascii=False)
        summary_list.append({"result": summary_str})

    if summary_type == "tree":
        return {
            "success": True,
            "summary_type": summary_type,
            "summary": [],
            "tree_summary": summary_list
        }
    else:
        return {
            "success": True,
            "summary_type": summary_type,
            "summary": summary_list,
            "tree_summary": []
        }
