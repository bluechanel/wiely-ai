# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Wiely AI Backend v2.0** is a fully refactored FastAPI-based chatbot backend with:
- Clean layered architecture (API → Domain → Infrastructure)
- Dependency injection for loose coupling
- LLM integration (OpenAI-compatible)
- MCP (Model Context Protocol) servers for extensible tool execution
- Mem0 for persistent conversation memory
- SSE (Server-Sent Events) for streaming responses

## Development Commands

### Environment Setup
```bash
# Install dependencies with uv
uv sync

# Create .env file from template
cp .env.example .env
# Edit .env and fill in your API keys

# Required environment variables:
# - OPENAI_API_KEY
# - MEM0_API_KEY
# - TAVILY_API_KEY (for MCP server, add to .env)
```

### Running the Application
```bash
# Development server with auto-reload
uv run fastapi dev app/main.py

# Production server
uv run fastapi run app/main.py
```

### Testing
```bash
# Run all tests
uv run pytest

# Run specific test file
uv run pytest tests/unit/test_basic_components.py -v

# Run with coverage
uv run pytest --cov=app tests/

# Type checking
pyright
```

## Architecture (v2.0 Refactored)

### Layered Architecture
```
API Layer (Controllers)
    ↓
Domain Layer (Services + Models + Protocols)
    ↓
Infrastructure Layer (External Service Clients)
    ↓
Core Layer (DI Container, Exceptions, Constants)
```

### Directory Structure
```
app/
├── api/                          # API层：HTTP端点
│   ├── v1/
│   │   ├── chat.py              # 聊天端点
│   │   └── health.py            # 健康检查
│   └── middleware.py            # 中间件（限流、错误处理）
│
├── domain/                       # 领域层：业务逻辑
│   ├── models/                  # 领域模型（Pydantic）
│   │   ├── message.py           # Message, MessageChunk
│   │   ├── chat.py              # ChatRequest, ConversationContext
│   │   ├── tool.py              # Tool, ToolCall, ToolResult
│   │   └── sse.py               # SSEEvent, SSEEventType
│   │
│   ├── services/                # 业务服务
│   │   ├── chat_service.py           # 聊天编排（替代ChatAgent）
│   │   ├── conversation_service.py   # 对话历史管理
│   │   └── tool_execution_service.py # 工具执行
│   │
│   └── protocols/               # 抽象接口（ABC）
│       ├── llm_provider.py      # ILLMProvider
│       ├── mcp_client.py        # IMCPClient, IMCPClientManager
│       └── memory_provider.py   # IMemoryProvider
│
├── infrastructure/               # 基础设施层：外部服务
│   ├── llm/
│   │   └── openai_provider.py   # OpenAI实现
│   │
│   ├── mcp/
│   │   ├── client.py            # MCP客户端管理器
│   │   └── tool_registry.py     # 工具注册表（带缓存）
│   │
│   ├── memory/
│   │   └── mem0_provider.py     # Mem0实现
│   │
│   └── streaming/
│       └── sse_builder.py       # SSE构建器（消除重复代码）
│
├── core/                         # 核心工具
│   ├── exceptions.py            # 异常层次
│   ├── di_container.py          # 依赖注入容器
│   └── constants.py             # 常量
│
├── config/
│   └── settings.py              # 配置（Pydantic Settings）
│
└── utils/
    ├── logging.py               # 日志配置
    └── validators.py            # 输入验证
```

### Key Components

**ChatService** (`app/domain/services/chat_service.py`)
- Main orchestrator, replacing the 356-line ChatAgent god object
- Responsibilities: coordinate LLM, tools, memory, and SSE streaming
- ~200 lines with single responsibility

**ConversationService** (`app/domain/services/conversation_service.py`)
- Manages conversation history and memory integration
- Builds context with relevant memories from Mem0
- Handles message history truncation

**ToolExecutionService** (`app/domain/services/tool_execution_service.py`)
- Tool discovery and execution
- Optimized tool lookup via ToolRegistry (O(1) vs O(n*m))
- Parallel tool execution support

**MCPClientManager** (`app/infrastructure/mcp/client.py`)
- Manages multiple MCP server connections
- Connection pooling and lifecycle management
- Supports both stdio and streamable-http transports

**SSEBuilder** (`app/infrastructure/streaming/sse_builder.py`)
- Unified SSE event construction
- Eliminates 20+ instances of duplicated SSE formatting code
- Methods: `text_start()`, `text_delta()`, `tool_input_start()`, etc.

**DI Container** (`app/core/di_container.py`)
- Dependency injection using `dependency-injector`
- All services configured here for easy testing and swapping

### Message Flow

