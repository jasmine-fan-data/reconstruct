# -*- coding: utf-8 -*-
import os.path
import sqlite3
from typing import List, Dict, Any, Optional

import pandas as pd

from log import logger


def get_kpi_list_by_mapped_indices(mapped_indices: List[Dict[str, Any]]):
    """
    从指标映射结果中获取指标清单
    参数:
    - mapped_indices: 指标映射结果列表
    返回:
    - kpi_list_groups: 指标列表
    """

    if not mapped_indices:
        return {}

    kpi_list_groups = {}
    kpi_map = {}
    for idx in mapped_indices:
        kpi_name = idx.get("kpi_name")
        kpi_id = idx.get("kpi_id")

        kpi_map[kpi_id] = kpi_name
    return kpi_map


def articulation_relationship_query(emp_id, kpi_list_id):
    """
    提供对树形数据结构的完整操作查询操作，实现勾稽关系查询
    """
    hit = False
    full_kpi_name_list = []
    if kpi_list_id:
        for index_item in kpi_list_id:

            # 获取根节点的id
            ancestors_node_id = get_ancestors_node_id('1', index_item, True, True)

            print(f"ancestors_node_id的值{ancestors_node_id}数据ancestors_node_id的类型{type(ancestors_node_id)}")
            # 通用判断：只要不为None、不为空DataFrame，不为0/NaN,就视为有数据。
            # if pd.notna(ancestors_node_id) and not (isinstance(ancestors_node_id, (pd.DataFrame, pd.Series)) and ancestors_node_id.empty):
            if ancestors_node_id.any(axis=None):

                # 获取指标的勾稽关系,所有子节点，包含自身。
                full_path = get_descendants('1', str(ancestors_node_id), True, True, True,
                                            None, )
                if full_path:
                    full_kpi_name_node = []
                    for node in full_path:
                        node_name = f"{'&nbsp;&nbsp;&nbsp;&nbsp;' * node['depth']}|--{node['node_name']}(深度：{node['depth']})<br />"
                        full_kpi_name_node = full_kpi_name_node + [node_name]


                    if not full_kpi_name_list:
                        full_kpi_name_list = full_kpi_name_node
                        print(f"full_kpi_name_list最终返回结果{full_kpi_name_list}")
                    else:
                        full_kpi_name_list = [full_kpi_name_list, full_kpi_name_node]
                        hit = True
                        print(f"full_kpi_name_list1最终返回结果{full_kpi_name_list}")
                    print(f"full_kpi_name_list2最终返回结果{full_kpi_name_list}")
                else:
                    print(f"勾稽关系查询失败！")
            else:
                print(f"此指标不存在勾稽关系！{full_kpi_name_list}")
                full_kpi_name_node = ["勾稽关系不存在,请核实指标！"]
                if full_kpi_name_list:

                    full_kpi_name_list = [full_kpi_name_list, full_kpi_name_node]
                else:
                    full_kpi_name_list = full_kpi_name_node
                hit = False
        print(f"返回值full_kpi_name_list最终返回结果{full_kpi_name_list}")
    return full_kpi_name_list, hit


