#!/bin/bash
set -e

# 配置文件路径
CONFIG_FILE="/app/scheduler/config/config.yaml"

echo "========================================"
echo "Starting configuration update..."
echo "Config file: ${CONFIG_FILE}"
echo "========================================"

if [ ! -f "$CONFIG_FILE" ]; then
  echo "ERROR: config file not found: $CONFIG_FILE"
  exit 1
fi

# 通用 YAML key 替换函数
update_yaml_value() {
  local section="$1"
  local key="$2"
  local value="$3"

  if [ -z "$value" ]; then
    return
  fi

  sed -i "/^${section}:/,/^[^ ]/s|^[[:space:]]\\{2\\}${key}:.*|  ${key}: \"${value}\"|g" "$CONFIG_FILE"

  echo "[config.yaml] ${section}.${key} updated"
}

########################################
# Redis
########################################
update_yaml_value "redis_logs" "nodes"    "$REDIS_CLUSTER_HOSTS"
update_yaml_value "redis_logs" "username" "$REDIS_USER"
REDIS_PASSWORD_DECODED=$(python3 sm4_decrypt_helper.py "${REDIS_PASSWORD}")
update_yaml_value "redis_logs" "password" "$REDIS_PASSWORD_DECODED"

########################################
# MinIO / OBS
########################################
update_yaml_value "minio" "endpoint"    "$OBS_ENDPOINT"
update_yaml_value "minio" "access_key"  "$OBS_ACCESS_KEY"
update_yaml_value "minio" "secret_key"  "$OBS_SECRET_KEY"
update_yaml_value "minio" "bucket_name" "$OBS_BUCKET_NAME"

echo "========================================"
echo "Configuration update finished."
echo "========================================"

exec "$@"
