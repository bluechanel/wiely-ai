"""SSE（Server-Sent Events）相关的领域模型。"""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class SSEEventType(str, Enum):
    """SSE事件类型枚举。"""

    # Reasoning相关事件
    REASONING_START = "reasoning-start"
    REASONING_DELTA = "reasoning-delta"
    REASONING_END = "reasoning-end"

    # Text相关事件
    TEXT_START = "text-start"
    TEXT_DELTA = "text-delta"
    TEXT_END = "text-end"

    # Tool相关事件
    TOOL_INPUT_START = "tool-input-start"
    TOOL_INPUT_DELTA = "tool-input-delta"
    TOOL_INPUT_AVAILABLE = "tool-input-available"
    TOOL_OUTPUT_AVAILABLE = "tool-output-available"

    # Error事件
    ERROR = "error"


class SSEEvent(BaseModel):
    """SSE事件模型。"""

    id: str = Field(..., description="事件ID")
    type: SSEEventType = Field(..., description="事件类型")
    delta: str | None = Field(None, description="增量内容")
    metadata: dict[str, Any] = Field(default_factory=dict, description="额外元数据")

    class Config:
        """Pydantic配置。"""

        use_enum_values = True

    def to_dict(self) -> dict[str, Any]:
        """转换为字典格式。

        Returns:
            事件字典
        """
        # 工具相关事件不包含id字段
        if self.type in (
            SSEEventType.TOOL_INPUT_START,
            SSEEventType.TOOL_INPUT_DELTA,
            SSEEventType.TOOL_INPUT_AVAILABLE,
            SSEEventType.TOOL_OUTPUT_AVAILABLE,
        ):
            result = {"type": self.type}
        else:
            result = {"id": self.id, "type": self.type}

        if self.delta is not None:
            result["delta"] = self.delta
        if self.metadata:
            result.update(self.metadata)
        return result


class ToolCallSSEMetadata(BaseModel):
    """工具调用SSE元数据。"""

    toolCallId: str = Field(..., description="工具调用ID")
    toolName: str = Field(..., description="工具名称")
    input: str | None = Field(None, description="工具输入")
    output: str | None = Field(None, description="工具输出")

    def to_dict(self) -> dict[str, Any]:
        """转换为字典格式。

        Returns:
            元数据字典
        """
        result = {"toolCallId": self.toolCallId, "toolName": self.toolName}
        if self.input is not None:
            result["input"] = self.input
        if self.output is not None:
            result["output"] = self.output
        return result


class ErrorSSEMetadata(BaseModel):
    """错误SSE元数据。"""

    code: str = Field(..., description="错误代码")
    message: str = Field(..., description="错误消息")
    details: dict = Field(default_factory=dict, description="错误详情")

    def to_dict(self) -> dict[str, Any]:
        """转换为字典格式。

        Returns:
            元数据字典
        """
        return {"code": self.code, "message": self.message, "details": self.details}
