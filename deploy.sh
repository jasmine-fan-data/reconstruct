#!/bin/bash

set -euo pipefail

CONTAINER_NAME="znwd_engine"
IMAGE_NAME="znwd_engine_image"

docker rm -f ${CONTAINER_NAME} 2>/dev/null || true
docker rmi -f ${IMAGE_NAME}:latest 2>/dev/null || true

docker build -t ${IMAGE_NAME} .

docker run -d \
  --name ${CONTAINER_NAME} \
  -p 8000:8000 \
  -p 8005:8005 \
  -v $(pwd)/operators:/app/operators \
  -v $(pwd)/logs:/app/logs \
  ${IMAGE_NAME}:latest

docker update ${CONTAINER_NAME} --restart=always