def get_descendants(
        tree_id: str,
        node_id: str,
        include_self,
        if_depth,
        sort,
        max_depth: Optional[int] = None
) -> List[Dict]:
    """
    获取节点的所有后代节点

    参数:
        tree_id: 树的ID
        node_id: 节点ID
        include_self: 是否包含节点本身 (可选，默认True)
        sort:排序方式 Ture、按照node_business_id排序，False、按照深度depth排序
        max_depth: 最大深度限制 (可选，默认无限制)

    返回:
        后代节点列表，每个节点包含完整信息和深度
    """

    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    index_qa_node_closure_file = os.path.join(BASE_DIR, "data", "index_qa_node_closure.xlsx")
    index_qa_nodes_file = os.path.join(BASE_DIR, "data", "index_qa_nodes.xlsx")
    # excel数据路径
    # index_qa_node_closure_file = "data/index_qa_node_closure.xlsx"
    # index_qa_nodes_file = "data/index_qa_nodes.xlsx"

    # 读取Excel 到DataFrame(相当于内存表)
    df = pd.read_excel(index_qa_node_closure_file, sheet_name="Sheet1", engine="openpyxl")
    df_note = pd.read_excel(index_qa_nodes_file, sheet_name="Sheet1", engine="openpyxl")

    # 连接SQLite数据库(:memory:代表只在内存中运行，完全不建表，不写文件)
    conn = sqlite3.connect(":memory:")

    # 添加index_qa_node_closure.xlsx到数据库表index_qa_node_closure中
    df.to_sql("index_qa_node_closure", conn, index=False, if_exists="replace")
    # 添加index_qa_nodes.xlsx到数据库表index_qa_nodes中
    df_note.to_sql("index_qa_nodes", conn, index=False, if_exists="replace")

    query = """
                SELECT n.node_name,nc.depth
                FROM index_qa_nodes n
                JOIN index_qa_node_closure nc ON n.node_id = nc.descendant_id
                WHERE nc.ancestor_id = '""" + node_id + """'
                  AND nc.tree_id = '""" + tree_id + """'"""


    # 如果不包含自身，添加深度大于0的条件
    if not include_self:
        query += " AND nc.depth > 0"

    # 如果指定了最大深度，添加深度限制条件
    if max_depth is not None:
        query += " AND nc.depth <= ?"

    # 按深度和按照和node_business_id排序，索引排序结果
    if sort:
        query += " ORDER BY n.node_business_id"
    else:
        query += " ORDER BY nc.depth,n.order_index"

    #print(f"query的值是{query}")
    path_parts = pd.read_sql(query, conn)
    if not path_parts.empty:

        print(f"path_parts的值是{path_parts}")

        # 是否包含深度depth
        if not if_depth:
            path_parts = path_parts[['node_name']].to_dict("records")
        else:
            path_parts = path_parts[['node_name', 'depth']].to_dict("records")
        # 用分隔符连接成完整路径
    conn.close()
    print(f"path_parts最终输出的值是{path_parts}")
    return path_parts


def get_ancestors_node_id(
        tree_id: str,
        node_business_id: str,
        include_self,
        if_depth
) -> List[Dict]:
    """
    获取节点的祖先根节点

    参数:
        tree_id: 树的ID
        node_business_id: 指标ID
        include_self: 是否包含节点本身 (可选，默认True)

    返回:
        祖先节点列表
    """

    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    index_qa_node_closure_file = os.path.join(BASE_DIR, "data", "index_qa_node_closure.xlsx")
    index_qa_nodes_file = os.path.join(BASE_DIR, "data", "index_qa_nodes.xlsx")


    # excel数据路径
    # index_qa_node_closure_file = "data/index_qa_node_closure.xlsx"
    # index_qa_nodes_file = "data/index_qa_nodes.xlsx"

    # 读取Excel 到DataFrame(相当于内存表)
    df = pd.read_excel(index_qa_node_closure_file, sheet_name="Sheet1", engine="openpyxl")
    df_note = pd.read_excel(index_qa_nodes_file, sheet_name="Sheet1", engine="openpyxl")

    # 连接SQLite数据库(:memory:代表只在内存中运行，完全不建表，不写文件)
    conn = sqlite3.connect(":memory:")

    # 添加index_qa_node_closure.xlsx到数据库表index_qa_node_closure中
    df.to_sql("index_qa_node_closure", conn, index=False, if_exists="replace")
    # 添加index_qa_nodes.xlsx到数据库表index_qa_nodes中
    df_note.to_sql("index_qa_nodes", conn, index=False, if_exists="replace")
    # 构建查询语句，通过闭包表快速查找所有祖先
    query = """
                SELECT n.node_id
                FROM index_qa_nodes n
                JOIN index_qa_node_closure nc ON n.node_id = nc.ancestor_id
                WHERE nc.descendant_id = (select m.node_id from index_qa_nodes m where m.node_business_id = '""" + node_business_id + """' limit 1)
                  AND nc.tree_id = '""" + tree_id + """'"""
    #print(f"查询根节点query的值是{query}")
    # 如果不包含自身，添加深度大于0的条件
    if not include_self:
        query += " AND nc.depth > 0"

    # 按深度升序排序结果 (直接父节点在前，根节点在后)
    query += " ORDER BY nc.depth DESC"

    path_parts = pd.read_sql(query, conn)
    print(f"path_parts的值{path_parts}")
    if not path_parts.empty:
        # 提取根节点id
        path_parts = path_parts.iloc[0]['node_id']
    conn.close()
    return path_parts
