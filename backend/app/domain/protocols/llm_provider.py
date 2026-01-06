"""LLM提供商抽象接口。

定义LLM提供商的协议，支持不同的LLM实现（OpenAI, Anthropic等）。
"""

from abc import ABC, abstractmethod
from typing import AsyncGenerator
from app.domain.models.message import MessageChunk


class ILLMProvider(ABC):
    """LLM提供商抽象接口。

    定义与LLM交互的标准接口，支持流式响应。
    """

    @abstractmethod
    async def get_response(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        **kwargs,
    ) -> AsyncGenerator[MessageChunk, None]:
        """从LLM获取流式响应。

        Args:
            messages: 对话消息列表
            tools: 可用工具定义列表
            **kwargs: 额外的配置参数

        Yields:
            消息块字典，包含:
                - type: "reasoning" | "message" | "tool_call"
                - data: 对应类型的数据

        Raises:
            LLMProviderError: LLM服务调用失败
            TimeoutError: 请求超时
        """
        pass

    @abstractmethod
    async def close(self) -> None:
        """关闭LLM客户端并清理资源。

        确保所有连接被正确关闭，资源被释放。
        """
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """获取LLM提供商名称。

        Returns:
            提供商名称，如 "openai", "anthropic"
        """
        pass

    @property
    @abstractmethod
    def model(self) -> str:
        """获取当前使用的模型名称。

        Returns:
            模型名称，如 "gpt-4", "claude-3-opus"
        """
        pass


class ILLMProviderFactory(ABC):
    """LLM提供商工厂接口。

    用于创建不同类型的LLM提供商实例。
    """

    @abstractmethod
    def create_provider(self, provider_type: str, **config) -> ILLMProvider:
        """根据类型创建LLM提供商。

        Args:
            provider_type: 提供商类型，如 "openai", "anthropic"
            **config: 提供商配置参数

        Returns:
            LLM提供商实例

        Raises:
            ConfigurationError: 配置无效
            ValueError: 不支持的提供商类型
        """
        pass