1. User sends POST to `/api/chat/`
2. Middleware: rate limiting, validation
3. ChatService.process_message() orchestrates:
   - ConversationService builds context with memory
   - LLMProvider streams response chunks
   - SSEBuilder formats events
   - ToolExecutionService executes tools if needed
4. Response streamed as SSE events:
   - `reasoning-start/delta/end`: Extended thinking
   - `text-start/delta/end`: Text response
   - `tool-input-start/available`: Tool call
   - `tool-output-available`: Tool result
5. Recursive calls for multi-turn tool interactions

### SSE Event Format

All events follow this structure:
```
data: {"id": "<event-id>", "type": "<event-type>", "delta": "...", ...}\n\n
```

Event types:
- `reasoning-start`, `reasoning-delta`, `reasoning-end`
- `text-start`, `text-delta`, `text-end`
- `tool-input-start`, `tool-input-available`, `tool-output-available`
- `error`

### Configuration

**Environment Variables** (see `.env.example`):
- LLM: `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `LLM_MODEL`
- Memory: `MEM0_API_KEY`
- Security: `ALLOWED_ORIGINS`, `RATE_LIMIT_PER_MINUTE`
- Performance: `MAX_HISTORY`, `MAX_TOOL_CALLS`, `CACHE_TTL_SECONDS`

**MCP Servers** (`servers_config.json`):
- Use environment variables for API keys (NOT hardcoded)
- Supports stdio and streamable-http transports

### Error Handling

Unified exception hierarchy (`app/core/exceptions.py`):
```python
WielyAIException
├── ValidationError (400)
├── AuthenticationError (401)
├── LLMProviderError (502)
├── MCPConnectionError (503)
├── ToolExecutionError (500)
├── MemoryProviderError (502)
└── RateLimitError (429)
```

All exceptions include:
- `code`: Error code
- `message`: Human-readable message
- `status_code`: HTTP status
- `details`: Additional context
- `to_dict()`: JSON serialization

### Design Patterns Used

1. **Dependency Injection**: All layers use DI for loose coupling
2. **Protocol/Interface**: Abstract interfaces for swappable implementations
3. **Builder**: SSEBuilder for complex SSE event construction
4. **Factory**: LLMProviderFactory (future extensibility)
5. **Repository**: ToolRegistry with caching
6. **Strategy**: Different LLM/Memory providers via protocols

## Key Improvements from v1.0

### Modularity
- ChatAgent (356 lines) split into 4 focused services (~100 lines each)
- Each class has single responsibility

### Performance
- Tool registry caching (eliminates redundant lookups)
- Connection pooling for MCP clients
- Optimized tool search: O(n*m) → O(1)

### Security
- No hardcoded API keys
- CORS from configuration
- Input validation and sanitization
- Rate limiting middleware

### Maintainability
- Dependency injection for testability
- Consistent error handling
- No code duplication (SSE builder)
- Unified type annotations (new-style: `list[X]`, `dict[X, Y]`)

### Robustness
- Comprehensive exception hierarchy
- Resource cleanup with AsyncExitStack
- Retry logic with exponential backoff
- Proper async resource management

## Testing Strategy

Unit tests in `tests/unit/`:
- Test models, exceptions, constants
- Test SSE builder output format
- Mock dependencies for service tests

Integration tests in `tests/integration/`:
- End-to-end chat flow
- Tool execution with real MCP servers
- Error scenarios

Run tests:
```bash
uv run pytest -v
```

## Adding New Features

### Add a new LLM Provider
1. Create class implementing `ILLMProvider` in `app/infrastructure/llm/`
2. Register in DI container (`app/core/di_container.py`)
3. No changes needed to services layer

### Add a new MCP Server
1. Add configuration to `servers_config.json`
2. Set environment variables for API keys
3. System auto-discovers tools

### Add a new API Endpoint
1. Create router in `app/api/v1/`
2. Register in `app/main.py`
3. Use dependency injection to get services

## Common Issues

**Import errors**: Ensure you're using `uv run` prefix for all commands

**MCP server connection fails**: Check `servers_config.json` and environment variables

**Rate limiting**: Adjust `RATE_LIMIT_PER_MINUTE` in `.env`

**Memory/LLM errors**: Verify API keys in `.env`

## Code Quality Standards

- **Type hints**: All functions and methods
- **Docstrings**: Google-style for all public APIs
- **Line length**: Max 100 characters
- **Imports**: Absolute imports, grouped by stdlib/third-party/local
- **Async**: Proper resource cleanup with `async with` or `AsyncExitStack`
- **Error handling**: Specific exceptions, never bare `except`
- **Testing**: Unit tests for new services/utils
