"""MCP protocol integration for HelloAgents tool system."""

from __future__ import annotations

import asyncio
import json
import threading
from typing import Any, Dict, List, Optional

from hello_agents.tools.base import Tool, ToolParameter
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client, get_default_environment

from app.config import get_settings


def _format_exception(exc: BaseException) -> str:
    """Unwrap ExceptionGroup / TaskGroup errors into a readable message."""
    if isinstance(exc, BaseExceptionGroup):
        parts = [_format_exception(sub) for sub in exc.exceptions]
        return "; ".join(p for p in parts if p)
    cause = exc.__cause__ or exc.__context__
    if cause and str(cause) not in str(exc):
        return f"{exc} ({cause})"
    return str(exc)


def _run_async(coro):
    """Run async MCP calls from sync HelloAgents agent code."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    result: dict[str, Any] = {}
    error: list[BaseException] = []

    def _runner() -> None:
        try:
            result["value"] = asyncio.run(coro)
        except BaseException as exc:  # noqa: BLE001
            error.append(exc)

    thread = threading.Thread(target=_runner, daemon=True)
    thread.start()
    thread.join()
    if error:
        raise RuntimeError(_format_exception(error[0])) from error[0]
    return result["value"]


def _format_tool_result(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            text = getattr(block, "text", None)
            if text:
                parts.append(text)
            else:
                parts.append(str(block))
        return "\n".join(parts)
    return str(content)


class MCPProxyTool(Tool):
    """Single MCP tool exposed as a HelloAgents Tool."""

    def __init__(
        self,
        mcp_tool: "MCPTool",
        mcp_name: str,
        description: str,
        input_schema: Optional[dict[str, Any]] = None,
    ):
        super().__init__(name=mcp_name, description=description or mcp_name)
        self._mcp = mcp_tool
        self._mcp_name = mcp_name
        self._input_schema = input_schema or {}

    def get_parameters(self) -> List[ToolParameter]:
        properties = self._input_schema.get("properties", {})
        required = set(self._input_schema.get("required", []))
        if not properties:
            return [
                ToolParameter(
                    name="input",
                    type="string",
                    description="Tool input",
                    required=False,
                )
            ]

        params: List[ToolParameter] = []
        for name, schema in properties.items():
            params.append(
                ToolParameter(
                    name=name,
                    type=schema.get("type", "string"),
                    description=schema.get("description", ""),
                    required=name in required,
                    default=schema.get("default"),
                )
            )
        return params

    def run(self, parameters: Dict[str, Any]) -> str:
        return self._mcp.call_tool(self._mcp_name, parameters)


class MCPTool:
    """
    MCP server wrapper compatible with HelloAgents.

    With auto_expand=True, one MCPTool instance expands into many
    individual tools (e.g. amap_maps_text_search, amap_maps_weather).
    """

    def __init__(
        self,
        name: str,
        command: str,
        args: Optional[List[str]] = None,
        env: Optional[Dict[str, str]] = None,
        auto_expand: bool = True,
    ):
        self.name = name
        self.command = command
        self.args = args or []
        self.env = env or {}
        self.auto_expand = auto_expand
        self._expanded_tools: Dict[str, MCPProxyTool] = {}
        self._loaded = False
        self._load_lock = threading.Lock()
        self._call_lock = threading.Lock()

    @property
    def tools(self) -> Dict[str, MCPProxyTool]:
        self._ensure_loaded()
        return self._expanded_tools

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._load_lock:
            if self._loaded:
                return
            if self.auto_expand:
                try:
                    for proxy in _run_async(self._fetch_proxy_tools()):
                        self._expanded_tools[proxy.name] = proxy
                except Exception as exc:
                    raise RuntimeError(
                        "Failed to start Amap MCP server. "
                        "Ensure Node.js/npx is installed and run: "
                        "npx -y @amap/amap-maps-mcp-server. "
                        f"Details: {_format_exception(exc)}"
                    ) from exc
                if not self._expanded_tools:
                    raise RuntimeError(
                        "Amap MCP server started but returned no tools. "
                        "Check AMAP_MAPS_API_KEY in .env."
                    )
            self._loaded = True

    async def _fetch_proxy_tools(self) -> List[MCPProxyTool]:
        server_env = get_default_environment()
        server_env.update({k: v for k, v in self.env.items() if v})

        params = StdioServerParameters(
            command=self.command,
            args=self.args,
            env=server_env,
        )

        proxies: List[MCPProxyTool] = []
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                listed = await session.list_tools()
                for item in listed.tools:
                    schema = item.inputSchema if isinstance(item.inputSchema, dict) else {}
                    proxies.append(
                        MCPProxyTool(
                            mcp_tool=self,
                            mcp_name=item.name,
                            description=item.description or item.name,
                            input_schema=schema,
                        )
                    )
        return proxies

    def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> str:
        with self._call_lock:
            try:
                return _run_async(self._call_tool_async(tool_name, arguments))
            except Exception as exc:
                return f"MCP call failed ({tool_name}): {_format_exception(exc)}"

    async def _call_tool_async(self, tool_name: str, arguments: Dict[str, Any]) -> str:
        server_env = get_default_environment()
        server_env.update({k: v for k, v in self.env.items() if v})

        params = StdioServerParameters(
            command=self.command,
            args=self.args,
            env=server_env,
        )

        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments)
                if result.isError:
                    return f"MCP tool error: {_format_tool_result(result.content)}"
                return _format_tool_result(result.content)

    def register_into(self, registry) -> None:
        """Register all expanded tools into a HelloAgents ToolRegistry."""
        self._ensure_loaded()
        for proxy in self._expanded_tools.values():
            registry.register_tool(proxy)


def create_amap_mcp_tool() -> MCPTool:
    """Shared Amap MCP tool instance for travel sub-agents."""
    from app.config import require_amap_api_key

    require_amap_api_key()
    settings = get_settings()
    return MCPTool(
        name="amap_mcp",
        command="npx",
        args=["-y", "@amap/amap-maps-mcp-server"],
        env={"AMAP_MAPS_API_KEY": settings.amap_api_key},
        auto_expand=True,
    )
