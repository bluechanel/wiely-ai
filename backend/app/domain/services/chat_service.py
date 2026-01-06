"""聊天服务：核心聊天编排逻辑。

这是系统的核心服务，负责编排整个聊天流程：
1. 构建对话上下文
2. 调用LLM获取响应
3. 处理工具调用
4. 生成SSE事件流
"""

import asyncio
import uuid
from typing import AsyncGenerator

from loguru import logger

from app.core.constants import DEFAULT_MAX_TOOL_CALLS
from app.domain.models.message import MessageChunkType
from app.domain.models.tool import ToolCall
from app.domain.protocols.llm_provider import ILLMProvider
from app.domain.services.conversation_service import ConversationService
from app.domain.services.tool_execution_service import ToolExecutionService
from app.infrastructure.llm.openai_provider import ToolConverter
from app.infrastructure.streaming.sse_builder import SSEBuilder


class ChatService:
    """聊天服务：编排对话流程。

    这个服务替代了原来的ChatAgent god object，职责更单一清晰。
    """

    def __init__(
        self,
        llm_provider: ILLMProvider,
        tool_execution_service: ToolExecutionService,
        conversation_service: ConversationService,
        sse_builder: SSEBuilder,
        max_tool_calls: int = DEFAULT_MAX_TOOL_CALLS,
    ):
        """初始化聊天服务。

        Args:
            llm_provider: LLM提供商
            tool_execution_service: 工具执行服务
            conversation_service: 对话服务
            sse_builder: SSE构建器
            max_tool_calls: 最大工具调用次数
        """
        self._llm = llm_provider
        self._tool_executor = tool_execution_service
        self._conversation = conversation_service
        self._sse = sse_builder
        self._max_tool_calls = max_tool_calls

    async def process_message(
        self,
        user_message: str,
        user_id: str,
        chat_id: str,
    ) -> AsyncGenerator[str, None]:
        """处理用户消息并返回SSE流。

        这是主入口点，处理完整的对话流程。

        Args:
            user_message: 用户消息
            user_id: 用户ID
            chat_id: 对话ID

        Yields:
            SSE格式的事件字符串
        """
        try:
            # 1. 构建对话上下文（会自动保存用户消息）
            context = await self._conversation.build_context(
                user_id=user_id,
                chat_id=chat_id,
                user_message=user_message,
            )

            # 2. 获取可用工具
            tools = await self._tool_executor.get_available_tools()
            openai_tools = ToolConverter.convert_tools_to_openai_format(tools) if tools else None

            # 3. 准备消息
            messages = context.build_messages_for_llm()

            # 4. 流式处理LLM响应（传递chat_id用于保存历史）
            async for sse_event in self._stream_llm_response(
                messages=messages,
                tools=openai_tools,
                tool_call_count=0,
                chat_id=chat_id,  # 【修复】传递chat_id
            ):
                yield sse_event

        except Exception as e:
            logger.error(f"Error processing message: {e}")
            # 返回错误SSE事件
            yield self._sse.error(
                message_id=None,
                code="CHAT_ERROR",
                message=f"处理消息时出错: {str(e)}",
            )

    async def _stream_llm_response(
        self,
        messages: list[dict],
        tools: list[dict] | None,
        tool_call_count: int = 0,
        chat_id: str | None = None,  # 【修复】添加chat_id参数用于保存历史
    ) -> AsyncGenerator[str, None]:
        """流式处理LLM响应。

        这个方法处理LLM的流式输出，包括文本、reasoning和工具调用。

        Args:
            messages: 消息列表
            tools: 可用工具列表
            tool_call_count: 当前工具调用计数
            chat_id: 对话ID，用于保存消息历史

        Yields:
            SSE事件字符串
        """
        # 检查工具调用次数限制
        if tool_call_count >= self._max_tool_calls:
            yield self._sse.text_start()
            yield self._sse.text_delta(
                f"text-{uuid.uuid4()}",
                f"已达到最大工具调用次数限制({self._max_tool_calls}次)",
            )
            yield self._sse.text_end(f"text-{uuid.uuid4()}")
            return

        # 状态跟踪
        current_message_id: dict[str, str | None] = {
            "reasoning": None,
            "text": None,
        }

        # 累积assistant的回复内容（用于添加到messages）
        assistant_text_content: list[str] = []  # 累积文本内容

        try:
            # 获取LLM响应流
            async for chunk in self._llm.get_response(messages, tools):
                chunk_type = chunk.type

                # === Reasoning消息 ===
                if chunk_type == MessageChunkType.REASONING:
                    # 开始新的reasoning
                    if current_message_id["reasoning"] is None:
                        current_message_id["reasoning"] = f"reasoning-{uuid.uuid4()}"
                        yield self._sse.reasoning_start(current_message_id["reasoning"])

                    # Reasoning增量
                    yield self._sse.reasoning_delta(
                        current_message_id["reasoning"],
                        chunk.data,
                    )

                # === 文本消息 ===
                elif chunk_type == MessageChunkType.MESSAGE:
                    # 关闭reasoning（如果有）
                    if current_message_id["reasoning"]:
                        yield self._sse.reasoning_end(current_message_id["reasoning"])
                        current_message_id["reasoning"] = None

                    # 开始新的文本消息
                    if current_message_id["text"] is None:
                        current_message_id["text"] = f"text-{uuid.uuid4()}"
                        yield self._sse.text_start(current_message_id["text"])

                    # 累积文本内容（用于后续添加到messages）
                    assistant_text_content.append(chunk.data)

                    # 文本增量
                    yield self._sse.text_delta(current_message_id["text"], chunk.data)

                # === 工具调用 ===
                elif chunk_type == MessageChunkType.TOOL_CALL:
                    # 关闭之前的消息
                    if current_message_id["reasoning"]:
                        yield self._sse.reasoning_end(current_message_id["reasoning"])
                        current_message_id["reasoning"] = None
                    if current_message_id["text"]:
                        yield self._sse.text_end(current_message_id["text"])
                        current_message_id["text"] = None

                    # 处理工具调用
                    tool_calls = [ToolCall.from_openai_tool_call(tool_call) for tool_call in chunk.data]

                    # ===【修复】先添加包含tool_calls的assistant消息到messages ===
                    # 将OpenAI格式的tool_calls转换为messages格式
                    assistant_tool_calls = [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.name,
                                "arguments": tc.raw_arguments,  # 保持原始JSON字符串格式
                            },
                        }
                        for tc in tool_calls
                    ]
                    messages.append({
                        "role": "assistant",
                        "content": None,
                        "tool_calls": assistant_tool_calls,
                    })

                    # 【修复】同时保存到对话历史
                    if chat_id:
                        self._conversation.add_assistant_message(
                            chat_id=chat_id,
                            tool_calls=assistant_tool_calls,
                        )

                    for tool_call in tool_calls:

                        # 工具输入开始
                        yield self._sse.tool_input_start(tool_call.id, tool_call.name)

                        # 工具输入可用
                        yield self._sse.tool_input_available(
                            tool_call.id,
                            tool_call.name,
                            tool_call.arguments,
                        )

                    # 执行工具
                    try:
                        async for result in self._tool_executor.execute_tools_parallel(tool_calls):
                            # 工具输出可用
                            yield self._sse.tool_output_available(
                                result.tool_call_id,
                                result.get_text_content(),
                            )

                            # 添加工具结果到消息历史
                            messages.append(result.to_message_format())

                            # 【修复】同时保存到对话历史
                            if chat_id:
                                self._conversation.add_tool_result(
                                    chat_id=chat_id,
                                    tool_call_id=result.tool_call_id,
                                    content=result.get_text_content(),
                                )

                    except Exception as e:
                        logger.error(f"Tool execution error: {e}")
                        # 工具执行失败，添加错误消息
                        error_msg = f"工具执行失败: {str(e)}"
                        yield self._sse.tool_output_available(tool_call.id, error_msg)
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": error_msg,
                        })

                        # 【修复】同时保存错误到对话历史
                        if chat_id:
                            self._conversation.add_tool_result(
                                chat_id=chat_id,
                                tool_call_id=tool_call.id,
                                content=error_msg,
                            )

                    # 工具执行完成，递归继续对话
                    tool_call_count += 1
                    if tool_call_count < self._max_tool_calls:
                        await asyncio.sleep(0.05)  # 短暂延迟
                        async for msg in self._stream_llm_response(
                            messages,
                            tools,
                            tool_call_count,
                            chat_id,  # 【修复】传递chat_id
                        ):
                            yield msg

            # 关闭所有未关闭的消息
            if current_message_id["reasoning"]:
                yield self._sse.reasoning_end(current_message_id["reasoning"])
            if current_message_id["text"]:
                yield self._sse.text_end(current_message_id["text"])

            # ===【修复】将完整的assistant文本回复添加到messages ===
            # 只有当存在文本内容时才添加（如果只有工具调用，不添加空文本消息）
            if assistant_text_content:
                full_text = "".join(assistant_text_content)
                messages.append({
                    "role": "assistant",
                    "content": full_text,
                })

                # 【修复】同时保存到对话历史
                if chat_id:
                    self._conversation.add_assistant_message(
                        chat_id=chat_id,
                        content=full_text,
                    )

        except Exception as e:
            logger.error(f"Error in LLM response stream: {e}")
            # 关闭未完成的消息
            if current_message_id["reasoning"]:
                yield self._sse.reasoning_end(current_message_id["reasoning"])
            if current_message_id["text"]:
                yield self._sse.text_end(current_message_id["text"])
            # 发送错误
            raise
