"""消息相关的领域模型。"""

from enum import Enum
from typing import Literal, Annotated

from pydantic import BaseModel, Field, StringConstraints
from openai.types.chat import ParsedFunctionToolCall

class MessageRole(str, Enum):
    """消息角色枚举。"""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"

class TextPart(BaseModel):
    type: str = "text"
    text: str
    state: str | None = None


class ReasoningPart(BaseModel):
    type: str = "reasoning"
    text: str
    state: str


class ToolPart(BaseModel):
    type: Annotated[str, StringConstraints(pattern=r"^tool-.+")]
    toolCallId: str
    state: str
    input: dict | None
    output: dict | None


class DataPart(BaseModel):
    type: Annotated[str, StringConstraints(pattern=r"^data-.+")]
    data: dict | None


class SourceUrlPart(BaseModel):
    type: str = "source-url"
    sourceId: str
    url: str


class SourceDocumentPart(BaseModel):
    type: str = "source-document"
    sourceId: str
    mediaType: str
    title: str


class FilePart(BaseModel):
    type: str = "file"
    mediaType: str
    url: str
    filename: str | None

class Message(BaseModel):
    """消息模型。

    表示一条完整的对话消息。
    """

    id: str = Field(..., description="消息ID")
    role: MessageRole = Field(..., description="消息角色")
    parts: list[
        TextPart
        | ReasoningPart
        | ToolPart
        | DataPart
        | SourceUrlPart
        | SourceDocumentPart
        | FilePart
    ] = Field(default_factory=list, description="消息部分列表")

    class Config:
        """Pydantic配置。"""

        use_enum_values = True

    # def to_dict(self) -> dict:
    #     """转换为LLM API格式的字典。

    #     Returns:
    #         符合LLM API格式的消息字典
    #     """
    #     # 合并所有text parts
    #     content = " ".join(part.text for part in self.parts)
    #     # role已经是字符串（因为use_enum_values=True）
    #     return {"role": self.role, "content": content}


class MessageChunkType(str, Enum):
    """消息块类型枚举。"""

    REASONING = "reasoning"
    MESSAGE = "message"
    TOOL_CALL = "tool_call"


class MessageChunk(BaseModel):
    """消息块模型。

    表示LLM流式响应中的一个消息块。
    """

    type: MessageChunkType = Field(..., description="消息块类型")
    data: str | list[ParsedFunctionToolCall] = Field(..., description="消息块数据")

    class Config:
        """Pydantic配置。"""

        use_enum_values = True


class Memory(BaseModel):
    """记忆模型。

    表示一条存储的对话记忆。
    """

    id: str | None = Field(None, description="记忆ID")
    memory: str = Field(..., description="记忆内容")
    score: float | None = Field(None, description="相关性分数")
    metadata: dict = Field(default_factory=dict, description="元数据")

    def to_context_string(self) -> str:
        """转换为上下文字符串。

        Returns:
            格式化的记忆字符串
        """
        return f"- {self.memory}"
