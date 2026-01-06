"""工具相关的领域模型。"""

from typing import Any

from pydantic import BaseModel, Field
from openai.types.chat import ParsedFunctionToolCall


class ToolInputSchema(BaseModel):
    """工具输入Schema模型。"""

    type: str = Field(..., description="Schema类型")
    properties: dict[str, Any] = Field(..., description="属性定义")
    required: list[str] = Field(default_factory=list, description="必需字段")
    additionalProperties: bool = Field(default=False, description="是否允许额外属性")


class Tool(BaseModel):
    """工具定义模型。"""

    name: str = Field(..., description="工具名称")
    description: str = Field(..., description="工具描述")
    inputSchema: dict[str, Any] = Field(..., description="输入参数Schema")

    def to_openai_format(self) -> dict:
        """转换为OpenAI函数调用格式。

        Returns:
            OpenAI格式的工具定义
        """
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": self.inputSchema.get("type", "object"),
                    "properties": self.inputSchema.get("properties", {}),
                    "required": self.inputSchema.get("required", []),
                    "additionalProperties": False,
                },
                "strict": True,
            },
        }


class ToolCall(BaseModel):
    """工具调用模型。"""

    id: str = Field(..., description="工具调用ID")
    name: str = Field(..., description="工具名称")
    arguments: dict[str, Any] = Field(..., description="工具参数")
    raw_arguments: str = Field(default="", description="原始JSON字符串格式的参数")

    @classmethod
    def from_openai_tool_call(cls, tool_call: ParsedFunctionToolCall) -> "ToolCall":
        """从OpenAI工具调用对象创建模型。

        Args:
            tool_call: OpenAI工具调用对象

        Returns:
            ToolCall实例
        """
        # 获取原始JSON字符串格式的arguments（如果可用）
        raw_args = getattr(tool_call.function, "arguments", "")

        return cls(
            id=tool_call.id,
            name=tool_call.function.name,
            arguments=tool_call.function.parsed_arguments,
            raw_arguments=raw_args,
        )


class ToolResultContent(BaseModel):
    """工具结果内容模型。"""

    type: str = Field(..., description="内容类型")
    text: str = Field(..., description="文本内容")


class ToolResult(BaseModel):
    """工具执行结果模型。"""

    tool_call_id: str = Field(..., description="工具调用ID")
    tool_name: str = Field(..., description="工具名称")
    content: list[ToolResultContent] = Field(..., description="结果内容列表")
    is_error: bool = Field(default=False, description="是否发生错误")

    def get_text_content(self) -> str:
        """获取所有文本内容的合并结果。

        Returns:
            合并的文本内容
        """
        return " ".join(item.text for item in self.content if item.type == "text")

    def to_message_format(self) -> dict:
        """转换为LLM消息格式。

        Returns:
            消息格式字典
        """
        return {
            "role": "tool",
            "tool_call_id": self.tool_call_id,
            "content": self.get_text_content(),
        }
