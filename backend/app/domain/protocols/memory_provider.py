"""记忆提供商抽象接口。

定义记忆存储和检索的协议，支持不同的记忆系统实现。
"""

from abc import ABC, abstractmethod


class IMemoryProvider(ABC):
    """记忆提供商抽象接口。

    定义与记忆系统交互的标准接口，支持存储和检索对话记忆。
    """

    @abstractmethod
    async def search(
        self,
        query: str,
        user_id: str,
        limit: int = 5,
        filters: dict | None = None,
    ) -> list[dict]:
        """搜索相关记忆。

        Args:
            query: 搜索查询
            user_id: 用户ID
            limit: 返回结果数量限制
            filters: 额外的过滤条件

        Returns:
            记忆列表，每个记忆包含:
                - memory: 记忆内容
                - score: 相关性分数
                - metadata: 元数据

        Raises:
            MemoryProviderError: 搜索失败
            ValidationError: 参数验证失败
        """
        pass

    @abstractmethod
    async def add(
        self,
        content: str,
        user_id: str,
        metadata: dict | None = None,
    ) -> str:
        """添加新记忆。

        Args:
            content: 记忆内容
            user_id: 用户ID
            metadata: 元数据（如对话ID、时间戳等）

        Returns:
            记忆ID

        Raises:
            MemoryProviderError: 添加失败
            ValidationError: 参数验证失败
        """
        pass

    @abstractmethod
    async def delete(
        self,
        memory_id: str,
        user_id: str,
    ) -> bool:
        """删除指定记忆。

        Args:
            memory_id: 记忆ID
            user_id: 用户ID

        Returns:
            是否删除成功

        Raises:
            MemoryProviderError: 删除失败
            ResourceNotFoundError: 记忆不存在
        """
        pass

    @abstractmethod
    async def clear_user_memories(self, user_id: str) -> int:
        """清空用户的所有记忆。

        Args:
            user_id: 用户ID

        Returns:
            删除的记忆数量

        Raises:
            MemoryProviderError: 清空失败
        """
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """获取记忆提供商名称。

        Returns:
            提供商名称，如 "mem0", "redis"
        """
        pass


class IMemoryCache(ABC):
    """记忆缓存接口。

    提供内存级别的记忆缓存，加速频繁访问的记忆检索。
    """

    @abstractmethod
    async def get(self, key: str) -> list[dict] | None:
        """从缓存获取记忆。

        Args:
            key: 缓存键（通常是query的哈希）

        Returns:
            记忆列表，如果未缓存返回None
        """
        pass

    @abstractmethod
    async def set(
        self,
        key: str,
        value: list[dict],
        ttl: int | None = None,
    ) -> None:
        """设置缓存。

        Args:
            key: 缓存键
            value: 记忆列表
            ttl: 过期时间（秒），None表示使用默认值
        """
        pass

    @abstractmethod
    async def invalidate(self, pattern: str | None = None) -> int:
        """使缓存失效。

        Args:
            pattern: 键模式，None表示清空所有缓存

        Returns:
            清除的缓存项数量
        """
        pass

    @property
    @abstractmethod
    def size(self) -> int:
        """获取缓存大小。

        Returns:
            缓存项数量
        """
        pass
