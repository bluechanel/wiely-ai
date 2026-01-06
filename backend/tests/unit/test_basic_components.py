"""测试基础组件：异常、常量、模型、SSE构建器。"""

import pytest

from app.core.constants import DATA_PREFIX, DEFAULT_MAX_HISTORY, DEFAULT_MAX_TOOL_CALLS
from app.core.exceptions import (
    AuthenticationError,
    ConfigurationError,
    LLMProviderError,
    MCPConnectionError,
    RateLimitError,
    ToolExecutionError,
    ValidationError,
    WielyAIException,
)
from app.domain.models.message import Message, MessageChunk, MessageChunkType, MessageRole
from app.domain.models.sse import SSEEvent, SSEEventType
from app.domain.models.tool import Tool, ToolCall
from app.infrastructure.streaming.sse_builder import SSEBuilder


class TestExceptions:
    """测试异常系统。"""

    def test_base_exception(self):
        """测试基础异常。"""
        exc = WielyAIException("Test error", code="TEST_ERROR", status_code=500)
        assert exc.message == "Test error"
        assert exc.code == "TEST_ERROR"
        assert exc.status_code == 500
        assert str(exc) == "Test error"

    def test_exception_to_dict(self):
        """测试异常转换为字典。"""
        exc = WielyAIException("Test error", code="TEST_ERROR")
        result = exc.to_dict()
        assert result["error"]["code"] == "TEST_ERROR"
        assert result["error"]["message"] == "Test error"

    def test_validation_error(self):
        """测试验证错误。"""
        exc = ValidationError("Invalid field", field="username")
        assert exc.status_code == 400
        assert exc.code == "VALIDATION_ERROR"
        assert exc.details["field"] == "username"

    def test_llm_provider_error(self):
        """测试LLM提供商错误。"""
        original_error = ValueError("API error")
        exc = LLMProviderError("Request failed", provider="openai", original_error=original_error)
        assert exc.status_code == 502
        assert exc.code == "LLM_PROVIDER_ERROR"
        assert "openai" in exc.message
        assert exc.details["provider"] == "openai"
        assert "ValueError" in exc.details["original_error"]

    def test_tool_execution_error(self):
        """测试工具执行错误。"""
        exc = ToolExecutionError(
            "Execution failed", tool_name="search", tool_args={"query": "test"}
        )
        assert exc.code == "TOOL_EXECUTION_ERROR"
        assert exc.details["tool_name"] == "search"
        assert exc.details["tool_args"]["query"] == "test"


class TestConstants:
    """测试常量定义。"""

    def test_data_prefix(self):
        """测试SSE数据前缀。"""
        assert DATA_PREFIX == "data: "

    def test_default_values(self):
        """测试默认值常量。"""
        assert DEFAULT_MAX_HISTORY == 20
        assert DEFAULT_MAX_TOOL_CALLS == 5


class TestMessageModels:
    """测试消息相关模型。"""

    def test_message_creation(self):
        """测试消息创建。"""
        from app.domain.models.message import MessagePart, MessagePartType

        msg = Message(
            id="msg-123",
            role=MessageRole.USER,
            parts=[MessagePart(type=MessagePartType.TEXT, text="Hello")],
        )
        assert msg.id == "msg-123"
        assert msg.role == MessageRole.USER
        assert len(msg.parts) == 1

    def test_message_to_dict(self):
        """测试消息转换为字典。"""
        from app.domain.models.message import MessagePart, MessagePartType

        msg = Message(
            id="msg-123",
            role=MessageRole.USER,
            parts=[
                MessagePart(type=MessagePartType.TEXT, text="Hello"),
                MessagePart(type=MessagePartType.TEXT, text="World"),
            ],
        )
        result = msg.to_dict()
        assert result["role"] == "user"
        assert result["content"] == "Hello World"

    def test_message_chunk(self):
        """测试消息块。"""
        chunk = MessageChunk(type=MessageChunkType.MESSAGE, data="test content")
        assert chunk.type == MessageChunkType.MESSAGE
        assert chunk.data == "test content"


