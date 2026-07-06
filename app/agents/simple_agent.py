"""HelloAgents SimpleAgent wrapper with MCP tool support."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Optional, Union

from hello_agents import HelloAgentsLLM
from hello_agents.tools.base import Tool
from hello_agents.tools.registry import ToolRegistry

_AGENT_PROJECTS = Path(__file__).resolve().parents[2] / "Agent Projects"
if str(_AGENT_PROJECTS) not in sys.path:
    sys.path.insert(0, str(_AGENT_PROJECTS))

from my_simple_agent import MySimpleAgent  # noqa: E402

from app.tools.mcp_tools import MCPTool  # noqa: E402


class SimpleAgent(MySimpleAgent):
    """MySimpleAgent + HelloAgents ToolRegistry + add_tool(MCPTool)."""

    def __init__(
        self,
        name: str,
        prompt: Optional[str] = None,
        system_prompt: Optional[str] = None,
        llm: Optional[HelloAgentsLLM] = None,
        tool_registry: Optional[ToolRegistry] = None,
        enable_tool_calling: bool = True,
        **kwargs: Any,
    ):
        resolved_prompt = system_prompt if system_prompt is not None else prompt
        if llm is None:
            llm = HelloAgentsLLM()

        self.tools: dict[str, Tool] = {}
        registry = tool_registry or ToolRegistry()
        use_tools = enable_tool_calling and registry is not None

        super().__init__(
            name=name,
            llm=llm,
            system_prompt=resolved_prompt,
            tool_registry=registry if use_tools else None,
            enable_tool_calling=use_tools,
            **kwargs,
        )

    def add_tool(self, tool: Union[MCPTool, Tool]) -> None:
        """Add a HelloAgents Tool or an auto-expanding MCPTool."""
        if isinstance(tool, MCPTool):
            tool.register_into(self.tool_registry)
            self.tools.update(tool.tools)
            print(f"✅ {self.name} 已挂载 MCP 工具包 {tool.name}，共 {len(tool.tools)} 个工具")
            print(f"   工具列表: {list(self.tools.keys())}")
            return

        self.tool_registry.register_tool(tool)
        self.tools[tool.name] = tool


__all__ = ["SimpleAgent", "HelloAgentsLLM", "ToolRegistry"]
