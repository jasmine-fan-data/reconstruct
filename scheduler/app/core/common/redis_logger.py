# -*- coding: utf-8 -*-

import json
import threading
import time
from queue import Queue, Empty
from typing import Dict, Any, List
import socket
from redis.cluster import RedisCluster, ClusterNode
from loguru import logger as loguru_logger

from .config_manager import ConfigManager
from ..utils.time_utils import TimeUtils


class RedisLogger:
    """Redis日志客户端"""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialize()
        return cls._instance

    def _initialize(self):
        """初始化Redis连接"""
        self.config_manager = ConfigManager()
        redis_config = self.config_manager.get('redis_logs', {})

        if not redis_config.get('enable_stdout_logs', False):
            self.enabled = False
            loguru_logger.info("Redis日志功能已禁用")
            return

        self.enabled = True
        self.service_name = "engine"
        self.stream_prefix = redis_config.get('stream_prefix', 'engine_logs:')
        self.stream_max_len = redis_config.get('stream_max_len', 10000)
        self.stream_ttl_hours = redis_config.get('stream_ttl_hours', 24)
        self.batch_size = redis_config.get('batch_size', 50)
        self.flush_interval = redis_config.get('flush_interval', 0.5)
        self.min_level = redis_config.get('min_level', 'INFO')
        self.host_name = socket.gethostname()

        # 解析节点配置
        nodes_str = redis_config.get('nodes', '')
        self.nodes = self._parse_nodes(nodes_str)

        # Redis连接参数
        self.redis_params = {
            'username': redis_config.get('username', ''),
            'password': redis_config.get('password', ''),
            'decode_responses': redis_config.get('decode_responses', True),
            'skip_full_coverage_check': redis_config.get('skip_full_coverage_check', False),
            'max_connections': redis_config.get('max_connections', 50),
            'max_connections_per_node': redis_config.get('max_connections_per_node', 50),
        }

        # 立即连接Redis
        try:
            self._connect()
            loguru_logger.info(f"Redis日志客户端连接成功，服务名: {self.service_name}")
        except Exception as e:
            loguru_logger.error(f"Redis连接初始化失败: {e}")
            self.enabled = False
            return

        # 初始化队列和线程
        self._buffer = Queue()
        self._running = True
        self._flush_thread = None

        # 启动后台线程
        self._start()

    def _parse_nodes(self, nodes_str: str) -> List[Dict[str, Any]]:
        """解析Redis集群节点配置"""
        nodes = []
        for node in nodes_str.split(','):
            node = node.strip()
            if ':' in node:
                host, port = node.split(':')
                nodes.append({
                    'host': host.strip(),
                    'port': int(port.strip())
                })
        return nodes

    def _connect(self):
        """连接Redis集群"""
        if not self.nodes:
            raise ValueError("没有配置Redis节点")

        startup_nodes = [ClusterNode(node['host'], node['port']) for node in self.nodes]

        try:
            self._client = RedisCluster(
                startup_nodes=startup_nodes,
                **self.redis_params
            )
            self._client.ping()
            loguru_logger.info(f"Redis集群连接成功，节点数: {len(self.nodes)}")
        except Exception as e:
            loguru_logger.error(f"Redis集群连接失败: {e}")
            raise

    def _start(self):
        """启动后台刷新线程"""
        if not self.enabled:
            return

        self._running = True
        self._flush_thread = threading.Thread(
            target=self._flush_loop,
            daemon=True,
            name="redis_logger_flush"
        )
        self._flush_thread.start()

        loguru_logger.debug("Redis日志后台刷新线程已启动")

    def _flush_loop(self):
        """后台刷新循环"""
        while self._running:
            time.sleep(self.flush_interval)
            try:
                self._flush_buffer()
            except Exception as e:
                loguru_logger.error(f"刷新日志缓冲区失败: {e}")

    def _flush_buffer(self):
        """刷新缓冲区到Redis"""
        if not self._client or self._buffer.empty():
            return

        entries = []
        while len(entries) < self.batch_size:
            try:
                entry = self._buffer.get_nowait()
                entries.append(entry)
            except Empty:
                break

        if entries:
            try:
                pipe = self._client.pipeline()
                for entry in entries:
                    stream_key = f"{self.stream_prefix}{entry.get('trace_id', 'default')}"

                    stream_fields = {}
                    for key, value in entry.items():
                        if key == 'extra':
                            continue
                        if isinstance(value, (dict, list)):
                            stream_fields[key] = json.dumps(value, ensure_ascii=False)
                        else:
                            stream_fields[key] = str(value)

                    # 写入Stream
                    pipe.xadd(
                        stream_key,
                        stream_fields,
                        maxlen=self.stream_max_len,
                        approximate=True
                    )

                    # 设置过期时间
                    pipe.expire(stream_key, self.stream_ttl_hours * 3600)

                pipe.execute()
                loguru_logger.debug(f"已发送执行日志到Redis")

            except Exception as e:
                loguru_logger.error(f"发送日志到Redis失败: {e}")
                # 将失败的条目重新放回队列
                for entry in entries:
                    self._buffer.put(entry)

    def log(self, trace_id: str, level: str, message: str, extra: Dict[str, Any] = None, service_name: str = None):
        """记录日志"""
        if not self.enabled:
            return

        # 检查日志级别
        level_map = {
            'DEBUG': 10, 'INFO': 20, 'WARNING': 30,
            'ERROR': 40, 'CRITICAL': 50
        }
        min_level_value = level_map.get(self.min_level.upper(), 20)
        current_level_value = level_map.get(level.upper(), 20)

        if current_level_value < min_level_value:
            return

        log_entry = {
            'log_id': str(time.time_ns()),
            'timestamp': TimeUtils.get_formatted_time_iso(),
            'level': level,
            'service': service_name or self.service_name,
            'host': self.host_name,
            'trace_id': trace_id,
            'message': message,
            'pid': threading.get_ident(),
        }

        self._buffer.put(log_entry)

        # 如果缓冲区满了，立即刷新
        if self._buffer.qsize() >= self.batch_size:
            threading.Thread(target=self._flush_buffer, daemon=True).start()

    def log_execution_start(self, trace_id: str, execution_type: str, details: Dict[str, Any],
                            service_name: str = None):
        """记录执行开始"""
        # 将重要信息直接放在顶层字段中
        log_entry = {
            'log_id': str(time.time_ns()),
            'timestamp': TimeUtils.get_formatted_time_iso(),
            'level': 'INFO',
            'service': service_name or self.service_name,
            'host': self.host_name,
            'trace_id': trace_id,
            'message': f"开始执行{execution_type}",
            'pid': threading.get_ident(),
            'event': 'execution_start',
            'execution_type': execution_type,
        }

        # 合并details中的其他重要信息
        for key, value in details.items():
            if key not in log_entry:
                if isinstance(value, (dict, list)):
                    log_entry[key] = json.dumps(value, ensure_ascii=False)
                else:
                    log_entry[key] = str(value)

        self._buffer.put(log_entry)

    def log_execution_end(self, trace_id: str, execution_type: str, status: str,
                          duration_ms: int, details: Dict[str, Any], service_name: str = None):
        """记录执行结束"""
        log_entry = {
            'log_id': str(time.time_ns()),
            'timestamp': TimeUtils.get_formatted_time_iso(),
            'level': 'INFO',
            'service': service_name or self.service_name,
            'host': self.host_name,
            'trace_id': trace_id,
            'message': f"{execution_type}执行{'成功' if status == 'success' else '失败'}，耗时{duration_ms}ms",
            'pid': threading.get_ident(),
            'event': 'execution_end',
            'execution_type': execution_type,
            'status': status,
            'duration_ms': str(duration_ms),
        }

        # 合并details中的其他重要信息
        for key, value in details.items():
            if key not in log_entry:
                if isinstance(value, (dict, list)):
                    log_entry[key] = json.dumps(value, ensure_ascii=False)
                else:
                    log_entry[key] = str(value)

        self._buffer.put(log_entry)

    def log_operator_execution(self, trace_id: str, operator_info: Dict[str, Any],
                               status: str, duration_ms: int, error: str = None, service_name: str = None):
        """记录算子执行"""
        status_map = {
            'started': '开始执行',
            'success': '执行成功',
            'fail': '执行失败'
        }

        status_text = status_map.get(status, status)

        log_entry = {
            'log_id': str(time.time_ns()),
            'timestamp': TimeUtils.get_formatted_time_iso(),
            'level': 'INFO' if status == 'success' else 'ERROR',
            'service': service_name or self.service_name,
            'host': self.host_name,
            'trace_id': trace_id,
            'message': f"算子{operator_info.get('operator_name')}{status_text}，耗时{duration_ms}ms",
            'pid': threading.get_ident(),
            'event': 'operator_execution',
            'operator_code': operator_info.get('operator_code'),
            'operator_name': operator_info.get('operator_name'),
            'operator_version': operator_info.get('operator_version'),
            'status': status,
            'duration_ms': str(duration_ms),
        }

        if error:
            log_entry['error'] = error

        self._buffer.put(log_entry)

    def shutdown(self):
        """关闭客户端"""
        self._running = False
        if self._flush_thread:
            self._flush_thread.join(timeout=5)
        self._flush_buffer()
        if self._client:
            self._client.close()
        loguru_logger.info("Redis日志客户端已关闭")