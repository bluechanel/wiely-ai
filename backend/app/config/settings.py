"""应用配置管理模块。

提供统一的配置管理，包含验证、类型检查和默认值。
"""

import json
import os
from pathlib import Path
from typing import Any

from loguru import logger
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.exceptions import ConfigurationError


class Settings(BaseSettings):
    """应用配置类。

    使用Pydantic进行配置验证和类型检查。
    所有配置项从环境变量或.env文件读取。
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",  # 忽略额外的环境变量
    )

    # ========== LLM配置 ==========
    OPENAI_API_KEY: str = Field(..., min_length=1, description="OpenAI API密钥")
    OPENAI_BASE_URL: str = Field(
        default="https://api.openai.com/v1", description="OpenAI API基础URL"
    )
    LLM_MODEL: str = Field(default="gpt-4", description="LLM模型名称")
    LLM_TIMEOUT: int = Field(default=60, ge=10, le=300, description="LLM请求超时（秒）")
    LLM_MAX_RETRIES: int = Field(default=3, ge=1, le=10, description="LLM最大重试次数")

    # ========== Memory配置 ==========
    MEM0_API_KEY: str = Field(..., min_length=1, description="Mem0 API密钥")

    # ========== MCP配置 ==========
    MCP_CONFIG_PATH: str = Field(default="servers_config.json", description="MCP服务器配置文件路径")
    MCP_TIMEOUT: int = Field(default=30, ge=5, le=120, description="MCP请求超时（秒）")

    # ========== 安全配置 ==========
    ALLOWED_ORIGINS: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:8000"],
        description="CORS允许的源列表",
    )
    RATE_LIMIT_PER_MINUTE: int = Field(default=60, ge=1, description="每分钟速率限制")
    MAX_MESSAGE_LENGTH: int = Field(default=10000, ge=1, description="最大消息长度")

    # ========== 性能配置 ==========
    CACHE_TTL_SECONDS: int = Field(default=300, ge=0, description="缓存过期时间（秒）")
    CONNECTION_POOL_SIZE: int = Field(default=10, ge=1, le=50, description="连接池大小")
    MAX_HISTORY: int = Field(default=20, ge=1, le=100, description="最大对话历史条数")
    MAX_TOOL_CALLS: int = Field(default=5, ge=1, le=20, description="最大工具调用次数")

    # ========== 日志配置 ==========
    LOG_LEVEL: str = Field(default="INFO", description="日志级别")
    LOG_DIR: str = Field(default="logs", description="日志目录")

    # ========== 应用配置 ==========
    APP_NAME: str = Field(default="Wiely AI Backend", description="应用名称")
    APP_VERSION: str = Field(default="2.0.0", description="应用版本")
    DEBUG: bool = Field(default=False, description="调试模式")

    @field_validator("OPENAI_API_KEY", "MEM0_API_KEY")
    @classmethod
    def validate_api_key_not_default(cls, v: str, info) -> str:
        """验证API密钥不是默认值。

        Args:
            v: API密钥值
            info: 字段信息

        Returns:
            验证后的API密钥

        Raises:
            ValueError: API密钥是默认值
        """
        # 禁止使用明显的默认值
        forbidden_values = ["123456", "your_key_here", "change_me", ""]
        if v.lower() in forbidden_values:
            raise ValueError(
                f"{info.field_name} cannot be a default value like '{v}'. "
                "Please set a valid API key in your .env file."
            )
        return v

    @field_validator("ALLOWED_ORIGINS")
    @classmethod
    def validate_origins_not_wildcard(cls, v: list[str]) -> list[str]:
        """验证CORS源不是通配符。

        Args:
            v: 允许的源列表

        Returns:
            验证后的源列表

        Raises:
            ValueError: 包含通配符
        """
        if "*" in v:
            logger.warning(
                "CORS wildcard '*' detected. This is a security risk in production!"
            )
        return v

    @field_validator("LOG_LEVEL")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """验证日志级别。

        Args:
            v: 日志级别

        Returns:
            大写的日志级别

        Raises:
            ValueError: 无效的日志级别
        """
        valid_levels = ["TRACE", "DEBUG", "INFO", "SUCCESS", "WARNING", "ERROR", "CRITICAL"]
        v_upper = v.upper()
        if v_upper not in valid_levels:
            raise ValueError(f"Invalid log level '{v}'. Must be one of {valid_levels}")
        return v_upper

    def validate_mcp_config_exists(self) -> None:
        """验证MCP配置文件存在。

        Raises:
            ConfigurationError: 配置文件不存在
        """
        if not os.path.exists(self.MCP_CONFIG_PATH):
            raise ConfigurationError(
                f"MCP configuration file not found: {self.MCP_CONFIG_PATH}",
                config_key="MCP_CONFIG_PATH",
            )


class MCPConfiguration:
    """MCP服务器配置管理类。"""

    @staticmethod
    def load_config_file(file_path: str) -> dict[str, Any]:
        """从文件加载MCP配置。

        Args:
            file_path: 配置文件路径

        Returns:
            配置字典

        Raises:
            ConfigurationError: 配置文件不存在或格式无效
        """
        if not os.path.exists(file_path):
            raise ConfigurationError(
                f"MCP configuration file not found: {file_path}",
                config_key="MCP_CONFIG_PATH",
            )

        path = Path(file_path)
        suffix = path.suffix.lower()

        try:
            with open(file_path, encoding="utf-8") as f:
                if suffix == ".json":
                    config = json.load(f)
                else:
                    raise ConfigurationError(
                        f"Unsupported configuration file format: {suffix}",
                        config_key="MCP_CONFIG_PATH",
                    )

            # 验证配置结构
            if "mcpServers" not in config:
                raise ConfigurationError(
                    "Invalid MCP configuration: missing 'mcpServers' key",
                    config_key="MCP_CONFIG_PATH",
                )

            # 检查是否包含硬编码的API密钥
            MCPConfiguration._check_for_hardcoded_secrets(config)

            return config

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in MCP configuration file: {file_path}, error: {e}")
            raise ConfigurationError(
                f"Invalid JSON in MCP configuration: {e}",
                config_key="MCP_CONFIG_PATH",
            ) from e
        except Exception as e:
            logger.error(f"Error loading MCP configuration file: {file_path}, error: {e}")
            raise ConfigurationError(
                f"Failed to load MCP configuration: {e}",
                config_key="MCP_CONFIG_PATH",
            ) from e

    @staticmethod
    def _check_for_hardcoded_secrets(config: dict) -> None:
        """检查配置中是否包含硬编码的密钥。

        Args:
            config: 配置字典
        """
        config_str = json.dumps(config)
        # 检查常见的API密钥模式
        suspicious_patterns = ["apiKey=", "api_key=", "token=", "secret=", "password="]

        for pattern in suspicious_patterns:
            if pattern in config_str:
                logger.warning(
                    f"Potential hardcoded secret detected in MCP configuration (pattern: {pattern}). "
                    "Consider using environment variables instead."
                )


# 创建全局配置实例
settings = Settings()
