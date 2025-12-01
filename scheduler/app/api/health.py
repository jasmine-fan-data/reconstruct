# -*- coding: utf-8 -*-

from fastapi import APIRouter
from datetime import datetime

router = APIRouter(prefix="/health", tags=["health"])

@router.get("/")
async def health_check():
    """简单健康检查端点"""
    return {
        "status": "healthy",
        "service": "langgraph-flow-executor",
        "timestamp": datetime.now().isoformat()
    }