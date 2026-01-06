"""工具注册表：缓存MCP工具定义。"""

import asyncio
from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from app.core.constants import DEFAULT_TOOL_CACHE_TTL
from app.domain.models.tool import Tool


class ToolRegistry:
    """MCP工具注册表。

    提供工具的缓存和快速查找功能。
    """

    def __init__(self, cache_ttl: int = DEFAULT_TOOL_CACHE_TTL):
        """初始化工具注册表。

        Args:
            cache_ttl: 缓存过期时间（秒）
        """
        self._cache_ttl = cache_ttl
        self._tools_cache: dict[str, tuple[list[dict], datetime]] = {}
        self._tool_to_server_map: dict[str, str] = {}
        self._lock = asyncio.Lock()

    async def get_tools(self, server_name: str, fetch_func) -> list[dict]:
        """获取服务器的工具列表（带缓存）。

        Args:
            server_name: 服务器名称
            fetch_func: 获取工具的异步函数

        Returns:
            工具定义列表
        """
        async with self._lock:
            # 检查缓存
            if server_name in self._tools_cache:
                tools, timestamp = self._tools_cache[server_name]
                if datetime.now() - timestamp < timedelta(seconds=self._cache_ttl):
                    logger.debug(f"Tool cache hit for server: {server_name}")
                    return tools

            # 缓存未命中，获取新数据
            logger.debug(f"Tool cache miss for server: {server_name}, fetching...")
            tools = await fetch_func()

            # 更新缓存
            self._tools_cache[server_name] = (tools, datetime.now())

            # 更新工具到服务器的映射
            for tool in tools:
                tool_name = tool.get("name")
                if tool_name:
                    self._tool_to_server_map[tool_name] = server_name

            return tools

    def find_server_for_tool(self, tool_name: str) -> str | None:
        """查找提供指定工具的服务器。

        Args:
            tool_name: 工具名称

        Returns:
            服务器名称，如果未找到返回None
        """
        return self._tool_to_server_map.get(tool_name)

    def invalidate(self, server_name: str | None = None) -> None:
        """使缓存失效。

        Args:
            server_name: 服务器名称，None表示清空所有缓存
        """
        if server_name is None:
            self._tools_cache.clear()
            self._tool_to_server_map.clear()
            logger.info("Cleared all tool cache")
        elif server_name in self._tools_cache:
            # 移除该服务器的缓存
            tools, _ = self._tools_cache.pop(server_name)
            # 移除该服务器的工具映射
            for tool in tools:
                tool_name = tool.get("name")
                if tool_name and self._tool_to_server_map.get(tool_name) == server_name:
                    self._tool_to_server_map.pop(tool_name, None)
            logger.info(f"Cleared tool cache for server: {server_name}")

    @property
    def cached_tool_count(self) -> int:
        """获取缓存的工具总数。

        Returns:
            工具数量
        """
        return len(self._tool_to_server_map)
