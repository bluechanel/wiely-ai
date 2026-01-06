"""聊天相关的领域模型。"""

from pydantic import BaseModel, Field, field_validator

from app.domain.models.message import Message


class ChatRequest(BaseModel):
    """聊天请求模型。"""

    id: str = Field(..., description="对话ID")
    model: str = Field("gpt-3.5-turbo", description="模型名称")
    webSearch: bool = Field(False, description="是否启用搜索工具")
    messages: list[Message] = Field(..., description="消息列表")
    trigger: str = Field(default="user", description="触发类型")
    user_id: str
    conversation_id: str

    @field_validator("messages")
    @classmethod
    def validate_messages_not_empty(cls, v: list[Message]) -> list[Message]:
        """验证消息列表不为空。"""
        if not v:
            raise ValueError("Messages list cannot be empty")
        return v


class ChatMetadata(BaseModel):
    """聊天元数据。"""

    user_id: str = Field(..., description="用户ID")
    chat_id: str = Field(..., description="对话ID")
    message_count: int = Field(default=0, description="消息数量")
    created_at: float | None = Field(None, description="创建时间戳")
    updated_at: float | None = Field(None, description="更新时间戳")


class ConversationContext(BaseModel):
    """对话上下文模型。

    包含对话历史和相关记忆。
    """

    user_id: str = Field(..., description="用户ID")
    chat_id: str = Field(..., description="对话ID")
    messages: list[dict] = Field(default_factory=list, description="对话消息列表")
    memories: list[dict] = Field(default_factory=list, description="相关记忆列表")
    system_prompt: str | None = Field(None, description="系统提示词")

    def build_messages_for_llm(self) -> list[dict]:
        """构建发送给LLM的消息列表。

        Returns:
            格式化的消息列表
        """
        result = []

        # 添加系统提示
        if self.system_prompt:
            result.append({"role": "system", "content": self.system_prompt})

        # 添加历史消息
        result.extend(self.messages)

        return result
