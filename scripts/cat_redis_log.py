# -*- coding: utf-8 -*-

"""
Redis日志查看脚本
"""

import sys
import json
import yaml
from pathlib import Path
from redis.cluster import RedisCluster, ClusterNode
from datetime import datetime


if __name__ == "__main__":

    # trace_id = "trace_1763913018290_4451dda1"     # 模板的
    # trace_id = "trace_1763913018290_4451dda2"   # 算子的
    trace_id = "trace_1763913018290_4451dda3"   # 打包的

    print(f"正在查看trace_id: {trace_id}")

    # 查找配置文件
    config_paths = [
        Path.cwd() / "config" / "config.yaml"
    ]

    config_file = None
    for path in config_paths:
        if path.exists():
            config_file = path
            break

    if not config_file:
        print("错误: 未找到配置文件 config.yaml")
        sys.exit(1)

    # 读取配置
    with open(config_file, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    redis_config = config.get('redis_logs', {})
    if not redis_config.get('enable_stdout_logs', False):
        print("错误: Redis日志功能未启用")
        sys.exit(1)

    # 解析Redis集群节点
    nodes = []
    nodes_str = redis_config.get('nodes', '')
    for node in nodes_str.split(','):
        node = node.strip()
        if ':' in node:
            host, port = node.split(':')
            nodes.append(ClusterNode(host.strip(), int(port.strip())))

    if not nodes:
        print("错误: 未配置Redis节点")
        sys.exit(1)

    # 连接Redis集群
    try:
        client = RedisCluster(
            startup_nodes=nodes,
            username=redis_config.get('username', ''),
            password=redis_config.get('password', ''),
            decode_responses=True,
            skip_full_coverage_check=True
        )
        client.ping()
        print("Redis连接成功")
    except Exception as e:
        print(f"Redis连接失败: {e}")
        sys.exit(1)

    # 构建Stream键
    stream_prefix = redis_config.get('stream_prefix', 'stdout_logs:')
    stream_key = f"{stream_prefix}{trace_id}"

    # 检查Stream是否存在
    if not client.exists(stream_key):
        print(f"未找到Trace ID为 {trace_id} 的日志")

        # 显示所有可用的trace_id
        pattern = stream_prefix + '*'
        all_streams = client.keys(pattern)
        if all_streams:
            print(f"\n可用的Trace ID:")
            for stream in sorted(all_streams):
                stream_trace_id = stream.replace(stream_prefix, '')
                print(f"  - {stream_trace_id}")
        sys.exit(0)

    # 获取所有日志（按时间顺序）
    entries = client.xrange(stream_key, min='-', max='+')

    if not entries:
        print(f"Trace ID {trace_id} 的日志为空")
        client.close()
        sys.exit(0)

    print(f"Trace ID: {trace_id}")
    print(f"日志条数: {len(entries)}")
    print("=" * 100)

    # 按顺序打印日志
    for i, (entry_id, entry_data) in enumerate(entries, 1):
        try:
            log_data = {}
            extra_data = {}
            for key, value in entry_data.items():
                if key.startswith('extra_'):
                    field_name = key[6:]
                    try:
                        extra_data[field_name] = json.loads(value)
                    except:
                        extra_data[field_name] = value
                else:
                    log_data[key] = value

            if extra_data:
                log_data['extra'] = extra_data

            timestamp = log_data.get('timestamp', '')
            level = log_data.get('level', 'INFO')
            service = log_data.get('service', '')
            message = log_data.get('message', '')

            try:
                dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                timestamp = dt.strftime("%Y-%m-%d %H:%M:%S")
            except:
                pass

            print(f"[{timestamp}] [{level}] {service}: {message}")

            error = log_data.get('error')
            if error:
                print(f"  错误: {error}")

            stack_trace = log_data.get('stack_trace')
            if stack_trace:
                print(f"  堆栈追踪:")
                for line in stack_trace.split('\n'):
                    if line.strip():
                        print(f"    {line}")

        except Exception as e:
            print(f"解析日志条目失败: {e}")
            print(f"原始数据: {entry_data}")
            print()

    client.close()
    print("=" * 100)
    print("日志查看完成")