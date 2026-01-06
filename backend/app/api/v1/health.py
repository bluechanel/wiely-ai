"""健康检查端点。"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/")
async def health_check() -> JSONResponse:
    """健康检查端点。

    Returns:
        健康状态JSON响应
    """
    return JSONResponse(
        content={
            "status": "ok",
            "service": "Wiely AI Backend",
            "version": "2.0.0",
        }
    )
