"""对话服务：管理对话历史和记忆集成。"""

from loguru import logger

from app.core.constants import DEFAULT_MAX_HISTORY
from app.domain.models.chat import ConversationContext
from app.domain.protocols.memory_provider import IMemoryProvider


class ConversationService:
    """对话历史和记忆管理服务。"""

    def __init__(
        self,
        memory_provider: IMemoryProvider,
        system_prompt: str = "你是一个AI助手",
        max_history: int = DEFAULT_MAX_HISTORY,
    ):
        """初始化对话服务。

        Args:
            memory_provider: 记忆提供商
            system_prompt: 系统提示词
            max_history: 最大历史记录数
        """
        self._memory = memory_provider
        self._system_prompt = system_prompt
        self._max_history = max_history
        # 存储对话历史：{chat_id: [messages]}
        self._conversations: dict[str, list[dict]] = {}

    async def build_context(
        self,
        user_id: str,
        chat_id: str,
        user_message: str,
    ) -> ConversationContext:
        """构建对话上下文。

        注意：此方法会将用户消息保存到对话历史中。

        Args:
            user_id: 用户ID
            chat_id: 对话ID
            user_message: 用户消息

        Returns:
            对话上下文对象
        """
        # 获取或创建对话历史
        if chat_id not in self._conversations:
            self._conversations[chat_id] = []

        messages = self._conversations[chat_id]

        # 限制历史记录长度
        if len(messages) > self._max_history * 2:  # 每轮对话包括user+assistant两条消息
            messages = messages[-self._max_history * 2 :]
            self._conversations[chat_id] = messages

        # 【修复】先保存用户消息到对话历史
        self._conversations[chat_id].append({
            "role": "user",
            "content": user_message,
        })

        # 搜索相关记忆
        relevant_memories = []
        try:
            memory_results = await self._memory.search(
                query=user_message,
                user_id=user_id,
                limit=5,
            )
            relevant_memories = memory_results
            logger.debug(f"Found {len(relevant_memories)} relevant memories for user {user_id}")
        except Exception as e:
            logger.warning(f"Failed to search memories: {e}")

        # 准备消息上下文（用于LLM调用，包含记忆信息）
        # 注意：这是一个临时列表，不会直接修改对话历史
        context_messages = messages.copy()

        # 如果有相关记忆，修改最后一条用户消息，添加记忆信息
        if relevant_memories:
            # 移除刚添加的用户消息
            context_messages.pop()
            # 添加包含记忆的用户消息
            memory_text = "之前对话中的相关信息：\n"
            memory_text += "\n".join(f"- {m.get('memory', '')}" for m in relevant_memories)
            context_messages.append({
                "role": "user",
                "content": memory_text + "\n\n" + user_message,
            })

        # 构建上下文对象
        context = ConversationContext(
            user_id=user_id,
            chat_id=chat_id,
            messages=context_messages,
            memories=[m for m in relevant_memories],
            system_prompt=self._system_prompt,
        )

        return context

    def add_message(self, chat_id: str, role: str, content: str) -> None:
        """添加消息到对话历史。

        Args:
            chat_id: 对话ID
            role: 消息角色
            content: 消息内容
        """
        if chat_id not in self._conversations:
            self._conversations[chat_id] = []

        self._conversations[chat_id].append({
            "role": role,
            "content": content,
        })

    def add_assistant_message(
        self,
        chat_id: str,
        content: str | None = None,
        tool_calls: list[dict] | None = None,
    ) -> None:
        """添加assistant消息到对话历史。

        支持普通文本回复和工具调用两种情况。

        Args:
            chat_id: 对话ID
            content: 消息内容（文本回复）
            tool_calls: 工具调用列表（工具调用情况）
        """
        if chat_id not in self._conversations:
            self._conversations[chat_id] = []

        message: dict = {"role": "assistant"}

        if tool_calls:
            # 工具调用情况
            message["content"] = None
            message["tool_calls"] = tool_calls
        else:
            # 普通文本回复
            message["content"] = content

        self._conversations[chat_id].append(message)

    def add_tool_result(self, chat_id: str, tool_call_id: str, content: str) -> None:
        """添加工具结果到对话历史。

        Args:
            chat_id: 对话ID
            tool_call_id: 工具调用ID
            content: 工具执行结果
        """
        if chat_id not in self._conversations:
            self._conversations[chat_id] = []

        self._conversations[chat_id].append({
            "role": "tool",
            "tool_call_id": tool_call_id,
            "content": content,
        })

    def get_history(self, chat_id: str) -> list[dict]:
        """获取对话历史。

        Args:
            chat_id: 对话ID

        Returns:
            消息列表
        """
        return self._conversations.get(chat_id, []).copy()

    def clear_history(self, chat_id: str) -> None:
        """清空对话历史。

        Args:
            chat_id: 对话ID
        """
        if chat_id in self._conversations:
            del self._conversations[chat_id]
            logger.info(f"Cleared conversation history for chat {chat_id}")
