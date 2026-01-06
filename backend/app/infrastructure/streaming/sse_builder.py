"""SSE（Server-Sent Events）构建器。

提供统一的SSE事件构建接口，消除代码重复。
"""

import json
import uuid
from typing import Any

from app.core.constants import DATA_PREFIX
from app.domain.models.sse import ErrorSSEMetadata, SSEEvent, SSEEventType, ToolCallSSEMetadata


class SSEBuilder:
    """SSE事件构建器。

    提供方便的方法来构建各种类型的SSE事件，统一格式并消除重复代码。
    """

    @staticmethod
    def _build_event(event: SSEEvent) -> str:
        """构建SSE格式的字符串。

        Args:
            event: SSE事件对象

        Returns:
            SSE格式的字符串
        """
        event_dict = event.to_dict()
        return f"{DATA_PREFIX}{json.dumps(event_dict, ensure_ascii=False)}\n\n"

    # ========== Reasoning事件 ==========

    @staticmethod
    def reasoning_start(message_id: str | None = None) -> str:
        """构建reasoning开始事件。

        Args:
            message_id: 消息ID，如果为None则自动生成

        Returns:
            SSE事件字符串
        """
        event = SSEEvent(
            id=message_id or f"reasoning-{uuid.uuid4()}",
            type=SSEEventType.REASONING_START,
        )
        return SSEBuilder._build_event(event)

    @staticmethod
    def reasoning_delta(message_id: str, delta: str) -> str:
        """构建reasoning增量事件。

        Args:
            message_id: 消息ID
            delta: 增量内容

        Returns:
            SSE事件字符串
        """
        event = SSEEvent(
            id=message_id,
            type=SSEEventType.REASONING_DELTA,
            delta=delta,
        )
        return SSEBuilder._build_event(event)

    @staticmethod
    def reasoning_end(message_id: str) -> str:
        """构建reasoning结束事件。

        Args:
            message_id: 消息ID

        Returns:
            SSE事件字符串
        """
        event = SSEEvent(
            id=message_id,
            type=SSEEventType.REASONING_END,
        )
        return SSEBuilder._build_event(event)

    # ========== Text事件 ==========

    @staticmethod
    def text_start(message_id: str | None = None) -> str:
        """构建文本开始事件。

        Args:
            message_id: 消息ID，如果为None则自动生成

        Returns:
            SSE事件字符串
        """
        event = SSEEvent(
            id=message_id or f"text-{uuid.uuid4()}",
            type=SSEEventType.TEXT_START,
        )
        return SSEBuilder._build_event(event)

    @staticmethod
    def text_delta(message_id: str, delta: str) -> str:
        """构建文本增量事件。

        Args:
            message_id: 消息ID
            delta: 增量内容

        Returns:
            SSE事件字符串
        """
        event = SSEEvent(
            id=message_id,
            type=SSEEventType.TEXT_DELTA,
            delta=delta,
        )
        return SSEBuilder._build_event(event)

    @staticmethod
    def text_end(message_id: str) -> str:
        """构建文本结束事件。

        Args:
            message_id: 消息ID

        Returns:
            SSE事件字符串
        """
        event = SSEEvent(
            id=message_id,
            type=SSEEventType.TEXT_END,
        )
        return SSEBuilder._build_event(event)

    # ========== Tool事件 ==========

    @staticmethod
    def tool_input_start(tool_call_id: str, tool_name: str) -> str:
        """构建工具输入开始事件。

        Args:
            tool_call_id: 工具调用ID
            tool_name: 工具名称

        Returns:
            SSE事件字符串
        """
        metadata = ToolCallSSEMetadata(
            toolCallId=tool_call_id,
            toolName=tool_name,
        )
        event = SSEEvent(
            id=tool_call_id,
            type=SSEEventType.TOOL_INPUT_START,
            metadata=metadata.to_dict(),
        )
        return SSEBuilder._build_event(event)

    @staticmethod
    def tool_input_delta(tool_call_id: str, input_delta: str) -> str:
        """构建工具输入增量事件。

        Args:
            tool_call_id: 工具调用ID
            input_delta: 输入增量

        Returns:
            SSE事件字符串
        """
        event = SSEEvent(
            id=tool_call_id,
            type=SSEEventType.TOOL_INPUT_DELTA,
            delta=input_delta,
        )
        return SSEBuilder._build_event(event)

    @staticmethod
    def tool_input_available(tool_call_id: str, tool_name: str, tool_input: dict) -> str:
        """构建工具输入可用事件。

        Args:
            tool_call_id: 工具调用ID
            tool_name: 工具名称
            tool_input: 工具输入（JSON字符串）

        Returns:
            SSE事件字符串
        """
        metadata = ToolCallSSEMetadata(
            toolCallId=tool_call_id,
            toolName=tool_name,
            input=json.dumps(tool_input, ensure_ascii=False),
        )
        event = SSEEvent(
            id=tool_call_id,
            type=SSEEventType.TOOL_INPUT_AVAILABLE,
            metadata=metadata.to_dict(),
        )
        return SSEBuilder._build_event(event)

    @staticmethod
    def tool_output_available(tool_call_id: str, output: str) -> str:
        """构建工具输出可用事件。

        Args:
            tool_call_id: 工具调用ID
            output: 工具输出

        Returns:
            SSE事件字符串
        """
        metadata = ToolCallSSEMetadata(
            toolCallId=tool_call_id,
            toolName="",  # 输出事件不需要tool_name
            output=output,
        )
        event = SSEEvent(
            id=tool_call_id,
            type=SSEEventType.TOOL_OUTPUT_AVAILABLE,
            metadata={"toolCallId": tool_call_id, "output": output},
        )
        return SSEBuilder._build_event(event)

    # ========== Error事件 ==========

    @staticmethod
    def error(
        message_id: str | None = None,
        code: str = "INTERNAL_ERROR",
        message: str = "An error occurred",
        details: dict | None = None,
    ) -> str:
        """构建错误事件。

        Args:
            message_id: 消息ID，如果为None则自动生成
            code: 错误代码
            message: 错误消息
            details: 错误详情

        Returns:
            SSE事件字符串
        """
        error_metadata = ErrorSSEMetadata(
            code=code,
            message=message,
            details=details or {},
        )
        event = SSEEvent(
            id=message_id or f"error-{uuid.uuid4()}",
            type=SSEEventType.ERROR,
            metadata=error_metadata.to_dict(),
        )
        return SSEBuilder._build_event(event)

    # ========== 批量事件构建 ==========

    @staticmethod
    def build_text_sequence(message_id: str, text_chunks: list[str]) -> list[str]:
        """构建完整的文本事件序列。

        Args:
            message_id: 消息ID
            text_chunks: 文本块列表

        Returns:
            SSE事件字符串列表
        """
        events = [SSEBuilder.text_start(message_id)]
        for chunk in text_chunks:
            events.append(SSEBuilder.text_delta(message_id, chunk))
        events.append(SSEBuilder.text_end(message_id))
        return events

    @staticmethod
    def build_error_response(error_message: str, code: str = "INTERNAL_ERROR") -> str:
        """构建错误响应（包含开始、内容、结束）。

        Args:
            error_message: 错误消息
            code: 错误代码

        Returns:
            完整的SSE错误响应字符串
        """
        message_id = f"error-{uuid.uuid4()}"
        events = [
            SSEBuilder.text_start(message_id),
            SSEBuilder.text_delta(message_id, f"错误: {error_message}"),
            SSEBuilder.text_end(message_id),
        ]
        return "".join(events)
