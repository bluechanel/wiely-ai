"""输入验证工具。"""

import re

from app.core.constants import DEFAULT_MAX_MESSAGE_LENGTH
from app.core.exceptions import ValidationError


class MessageValidator:
    """消息验证器。"""

    @staticmethod
    def validate_message_length(content: str, max_length: int = DEFAULT_MAX_MESSAGE_LENGTH) -> None:
        """验证消息长度。

        Args:
            content: 消息内容
            max_length: 最大长度

        Raises:
            ValidationError: 消息超长
        """
        if len(content) > max_length:
            raise ValidationError(
                f"Message exceeds maximum length of {max_length} characters",
                field="content",
            )

    @staticmethod
    def validate_user_id(user_id: str) -> None:
        """验证用户ID。

        Args:
            user_id: 用户ID

        Raises:
            ValidationError: 用户ID无效
        """
        if not user_id:
            raise ValidationError("User ID cannot be empty", field="user_id")

        if len(user_id) > 100:
            raise ValidationError(
                "User ID exceeds maximum length of 100 characters",
                field="user_id",
            )

        # 只允许字母、数字、下划线、连字符
        if not re.match(r"^[a-zA-Z0-9_-]+$", user_id):
            raise ValidationError(
                "User ID can only contain letters, numbers, underscores, and hyphens",
                field="user_id",
            )

    @staticmethod
    def validate_chat_id(chat_id: str) -> None:
        """验证对话ID。

        Args:
            chat_id: 对话ID

        Raises:
            ValidationError: 对话ID无效
        """
        if not chat_id:
            raise ValidationError("Chat ID cannot be empty", field="chat_id")

        if len(chat_id) > 100:
            raise ValidationError(
                "Chat ID exceeds maximum length of 100 characters",
                field="chat_id",
            )

    @staticmethod
    def sanitize_input(content: str) -> str:
        """清理输入内容。

        Args:
            content: 原始内容

        Returns:
            清理后的内容
        """
        # 移除前后空白
        content = content.strip()

        # 移除控制字符（保留换行和制表符）
        content = "".join(char for char in content if char.isprintable() or char in "\n\t")

        return content
