"""MCP客户端管理器：管理多个MCP服务器连接。"""

import asyncio
import os
import shutil
from contextlib import AsyncExitStack
from datetime import timedelta
from typing import Any

from loguru import logger
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client

from app.core.exceptions import (
    MCPConnectionError,
    MCPServerInitializationError,
    ToolExecutionError,
    ToolNotFoundError,
)
from app.domain.protocols.mcp_client import IMCPClient, IMCPClientManager
from app.infrastructure.mcp.tool_registry import ToolRegistry


class MCPClient(IMCPClient):
    """单个MCP服务器的客户端实现。"""

    def __init__(self, name: str, config: dict[str, Any]):
        """初始化MCP客户端。

        Args:
            name: 服务器名称
            config: 服务器配置
        """
        self._name = name
        self._config = config
        self._session: ClientSession | None = None
        self._exit_stack = AsyncExitStack()
        self._cleanup_lock = asyncio.Lock()
        self._initialized = False

    async def list_tools(self) -> list[dict]:
        """列出所有可用工具。"""
        if not self._session:
            raise MCPConnectionError(
                "Client not initialized",
                server=self._name,
            )

        try:
            tools_response = await self._session.list_tools()
            # 转换为字典格式
            return [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "inputSchema": tool.inputSchema,
                }
                for tool in tools_response.tools
            ]
        except Exception as e:
            logger.error(f"Failed to list tools from server {self._name}: {e}")
            raise MCPConnectionError(
                f"Failed to list tools: {e}",
                server=self._name,
                original_error=e,
            ) from e

    async def execute_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict:
        """执行指定的工具。"""
        if not self._session:
            raise MCPConnectionError(
                "Client not initialized",
                server=self._name,
            )

        try:
            result = await self._session.call_tool(tool_name, arguments)
            return {
                "content": [{"type": c.type, "text": c.text} for c in result.content],
                "isError": result.isError if hasattr(result, "isError") else False,
            }
        except Exception as e:
            logger.error(f"Tool execution failed on server {self._name}: {e}")
            raise ToolExecutionError(
                f"Execution failed: {e}",
                tool_name=tool_name,
                tool_args=arguments,
                original_error=e,
            ) from e

    async def initialize(self) -> None:
        """初始化MCP客户端连接。"""
        try:
            # Streamable HTTP方式
            if self._config.get("type") == "streamable-http":
                transport = await self._exit_stack.enter_async_context(
                    streamablehttp_client(
                        url=self._config["url"],
                        timeout=timedelta(seconds=60),
                    )
                )
                read_stream, write_stream, _ = transport
                self._session = await self._exit_stack.enter_async_context(
                    ClientSession(read_stream, write_stream)
                )
                await self._session.initialize()

            # Stdio方式
            elif self._config.get("command"):
                command = (
                    shutil.which("npx")
                    if self._config["command"] == "npx"
                    else self._config["command"]
                )
                server_params = StdioServerParameters(
                    command=command,
                    args=self._config.get("args", []),
                    env={**os.environ, **self._config.get("env", {})},
                )
                transport = await self._exit_stack.enter_async_context(
                    stdio_client(server_params)
                )
                read, write = transport
                self._session = await self._exit_stack.enter_async_context(
                    ClientSession(read, write)
                )
                await self._session.initialize()

            else:
                raise MCPServerInitializationError(
                    "Invalid configuration: missing 'type' or 'command'",
                    server=self._name,
                )

            self._initialized = True
            logger.info(f"MCP server '{self._name}' initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize MCP server '{self._name}': {e}")
            await self.cleanup()
            raise MCPServerInitializationError(
                str(e),
                server=self._name,
            ) from e

    async def cleanup(self) -> None:
        """清理MCP客户端资源。"""
        async with self._cleanup_lock:
            try:
                await self._exit_stack.aclose()
                self._session = None
                self._initialized = False
                logger.info(f"MCP server '{self._name}' cleaned up")
            except Exception as e:
                logger.error(f"Error cleaning up MCP server '{self._name}': {e}")

    @property
    def name(self) -> str:
        """获取MCP服务器名称。"""
        return self._name

    @property
    def is_initialized(self) -> bool:
        """检查客户端是否已初始化。"""
        return self._initialized


class MCPClientManager(IMCPClientManager):
    """MCP客户端管理器：管理多个MCP服务器。"""

    def __init__(self, servers_config: dict[str, Any]):
        """初始化MCP客户端管理器。

        Args:
            servers_config: 服务器配置字典
        """
        self._servers_config = servers_config
        self._clients: dict[str, MCPClient] = {}
        self._tool_registry = ToolRegistry()
        self._initialized = False

    async def initialize(self) -> None:
        """初始化所有配置的MCP服务器。"""
        if "mcpServers" not in self._servers_config:
            logger.warning("No MCP servers configured")
            return

        for name, config in self._servers_config["mcpServers"].items():
            client = MCPClient(name, config)
            try:
                await client.initialize()
                self._clients[name] = client
            except Exception as e:
                logger.error(f"Failed to initialize MCP server '{name}': {e}")
                # 继续初始化其他服务器
                continue

        # 预加载所有工具到注册表
        for name, client in self._clients.items():
            try:
                await self._tool_registry.get_tools(
                    name,
                    client.list_tools,
                )
            except Exception as e:
                logger.warning(f"Failed to load tools for server '{name}': {e}")

        self._initialized = True
        logger.info(
            f"MCP Client Manager initialized with {len(self._clients)} server(s), "
            f"{self._tool_registry.cached_tool_count} tool(s)"
        )

    async def get_client(self, server_name: str) -> IMCPClient:
        """获取指定名称的MCP客户端。"""
        if server_name not in self._clients:
            raise ToolNotFoundError(f"Server '{server_name}' not found")
        return self._clients[server_name]

    async def find_client_for_tool(self, tool_name: str) -> IMCPClient | None:
        """根据工具名称查找对应的MCP客户端。"""
        server_name = self._tool_registry.find_server_for_tool(tool_name)
        if server_name and server_name in self._clients:
            return self._clients[server_name]
        return None

    async def list_all_tools(self) -> list[dict]:
        """列出所有MCP服务器提供的工具。"""
        all_tools = []
        for name, client in self._clients.items():
            try:
                tools = await self._tool_registry.get_tools(name, client.list_tools)
                all_tools.extend(tools)
            except Exception as e:
                logger.warning(f"Failed to get tools from server '{name}': {e}")
        return all_tools

    async def cleanup(self) -> None:
        """清理所有MCP客户端资源。"""
        for client in reversed(list(self._clients.values())):
            try:
                await client.cleanup()
            except Exception as e:
                logger.warning(f"Error cleaning up client '{client.name}': {e}")
        self._clients.clear()
        self._tool_registry.invalidate()
        self._initialized = False
        logger.info("MCP Client Manager cleaned up")

    @property
    def client_count(self) -> int:
        """获取已初始化的客户端数量。"""
        return len(self._clients)
