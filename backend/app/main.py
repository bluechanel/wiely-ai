"""FastAPI应用主入口。

Wiely AI Backend v2.0 - 全面重构版
- 清晰的分层架构
- 依赖注入
- 完整的错误处理
- SSE流式响应
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.api.middleware import ExceptionHandlerMiddleware
from app.api.v1 import chat, health
from app.config.settings import settings
from app.core.di_container import container
from app.utils.logging import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理。

    Args:
        app: FastAPI应用实例

    Yields:
        控制权（应用运行期间）
    """
    # === 启动 ===
    logger.info("=" * 60)
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info("=" * 60)

    # 初始化MCP客户端管理器
    try:
        mcp_manager = container.mcp_client_manager()
        await mcp_manager.initialize()
        logger.info(
            f"✓ MCP Client Manager initialized: "
            f"{mcp_manager.client_count} server(s)"
        )
    except Exception as e:
        logger.error(f"✗ Failed to initialize MCP Client Manager: {e}")
        raise

    logger.info(f"✓ {settings.APP_NAME} started successfully")
    logger.info("=" * 60)

    yield  # 应用运行

    # === 关闭 ===
    logger.info("=" * 60)
    logger.info(f"Shutting down {settings.APP_NAME}")
    logger.info("=" * 60)

    # 清理MCP客户端
    try:
        await mcp_manager.cleanup()
        logger.info("✓ MCP Client Manager cleaned up")
    except Exception as e:
        logger.warning(f"Error during cleanup: {e}")

    logger.info(f"✓ {settings.APP_NAME} shut down complete")
    logger.info("=" * 60)


# 设置日志
setup_logging(
    config={
        "level": settings.LOG_LEVEL,
        "log_dir": settings.LOG_DIR,
    }
)

# 创建FastAPI应用
app = FastAPI(
    title=settings.APP_NAME,
    description="Wiely AI聊天后端API - 全面重构版",
    version=settings.APP_VERSION,
    lifespan=lifespan,
    debug=settings.DEBUG,
)

# === 配置CORS ===
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# === 添加自定义中间件 ===
app.add_middleware(ExceptionHandlerMiddleware)

# === 注册路由 ===
app.include_router(health.router, prefix="/api")
app.include_router(chat.router, prefix="/api")


# 根路径
@app.get("/")
async def root():
    """根路径端点。

    Returns:
        欢迎信息
    """
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs",
    }
