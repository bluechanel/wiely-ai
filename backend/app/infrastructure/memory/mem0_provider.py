"""Mem0记忆提供商实现。"""

from loguru import logger
from mem0 import AsyncMemoryClient

from app.core.exceptions import MemoryProviderError, ValidationError
from app.domain.protocols.memory_provider import IMemoryProvider


class Mem0Provider(IMemoryProvider):
    """Mem0记忆提供商实现。"""

    def __init__(self, api_key: str):
        """初始化Mem0 Provider。

        Args:
            api_key: Mem0 API密钥
        """
        self._api_key = api_key
        self._client: AsyncMemoryClient | None = None

    def _get_client(self) -> AsyncMemoryClient:
        """获取Mem0客户端实例。

        Returns:
            AsyncMemoryClient实例
        """
        if self._client is None:
            self._client = AsyncMemoryClient(api_key=self._api_key)
        return self._client

    async def search(
        self,
        query: str,
        user_id: str,
        limit: int = 5,
        filters: dict | None = None,
    ) -> list[dict]:
        """搜索相关记忆。"""
        if not query:
            raise ValidationError("Query cannot be empty", field="query")
        if not user_id:
            raise ValidationError("User ID cannot be empty", field="user_id")

        try:
            client = self._get_client()

            # 构建过滤条件
            search_filters = filters or {}
            if "AND" not in search_filters:
                search_filters = {"AND": [{"user_id": user_id}]}
            elif not any(f.get("user_id") == user_id for f in search_filters.get("AND", [])):
                search_filters["AND"].append({"user_id": user_id})

            # 执行搜索
            results = await client.search(
                query,
                version="v2",
                filters=search_filters,
                limit=limit,
            )

            # 转换结果格式
            memories = []
            for item in results["results"]:
                memories.append({
                    "id": item.get("id"),
                    "memory": item.get("memory", ""),
                    "score": item.get("score", 0.0),
                    "metadata": item.get("metadata", {}),
                })

            logger.debug(f"Found {len(memories)} memories for user {user_id}")
            return memories

        except Exception as e:
            logger.error(f"Memory search failed: {e}")
            raise MemoryProviderError(
                f"Failed to search memories: {e}",
                operation="search",
            ) from e

    async def add(
        self,
        content: str,
        user_id: str,
        metadata: dict | None = None,
    ) -> str:
        """添加新记忆。"""
        if not content:
            raise ValidationError("Content cannot be empty", field="content")
        if not user_id:
            raise ValidationError("User ID cannot be empty", field="user_id")

        try:
            client = self._get_client()

            # 准备元数据
            mem_metadata = metadata or {}
            mem_metadata["user_id"] = user_id

            # 添加记忆
            result = await client.add(
                content,
                user_id=user_id,
                metadata=mem_metadata,
            )

            memory_id = result.get("id", "")
            logger.debug(f"Added memory {memory_id} for user {user_id}")
            return memory_id

        except Exception as e:
            logger.error(f"Memory add failed: {e}")
            raise MemoryProviderError(
                f"Failed to add memory: {e}",
                operation="add",
            ) from e

    async def delete(self, memory_id: str, user_id: str) -> bool:
        """删除指定记忆。"""
        if not memory_id:
            raise ValidationError("Memory ID cannot be empty", field="memory_id")

        try:
            client = self._get_client()
            await client.delete(memory_id)
            logger.debug(f"Deleted memory {memory_id}")
            return True

        except Exception as e:
            logger.error(f"Memory delete failed: {e}")
            raise MemoryProviderError(
                f"Failed to delete memory: {e}",
                operation="delete",
            ) from e

    async def clear_user_memories(self, user_id: str) -> int:
        """清空用户的所有记忆。"""
        if not user_id:
            raise ValidationError("User ID cannot be empty", field="user_id")

        try:
            client = self._get_client()
            result = await client.delete_all(user_id=user_id)
            count = result.get("deleted_count", 0)
            logger.info(f"Cleared {count} memories for user {user_id}")
            return count

        except Exception as e:
            logger.error(f"Memory clear failed: {e}")
            raise MemoryProviderError(
                f"Failed to clear memories: {e}",
                operation="clear",
            ) from e

    @property
    def name(self) -> str:
        """获取记忆提供商名称。"""
        return "mem0"
