from __future__ import annotations

from typing import Any, Dict, List
import mysql.connector
from mysql.connector import pooling
from loguru import logger
from app.config import get_settings

settings = get_settings()


class DBClient:
    def __init__(self) -> None:
        self.pool = pooling.MySQLConnectionPool(
            pool_name="langgraph_runtime_pool",
            pool_size=5,
            host=settings.db_host,
            port=settings.db_port,
            user=settings.db_user,
            password=settings.db_password,
            database=settings.db_name,
        )

    def get_conn(self):
        return self.pool.get_connection()

    def get_operator(self, operator_id: int) -> Dict[str, Any]:
        sql = (
            "SELECT id, name, endpoint, timeout_ms, retry_times "
            "FROM qa_operator WHERE id = %s"
        )
        with self.get_conn() as conn, conn.cursor(dictionary=True) as cur:
            cur.execute(sql, (operator_id,))
            row = cur.fetchone()
            if not row:
                raise ValueError(f"operator not found: {operator_id}")
            if row.get("timeout_ms") is None:
                row["timeout_ms"] = settings.operator_http_timeout * 1000
            if row.get("retry_times") is None:
                row["retry_times"] = settings.operator_http_retry
            return row

    def log_operator_call(
        self,
        run_id: str,
        node_id: str,
        operator_id: int,
        status: str,
        latency_ms: int,
        input_data: Dict[str, Any],
        output_data: Dict[str, Any],
        trace_id: str,
    ) -> None:
        sql = (
            "INSERT INTO qa_operator_call_log "
            "(run_id, trace_id, node_id, operator_id, status, latency_ms, input_json, output_json) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
        )
        args = (
            run_id,
            trace_id,
            node_id,
            operator_id,
            status,
            latency_ms,
            str(input_data),
            str(output_data),
        )
        try:
            with self.get_conn() as conn, conn.cursor() as cur:
                cur.execute(sql, args)
                conn.commit()
        except Exception as e:
            logger.error(f"failed to log operator call: {e!r}")

    def log_run_summary(
        self,
        run_id: str,
        trace_id: str,
        template_id: int,
        template_version_id: int,
        status: str,
        logs: List[Dict[str, Any]],
        output_context: Dict[str, Any],
    ) -> None:
        sql = (
            "INSERT INTO qa_log "
            "(run_id, trace_id, template_id, template_version_id, status, logs_json, output_json) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)"
        )
        args = (
            run_id,
            trace_id,
            template_id,
            template_version_id,
            status,
            str(logs),
            str(output_context),
        )
        try:
            with self.get_conn() as conn, conn.cursor() as cur:
                cur.execute(sql, args)
                conn.commit()
        except Exception as e:
            logger.error(f"failed to log run summary: {e!r}")

    def get_run_logs(self, run_id: str) -> Dict[str, Any]:
        data: Dict[str, Any] = {"run_id": run_id, "nodes": []}
        sql_summary = (
            "SELECT template_id, template_version_id "
            "FROM qa_log WHERE run_id = %s ORDER BY id DESC LIMIT 1"
        )
        with self.get_conn() as conn, conn.cursor(dictionary=True) as cur:
            cur.execute(sql_summary, (run_id,))
            row = cur.fetchone()
            if row:
                data["template_id"] = row.get("template_id")
                data["template_version_id"] = row.get("template_version_id")

        sql_nodes = (
            "SELECT node_id, operator_id, status, latency_ms, input_json, output_json "
            "FROM qa_operator_call_log WHERE run_id = %s ORDER BY id ASC"
        )
        with self.get_conn() as conn, conn.cursor(dictionary=True) as cur:
            cur.execute(sql_nodes, (run_id,))
            for r in cur.fetchall():
                data["nodes"].append(
                    {
                        "node_id": r["node_id"],
                        "operator_id": r["operator_id"],
                        "status": r["status"],
                        "latency_ms": r["latency_ms"],
                        "input": r["input_json"],
                        "output": r["output_json"],
                    }
                )
        return data


_db_client: DBClient | None = None


def get_db_client() -> DBClient:
    global _db_client
    if _db_client is None:
        _db_client = DBClient()
    return _db_client
