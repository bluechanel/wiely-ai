"""MCP客户端抽象接口。

定义MCP（Model Context Protocol）客户端的协议。
"""

from abc import ABC, abstractmethod
from typing import Any


class IMCPClient(ABC):
    """MCP客户端抽象接口。

    定义与MCP服务器交互的标准接口。
    """

    @abstractmethod
    async def list_tools(self) -> list[dict]:
        """列出所有可用工具。

        Returns:
            工具定义列表，每个工具包含:
                - name: 工具名称
                - description: 工具描述
                - inputSchema: 输入参数schema

        Raises:
            MCPConnectionError: 连接MCP服务器失败
        """
        pass

    @abstractmethod
    async def execute_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict:
        """执行指定的工具。

        Args:
            tool_name: 工具名称
            arguments: 工具参数

        Returns:
            工具执行结果字典，包含:
                - content: 结果内容列表
                - isError: 是否发生错误

        Raises:
            ToolNotFoundError: 工具不存在
            ToolExecutionError: 工具执行失败
            ValidationError: 参数验证失败
        """
        pass

    @abstractmethod
    async def initialize(self) -> None:
        """初始化MCP客户端连接。

        建立与MCP服务器的连接，准备执行工具。

        Raises:
            MCPServerInitializationError: 初始化失败
        """
        pass

    @abstractmethod
    async def cleanup(self) -> None:
        """清理MCP客户端资源。

        关闭连接，释放资源。
        """
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """获取MCP服务器名称。

        Returns:
            服务器名称
        """
        pass

    @property
    @abstractmethod
    def is_initialized(self) -> bool:
        """检查客户端是否已初始化。

        Returns:
            是否已初始化
        """
        pass


class IMCPClientManager(ABC):
    """MCP客户端管理器抽象接口。

    管理多个MCP客户端实例，提供工具注册表和连接池。
    """

    @abstractmethod
    async def initialize(self) -> None:
        """初始化所有配置的MCP服务器。

        Raises:
            MCPServerInitializationError: 某个服务器初始化失败
        """
        pass

    @abstractmethod
    async def get_client(self, server_name: str) -> IMCPClient:
        """获取指定名称的MCP客户端。

        Args:
            server_name: 服务器名称

        Returns:
            MCP客户端实例

        Raises:
            ResourceNotFoundError: 服务器不存在
        """
        pass

    @abstractmethod
    async def find_client_for_tool(self, tool_name: str) -> IMCPClient | None:
        """根据工具名称查找对应的MCP客户端。

        Args:
            tool_name: 工具名称

        Returns:
            MCP客户端实例，如果找不到返回None
        """
        pass

    @abstractmethod
    async def list_all_tools(self) -> list[dict]:
        """列出所有MCP服务器提供的工具。

        Returns:
            所有工具的定义列表

        Raises:
            MCPConnectionError: 连接某个服务器失败
        """
        pass

    @abstractmethod
    async def cleanup(self) -> None:
        """清理所有MCP客户端资源。"""
        pass

    @property
    @abstractmethod
    def client_count(self) -> int:
        """获取已初始化的客户端数量。

        Returns:
            客户端数量
        """
        pass
