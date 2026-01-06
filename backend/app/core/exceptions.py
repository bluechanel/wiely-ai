"""应用异常层次结构。

定义统一的异常体系，提供清晰的错误分类和上下文信息。
"""


class WielyAIException(Exception):
    """所有应用异常的基类。

    Attributes:
        message: 错误消息
        code: 错误代码，用于API响应
        status_code: HTTP状态码
        details: 额外的错误详情
    """

    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        status_code: int = 500,
        details: dict | None = None,
    ):
        """初始化异常。

        Args:
            message: 错误消息
            code: 错误代码
            status_code: HTTP状态码
            details: 额外的错误详情字典
        """
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)

    def to_dict(self) -> dict:
        """将异常转换为字典格式，用于API响应。

        Returns:
            包含error信息的字典
        """
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
            }
        }


# ========== 验证相关异常 ==========


class ValidationError(WielyAIException):
    """输入验证失败。"""

    def __init__(self, message: str, field: str | None = None):
        """初始化验证异常。

        Args:
            message: 错误消息
            field: 验证失败的字段名
        """
        details = {"field": field} if field else {}
        super().__init__(message, "VALIDATION_ERROR", 400, details)


class AuthenticationError(WielyAIException):
    """身份验证失败。"""

    def __init__(self, message: str = "Authentication failed"):
        super().__init__(message, "AUTHENTICATION_ERROR", 401)


class AuthorizationError(WielyAIException):
    """授权失败。"""

    def __init__(self, message: str = "Permission denied"):
        super().__init__(message, "AUTHORIZATION_ERROR", 403)


# ========== 配置相关异常 ==========


class ConfigurationError(WielyAIException):
    """配置错误。"""

    def __init__(self, message: str, config_key: str | None = None):
        """初始化配置异常。

        Args:
            message: 错误消息
            config_key: 有问题的配置键
        """
        details = {"config_key": config_key} if config_key else {}
        super().__init__(message, "CONFIGURATION_ERROR", 500, details)


# ========== 基础设施相关异常 ==========


class LLMProviderError(WielyAIException):
    """LLM提供商错误。"""

    def __init__(self, message: str, provider: str, original_error: Exception | None = None):
        """初始化LLM提供商异常。

        Args:
            message: 错误消息
            provider: LLM提供商名称
            original_error: 原始异常对象
        """
        details = {"provider": provider}
        if original_error:
            details["original_error"] = f"{type(original_error).__name__}: {str(original_error)}"
        super().__init__(f"{provider}: {message}", "LLM_PROVIDER_ERROR", 502, details)


class MCPConnectionError(WielyAIException):
    """MCP服务器连接错误。"""

    def __init__(self, message: str, server: str, original_error: Exception | None = None):
        """初始化MCP连接异常。

        Args:
            message: 错误消息
            server: MCP服务器名称
            original_error: 原始异常对象
        """
        details = {"server": server}
        if original_error:
            details["original_error"] = str(original_error)
        super().__init__(f"MCP {server}: {message}", "MCP_CONNECTION_ERROR", 503, details)


class MCPServerInitializationError(WielyAIException):
    """MCP服务器初始化失败。"""

    def __init__(self, message: str, server: str):
        """初始化MCP服务器初始化异常。

        Args:
            message: 错误消息
            server: MCP服务器名称
        """
        super().__init__(
            f"Failed to initialize MCP server {server}: {message}",
            "MCP_INITIALIZATION_ERROR",
            500,
            {"server": server},
        )


class ToolExecutionError(WielyAIException):
    """工具执行错误。"""

    def __init__(
        self,
        message: str,
        tool_name: str,
        tool_args: dict | None = None,
        original_error: Exception | None = None,
    ):
        """初始化工具执行异常。

        Args:
            message: 错误消息
            tool_name: 工具名称
            tool_args: 工具参数
            original_error: 原始异常对象
        """
        details = {"tool_name": tool_name}
        if tool_args:
            details["tool_args"] = tool_args
        if original_error:
            details["original_error"] = str(original_error)
        super().__init__(f"Tool {tool_name}: {message}", "TOOL_EXECUTION_ERROR", 500, details)


class ToolNotFoundError(WielyAIException):
    """找不到指定的工具。"""

    def __init__(self, tool_name: str):
        """初始化工具未找到异常。

        Args:
            tool_name: 工具名称
        """
        super().__init__(
            f"Tool '{tool_name}' not found",
            "TOOL_NOT_FOUND",
            404,
            {"tool_name": tool_name},
        )


class MemoryProviderError(WielyAIException):
    """记忆提供商错误。"""

    def __init__(self, message: str, operation: str | None = None):
        """初始化记忆提供商异常。

        Args:
            message: 错误消息
            operation: 失败的操作（如search, add）
        """
        details = {"operation": operation} if operation else {}
        super().__init__(message, "MEMORY_PROVIDER_ERROR", 502, details)


# ========== 速率限制相关异常 ==========


class RateLimitError(WielyAIException):
    """速率限制超出。"""

    def __init__(self, message: str = "Rate limit exceeded", retry_after: int | None = None):
        """初始化速率限制异常。

        Args:
            message: 错误消息
            retry_after: 重试等待时间（秒）
        """
        details = {"retry_after": retry_after} if retry_after else {}
        super().__init__(message, "RATE_LIMIT_EXCEEDED", 429, details)


# ========== 资源相关异常 ==========


class ResourceNotFoundError(WielyAIException):
    """资源未找到。"""

    def __init__(self, resource_type: str, resource_id: str):
        """初始化资源未找到异常。

        Args:
            resource_type: 资源类型（如conversation, user）
            resource_id: 资源ID
        """
        super().__init__(
            f"{resource_type} '{resource_id}' not found",
            "RESOURCE_NOT_FOUND",
            404,
            {"resource_type": resource_type, "resource_id": resource_id},
        )


class ResourceExhaustedError(WielyAIException):
    """资源耗尽（如连接池满、内存不足）。"""

    def __init__(self, message: str, resource_type: str):
        """初始化资源耗尽异常。

        Args:
            message: 错误消息
            resource_type: 资源类型
        """
        super().__init__(
            message, "RESOURCE_EXHAUSTED", 503, {"resource_type": resource_type}
        )


# ========== 服务不可用相关异常 ==========


class ServiceUnavailableError(WielyAIException):
    """服务暂时不可用。"""

    def __init__(self, message: str = "Service temporarily unavailable", service: str | None = None):
        """初始化服务不可用异常。

        Args:
            message: 错误消息
            service: 不可用的服务名称
        """
        details = {"service": service} if service else {}
        super().__init__(message, "SERVICE_UNAVAILABLE", 503, details)


# ========== 超时相关异常 ==========


class TimeoutError(WielyAIException):
    """操作超时。"""

    def __init__(self, message: str = "Operation timed out", timeout: int | None = None):
        """初始化超时异常。

        Args:
            message: 错误消息
            timeout: 超时时间（秒）
        """
        details = {"timeout": timeout} if timeout else {}
        super().__init__(message, "TIMEOUT_ERROR", 408, details)
