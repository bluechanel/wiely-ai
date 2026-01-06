"""工具执行服务：处理工具发现和执行。"""

import asyncio
import json
from typing import AsyncGenerator

from loguru import logger

from app.core.exceptions import ToolExecutionError, ToolNotFoundError, ValidationError
from app.domain.models.tool import ToolCall, ToolResult, ToolResultContent
from app.domain.protocols.mcp_client import IMCPClientManager


class ToolExecutionService:
    """工具执行服务。"""

    def __init__(self, mcp_manager: IMCPClientManager):
        """初始化工具执行服务。

        Args:
            mcp_manager: MCP客户端管理器
        """
        self._mcp_manager = mcp_manager

    async def execute_tool(self, tool_call: ToolCall) -> ToolResult:
        """执行单个工具调用。

        Args:
            tool_call: 工具调用对象

        Returns:
            工具执行结果

        Raises:
            ToolNotFoundError: 工具不存在
            ToolExecutionError: 执行失败
        """
        tool_name = tool_call.name
        arguments = tool_call.arguments

        # 查找能处理该工具的客户端
        client = await self._mcp_manager.find_client_for_tool(tool_name)

        if client is None:
            raise ToolNotFoundError(tool_name)

        try:
            # 执行工具
            logger.info(f"Executing tool '{tool_name}' with args: {arguments}")
            result_data = await client.execute_tool(tool_name, arguments)

            # 转换结果格式
            content_list = []
            for item in result_data.get("content", []):
                content_list.append(
                    ToolResultContent(
                        type=item.get("type", "text"),
                        text=item.get("text", ""),
                    )
                )

            tool_result = ToolResult(
                tool_call_id=tool_call.id,
                tool_name=tool_name,
                content=content_list,
                is_error=result_data.get("isError", False),
            )

            logger.info(f"Tool '{tool_name}' executed successfully")
            return tool_result

        except (ValidationError, ToolNotFoundError):
            raise
        except Exception as e:
            logger.error(f"Tool execution failed for '{tool_name}': {e}")
            raise ToolExecutionError(
                f"Execution failed: {e}",
                tool_name=tool_name,
                tool_args=arguments if 'arguments' in locals() else None,
                original_error=e,
            ) from e

    async def execute_tools_parallel(
        self,
        tool_calls: list[ToolCall],
    ) -> AsyncGenerator[ToolResult, None]:
        """并行执行多个工具调用。

        Args:
            tool_calls: 工具调用列表

        Yields:
            工具执行结果
        """
        # 并行执行所有工具
        tasks = [self.execute_tool(tc) for tc in tool_calls]

        for coro in asyncio.as_completed(tasks):
            try:
                result = await coro
                yield result
            except Exception as e:
                # 工具执行失败，但不中断其他工具
                logger.error(f"Tool execution failed: {e}")
                # 可以选择yield一个错误结果，或者跳过
                continue

    async def get_available_tools(self) -> list[dict]:
        """获取所有可用的工具列表。

        Returns:
            工具定义列表
        """
        try:
            tools = await self._mcp_manager.list_all_tools()
            logger.debug(f"Retrieved {len(tools)} available tools")
            return tools
        except Exception as e:
            logger.error(f"Failed to get available tools: {e}")
            return []
