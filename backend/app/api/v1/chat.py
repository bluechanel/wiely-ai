"""聊天API端点。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from loguru import logger

from app.core.di_container import container
from app.domain.models.chat import ChatRequest
from app.domain.services.chat_service import ChatService
from app.utils.validators import MessageValidator

router = APIRouter(prefix="/chat", tags=["chat"])


def get_chat_service() -> ChatService:
    """获取聊天服务（依赖注入）。

    Returns:
        ChatService实例
    """
    return container.chat_service()


@router.post("/")
async def chat(
    body: ChatRequest,
    chat_service: Annotated[ChatService, Depends(get_chat_service)],
) -> StreamingResponse:
    """处理聊天请求。

    Args:
        body: 聊天请求体
        user_id: 用户ID（从查询参数获取）
        chat_service: 聊天服务（依赖注入）

    Returns:
        SSE流式响应
    """
    try:
        # 验证输入
        MessageValidator.validate_user_id(body.user_id)
        MessageValidator.validate_chat_id(body.id)

        # 获取用户消息
        if not body.messages:
            logger.warning("Empty messages list in request")
            return StreamingResponse(
                content=iter(["data: {\"error\": \"No messages provided\"}\n\n"]),
                media_type="text/event-stream",
            )

        # 提取最后一条用户消息
        last_message = body.messages[-1]
        if not last_message.parts:
            logger.warning("No message parts in last message")
            return StreamingResponse(
                content=iter(["data: {\"error\": \"No message content\"}\n\n"]),
                media_type="text/event-stream",
            )

        user_content = last_message.parts[0].text
        user_content = MessageValidator.sanitize_input(user_content)

        # 验证消息长度
        MessageValidator.validate_message_length(user_content)

        logger.info(f"Processing chat request for user {body.user_id}, chat {body.id}")

        # 处理消息并返回流
        return StreamingResponse(
            chat_service.process_message(
                user_message=user_content,
                user_id=body.user_id,
                chat_id=body.conversation_id,
            ),
            media_type="text/event-stream",
        )

    except Exception as e:
        logger.error(f"Error in chat endpoint: {e}")
        # 返回错误流
        from app.infrastructure.streaming.sse_builder import SSEBuilder

        error_stream = iter([SSEBuilder.build_error_response(str(e))])
        return StreamingResponse(
            error_stream,
            media_type="text/event-stream",
        )