class TestToolModels:
    """测试工具相关模型。"""

    def test_tool_creation(self):
        """测试工具定义创建。"""
        tool = Tool(
            name="search",
            description="Search the web",
            inputSchema={"type": "object", "properties": {"query": {"type": "string"}}},
        )
        assert tool.name == "search"
        assert tool.description == "Search the web"

    def test_tool_to_openai_format(self):
        """测试工具转换为OpenAI格式。"""
        tool = Tool(
            name="search",
            description="Search the web",
            inputSchema={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        )
        openai_format = tool.to_openai_format()
        assert openai_format["type"] == "function"
        assert openai_format["function"]["name"] == "search"
        assert openai_format["function"]["strict"] is True
        assert "query" in openai_format["function"]["parameters"]["properties"]


class TestSSEModels:
    """测试SSE模型。"""

    def test_sse_event_creation(self):
        """测试SSE事件创建。"""
        event = SSEEvent(
            id="evt-123",
            type=SSEEventType.TEXT_START,
        )
        assert event.id == "evt-123"
        assert event.type == SSEEventType.TEXT_START

    def test_sse_event_to_dict(self):
        """测试SSE事件转换为字典。"""
        event = SSEEvent(
            id="evt-123",
            type=SSEEventType.TEXT_DELTA,
            delta="Hello",
            metadata={"extra": "data"},
        )
        result = event.to_dict()
        assert result["id"] == "evt-123"
        assert result["type"] == "text-delta"
        assert result["delta"] == "Hello"
        assert result["extra"] == "data"


class TestSSEBuilder:
    """测试SSE构建器。"""

    def test_text_start(self):
        """测试文本开始事件构建。"""
        result = SSEBuilder.text_start("msg-123")
        assert "data: " in result
        assert "msg-123" in result
        assert "text-start" in result
        assert result.endswith("\n\n")

    def test_text_delta(self):
        """测试文本增量事件构建。"""
        result = SSEBuilder.text_delta("msg-123", "Hello")
        assert "data: " in result
        assert "msg-123" in result
        assert "text-delta" in result
        assert "Hello" in result

    def test_text_end(self):
        """测试文本结束事件构建。"""
        result = SSEBuilder.text_end("msg-123")
        assert "data: " in result
        assert "msg-123" in result
        assert "text-end" in result

    def test_reasoning_events(self):
        """测试reasoning事件构建。"""
        start = SSEBuilder.reasoning_start("rsn-123")
        assert "reasoning-start" in start

        delta = SSEBuilder.reasoning_delta("rsn-123", "thinking...")
        assert "reasoning-delta" in delta
        assert "thinking..." in delta

        end = SSEBuilder.reasoning_end("rsn-123")
        assert "reasoning-end" in end

    def test_tool_events(self):
        """测试工具事件构建。"""
        start = SSEBuilder.tool_input_start("tool-123", "search")
        assert "tool-input-start" in start
        assert "tool-123" in start
        assert "search" in start

        available = SSEBuilder.tool_input_available("tool-123", "search", '{"query":"test"}')
        assert "tool-input-available" in available
        # JSON会被转义，所以检查转义后的版本
        assert '\\"query\\"' in available or '"query"' in available

        output = SSEBuilder.tool_output_available("tool-123", "Result found")
        assert "tool-output-available" in output
        assert "Result found" in output

    def test_error_event(self):
        """测试错误事件构建。"""
        result = SSEBuilder.error(
            message_id="err-123", code="TEST_ERROR", message="Something went wrong"
        )
        assert "data: " in result
        assert "err-123" in result
        assert "error" in result
        assert "TEST_ERROR" in result
        assert "Something went wrong" in result

    def test_build_text_sequence(self):
        """测试构建文本事件序列。"""
        chunks = ["Hello", " ", "World"]
        events = SSEBuilder.build_text_sequence("msg-123", chunks)

        assert len(events) == 5  # start + 3 deltas + end
        assert "text-start" in events[0]
        assert "Hello" in events[1]
        assert "World" in events[3]
        assert "text-end" in events[4]

    def test_build_error_response(self):
        """测试构建错误响应。"""
        response = SSEBuilder.build_error_response("Test error", code="TEST_ERROR")
        assert "data: " in response
        assert "text-start" in response
        assert "错误: Test error" in response
        assert "text-end" in response


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
