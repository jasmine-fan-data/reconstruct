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
            loguru_logger.info("Redis日志功能已禁用（配置未启用）")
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

        nodes_str = redis_config.get('nodes', '')
        self.nodes = self._parse_nodes(nodes_str)
        if not self.nodes:
            loguru_logger.error("Redis日志功能配置了启用，但未配置任何节点")
            self.enabled = False
            return

        self.redis_params = {
            'username': redis_config.get('username', ''),
            'password': redis_config.get('password', ''),
            'decode_responses': redis_config.get('decode_responses', True),
            'skip_full_coverage_check': redis_config.get('skip_full_coverage_check', False),
            'max_connections': redis_config.get('max_connections', 50),
            'max_connections_per_node': redis_config.get('max_connections_per_node', 50),
        }

        try:
            self._connect()
            loguru_logger.info(f"Redis日志客户端连接成功，服务名: {self.service_name}, 节点数: {len(self.nodes)}")
        except Exception as e:
            loguru_logger.error(f"Redis连接初始化失败: {e}")
            self.enabled = False
            return

        self._buffer = Queue()
        self._running = True
        self._flush_thread = None
        self._start()

    def _parse_nodes(self, nodes_str: str) -> List[Dict[str, Any]]:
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
        if not self.nodes:
            raise ValueError("没有配置Redis节点")

        startup_nodes = [ClusterNode(node['host'], node['port']) for node in self.nodes]

        try:
            self._client = RedisCluster(
                startup_nodes=startup_nodes,
                **self.redis_params
            )
            self._client.ping()
            loguru_logger.debug("Redis集群ping成功")
        except Exception as e:
            loguru_logger.error(f"Redis集群连接失败: {e}")
            raise

    def _start(self):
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
        while self._running:
            time.sleep(self.flush_interval)
            try:
                self._flush_buffer()
            except Exception as e:
                loguru_logger.error(f"刷新日志缓冲区失败: {e}")

    def _flush_buffer(self):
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

                    pipe.xadd(
                        stream_key,
                        stream_fields,
                        maxlen=self.stream_max_len,
                        approximate=True
                    )
                    pipe.expire(stream_key, self.stream_ttl_hours * 3600)

                pipe.execute()
                loguru_logger.trace(f"已发送 {len(entries)} 条执行日志到Redis")

            except Exception as e:
                loguru_logger.error(f"发送日志到Redis失败: {e}")
                for entry in entries:
                    self._buffer.put(entry)

    def log(self, trace_id: str, level: str, message: str, extra: Dict[str, Any] = None, service_name: str = None):
        if not self.enabled:
            return

        level_map = {'DEBUG': 10, 'INFO': 20, 'WARNING': 30, 'ERROR': 40, 'CRITICAL': 50}
        min_level_value = level_map.get(self.min_level.upper(), 20)
        current_level_value = level_map.get(level.upper(), 20)

        if current_level_value < min_level_value:
            return

        log_entry = {
            'log_id': str(time.time_ns()),
            'timestamp': TimeUtils.get_formatted_time_iso(),
            'level': level.upper(),
            'service': service_name or self.service_name,
            'host': self.host_name,
            'trace_id': trace_id,
            'message': message,
            'pid': threading.get_ident(),
        }

        if extra:
            log_entry['extra'] = json.dumps(extra, ensure_ascii=False)

        self._buffer.put(log_entry)

        if self._buffer.qsize() >= self.batch_size:
            threading.Thread(target=self._flush_buffer, daemon=True).start()

    def log_execution_start(self, trace_id: str, execution_type: str, details: Dict[str, Any],
                            service_name: str = None):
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

        for key, value in details.items():
            if key not in log_entry:
                if isinstance(value, (dict, list)):
                    log_entry[key] = json.dumps(value, ensure_ascii=False)
                else:
                    log_entry[key] = str(value)

        self._buffer.put(log_entry)

    def log_execution_end(self, trace_id: str, execution_type: str, status: str,
                          duration_ms: int, details: Dict[str, Any], service_name: str = None):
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

        for key, value in details.items():
            if key not in log_entry:
                if isinstance(value, (dict, list)):
                    log_entry[key] = json.dumps(value, ensure_ascii=False)
                else:
                    log_entry[key] = str(value)

        self._buffer.put(log_entry)

    def log_operator_execution(self, trace_id: str, operator_info: Dict[str, Any],
                               status: str, duration_ms: int, error: str = None, service_name: str = None):
        status_map = {'started': '开始执行', 'success': '执行成功', 'fail': '执行失败'}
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
        self._running = False
        if self._flush_thread:
            self._flush_thread.join(timeout=5)
        self._flush_buffer()
        if self._client:
            self._client.close()
        loguru_logger.info("Redis日志客户端已关闭")