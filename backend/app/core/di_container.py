"""依赖注入容器。

使用dependency-injector管理所有依赖关系。
"""

from dependency_injector import containers, providers

from app.config.settings import MCPConfiguration, settings
from app.domain.services.chat_service import ChatService
from app.domain.services.conversation_service import ConversationService
from app.domain.services.tool_execution_service import ToolExecutionService
from app.infrastructure.llm.openai_provider import OpenAIProvider
from app.infrastructure.mcp.client import MCPClientManager
from app.infrastructure.memory.mem0_provider import Mem0Provider
from app.infrastructure.streaming.sse_builder import SSEBuilder


class Container(containers.DeclarativeContainer):
    """应用依赖注入容器。"""

    # 配置
    config = providers.Configuration()

    # === 基础设施层 ===

    # MCP配置加载
    mcp_config = providers.Singleton(
        MCPConfiguration.load_config_file,
        file_path=settings.MCP_CONFIG_PATH,
    )

    # MCP客户端管理器
    mcp_client_manager = providers.Singleton(
        MCPClientManager,
        servers_config=mcp_config,
    )

    # LLM提供商
    llm_provider = providers.Factory(
        OpenAIProvider,
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL,
        model=settings.LLM_MODEL,
        timeout=settings.LLM_TIMEOUT,
        max_retries=settings.LLM_MAX_RETRIES,
    )

    # Memory提供商
    memory_provider = providers.Factory(
        Mem0Provider,
        api_key=settings.MEM0_API_KEY,
    )

    # SSE构建器
    sse_builder = providers.Singleton(SSEBuilder)

    # === 服务层 ===

    # 工具执行服务
    tool_execution_service = providers.Factory(
        ToolExecutionService,
        mcp_manager=mcp_client_manager,
    )

    # 对话服务
    conversation_service = providers.Factory(
        ConversationService,
        memory_provider=memory_provider,
        max_history=settings.MAX_HISTORY,
        system_prompt="/no_think 你是一个AI助手，能够使用工具帮助用户解决问题。"
    )

    # 聊天服务
    chat_service = providers.Factory(
        ChatService,
        llm_provider=llm_provider,
        tool_execution_service=tool_execution_service,
        conversation_service=conversation_service,
        sse_builder=sse_builder,
        max_tool_calls=settings.MAX_TOOL_CALLS,
    )


# 创建全局容器实例
container = Container()
