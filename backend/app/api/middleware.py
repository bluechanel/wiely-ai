"""中间件：错误处理等。"""

import time
from collections import defaultdict

from fastapi import Request
from fastapi.responses import JSONResponse
from loguru import logger
from starlette.middleware.base import BaseHTTPMiddleware

from app.config.settings import settings
from app.core.exceptions import RateLimitError, WielyAIException


class ExceptionHandlerMiddleware(BaseHTTPMiddleware):
    """全局异常处理中间件。"""

    async def dispatch(self, request: Request, call_next):
        """处理请求并捕获异常。

        Args:
            request: HTTP请求
            call_next: 下一个中间件或路由处理器

        Returns:
            HTTP响应
        """
        try:
            response = await call_next(request)
            return response
        except WielyAIException as e:
            # 应用自定义异常
            logger.error(f"Application error: {e.code} - {e.message}")
            return JSONResponse(
                status_code=e.status_code,
                content=e.to_dict(),
            )
        except Exception as e:
            # 未预期的异常
            logger.exception(f"Unexpected error: {e}")
            return JSONResponse(
                status_code=500,
                content={
                    "error": {
                        "code": "INTERNAL_ERROR",
                        "message": "An unexpected error occurred",
                        "details": {},
                    }
                },
            )
