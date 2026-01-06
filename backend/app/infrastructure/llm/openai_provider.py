"""OpenAI LLM提供商实现。

基于OpenAI API的LLM提供商，支持流式响应和工具调用。
"""

import asyncio
from typing import AsyncGenerator

from loguru import logger
from openai import AsyncOpenAI
from openai.types.chat import ParsedFunctionToolCall

from app.core.constants import DEFAULT_LLM_TIMEOUT, DEFAULT_MAX_RETRIES
from app.core.exceptions import LLMProviderError, TimeoutError as AppTimeoutError
from app.domain.models.message import MessageChunk, MessageChunkType
from app.domain.protocols.llm_provider import ILLMProvider


class OpenAIProvider(ILLMProvider):
    """OpenAI LLM提供商实现。

    提供与OpenAI API交互的完整功能，包括流式响应和工具调用支持。
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4",
        timeout: int = DEFAULT_LLM_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
    ):
        """初始化OpenAI Provider。

        Args:
            api_key: OpenAI API密钥
            base_url: API基础URL
            model: 模型名称
            timeout: 请求超时时间（秒）
            max_retries: 最大重试次数
        """
        self._api_key = api_key
        self._base_url = base_url
        self._model = model
        self._timeout = timeout
        self._max_retries = max_retries
        self._client: AsyncOpenAI | None = None

    def _init_client(self) -> AsyncOpenAI:
        """初始化OpenAI客户端。

        Returns:
            AsyncOpenAI客户端实例
        """
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=self._api_key,
                base_url=self._base_url,
                timeout=self._timeout,
                max_retries=0,  # 我们自己处理重试
            )
        return self._client

    async def get_response(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        **kwargs,
    ) -> AsyncGenerator[MessageChunk, None]:
        """从LLM获取流式响应。

        Args:
            messages: 对话消息列表
            tools: 可用工具定义列表
            **kwargs: 额外的配置参数

        Yields:
            MessageChunk对象

        Raises:
            LLMProviderError: LLM服务调用失败
            AppTimeoutError: 请求超时
        """
        retry_count = 0
        last_error = None
        client = self._init_client()

        # 从kwargs中提取配置，如果未提供则使用默认值
        model = kwargs.get("model", self._model)
        logger.debug(messages)

        while retry_count < self._max_retries:
            try:
                logger.debug(
                    f"Sending request to LLM, model: {model}, "
                    f"tools count: {len(tools) if tools else 0}"
                )

                async with client.chat.completions.stream(
                    model=model,
                    messages=messages,
                    tools=tools,
                    tool_choice="auto" if tools else None,
                    **kwargs,
                ) as stream:
                    async for event in stream:
                        if event.type != "chunk":
                            continue

                        chunk_choices = event.chunk.choices or []
                        snapshot_choices = event.snapshot.choices or []

                        for index, choice in enumerate(chunk_choices):
                            # 工具调用完成
                            if choice.finish_reason == "tool_calls":
                                tool_calls = snapshot_choices[index].message.tool_calls
                                if tool_calls:
                                    yield MessageChunk(
                                        type=MessageChunkType.TOOL_CALL,
                                        data=tool_calls,
                                    )

                            # Reasoning内容（扩展思考）
                            elif getattr(choice.delta, "reasoning_content", None):
                                yield MessageChunk(
                                    type=MessageChunkType.REASONING,
                                    data=choice.delta.reasoning_content,
                                )

                            # 普通文本内容
                            elif getattr(choice.delta, "content", None):
                                yield MessageChunk(
                                    type=MessageChunkType.MESSAGE,
                                    data=choice.delta.content,
                                )

                return  # 成功完成，退出重试循环

            except (ConnectionError, OSError) as e:
                last_error = e
                retry_count += 1
                wait_time = 2**retry_count  # 指数退避

                logger.warning(
                    f"LLM request failed (attempt {retry_count}/{self._max_retries}): {e}"
                )

                if retry_count < self._max_retries:
                    logger.info(f"Retrying after {wait_time} seconds...")
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"LLM request failed after {self._max_retries} retries")
                    raise LLMProviderError(
                        f"Connection failed after {self._max_retries} retries",
                        provider="openai",
                        original_error=last_error,
                    ) from last_error

            except asyncio.TimeoutError as e:
                logger.error(f"LLM request timed out after {self._timeout} seconds")
                raise AppTimeoutError(
                    f"Request timed out after {self._timeout} seconds",
                    timeout=self._timeout,
                ) from e

            except Exception as e:
                logger.exception(f"Unexpected error in LLM request: {e}")
                raise LLMProviderError(
                    "Unexpected error during LLM request",
                    provider="openai",
                    original_error=e,
                ) from e

    async def close(self) -> None:
        """关闭LLM客户端并清理资源。"""
        if self._client is not None:
            await self._client.close()
            self._client = None
            logger.debug("OpenAI client closed")

    @property
    def name(self) -> str:
        """获取LLM提供商名称。

        Returns:
            提供商名称
        """
        return "openai"

    @property
    def model(self) -> str:
        """获取当前使用的模型名称。

        Returns:
            模型名称
        """
        return self._model


class ToolConverter:
    """工具定义转换器。

    将MCP工具定义转换为OpenAI函数调用格式。
    """

    @staticmethod
    def convert_tools_to_openai_format(tools: list[dict]) -> list[dict]:
        """将MCP工具列表转换为OpenAI格式。

        Args:
            tools: MCP工具定义列表

        Returns:
            OpenAI格式的工具列表
        """
        openai_tools = []

        for tool in tools:
            try:
                input_schema = tool.get("inputSchema", {})

                # 构建OpenAI格式的工具定义
                openai_tool = {
                    "type": "function",
                    "function": {
                        "name": tool["name"],
                        "description": tool["description"],
                        "parameters": {
                            "type": input_schema.get("type", "object"),
                            "properties": input_schema.get("properties", {}),
                            "required": input_schema.get("required", []),
                            "additionalProperties": False,
                        },
                        "strict": True,
                    },
                }

                # 处理枚举值：将其添加到描述中
                for prop_name, prop_def in openai_tool["function"]["parameters"][
                    "properties"
                ].items():
                    if "enum" in prop_def:
                        enum_values = ", ".join(str(v) for v in prop_def["enum"])
                        prop_def["description"] = (
                            f"{prop_def.get('description', '')} "
                            f"可选值: {enum_values}"
                        ).strip()

                openai_tools.append(openai_tool)

            except KeyError as e:
                logger.warning(f"Skipping invalid tool definition (missing key: {e}): {tool}")
                continue
            except Exception as e:
                logger.warning(f"Error converting tool definition: {e}")
                continue

        return openai_tools
