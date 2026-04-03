"""
MCP Server for Agent Identity Security.

Registers all tools, resources, and prompts and runs via stdio transport.

Usage:
    python -m mcp_server.server

Configuration via environment variables:
    ANTHROPIC_API_KEY: Required for LLM calls during discovery/review
    LLM_MODEL: Model to use (default: claude-sonnet-4-20250514)
"""
import sys
import os
import json
import asyncio
import logging
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

# MCP SDK imports
try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import (
        Tool,
        TextContent,
        Resource,
        ResourceContents,
        Prompt,
        PromptMessage,
        PromptArgument,
    )
    MCP_AVAILABLE = True
except ImportError:
    MCP_AVAILABLE = False
    print("MCP SDK not installed. Run: pip install mcp", file=sys.stderr)

from mcp_server.tools import ALL_TOOLS
from mcp_server.resources import ALL_RESOURCES
from mcp_server.prompts import ALL_PROMPTS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ais.mcp.server")


class AgentIdentityMCPServer:
    """
    MCP Server that exposes Agent Identity Security functionality.

    Tools: run_discovery, run_access_review, get_agent, get_governance_status, update_agent
    Resources: registry, policies, team-directory, governance-checklist
    Prompts: agent_risk_analysis, executive_summary, remediation_plan
    """

    def __init__(self):
        self._server = None

    def create_server(self) -> "Server":
        """Create and configure the MCP server."""
        if not MCP_AVAILABLE:
            raise RuntimeError("MCP SDK not installed. Run: pip install mcp")

        server = Server("agent-identity-security")

        # ── Tools ──

        @server.list_tools()
        async def list_tools():
            return [
                Tool(
                    name=tool_def.name,
                    description=tool_def.description,
                    inputSchema=tool_def.parameters,
                )
                for tool_def in ALL_TOOLS
            ]

        @server.call_tool()
        async def call_tool(name: str, arguments: dict[str, Any]):
            tool_def = None
            for t in ALL_TOOLS:
                if t.name == name:
                    tool_def = t
                    break

            if tool_def is None:
                return [TextContent(
                    type="text",
                    text=json.dumps({"error": f"Unknown tool: {name}"})
                )]

            try:
                result = await tool_def.handler(**arguments)

                if isinstance(result, dict):
                    text = json.dumps(result, indent=2, default=str)
                else:
                    text = str(result)

                return [TextContent(type="text", text=text)]

            except Exception as e:
                logger.exception(f"Error executing tool {name}")
                return [TextContent(
                    type="text",
                    text=json.dumps({"error": str(e)})
                )]

        # ── Resources ──

        @server.list_resources()
        async def list_resources():
            return [
                Resource(
                    uri=res_def.uri,
                    name=res_def.name,
                    description=res_def.description,
                    mimeType=res_def.mime_type,
                )
                for res_def in ALL_RESOURCES
            ]

        @server.read_resource()
        async def read_resource(uri: str):
            res_def = None
            for r in ALL_RESOURCES:
                if r.uri == uri:
                    res_def = r
                    break

            if res_def is None:
                return ResourceContents(
                    uri=uri,
                    mimeType="application/json",
                    text=json.dumps({"error": f"Unknown resource: {uri}"})
                )

            try:
                if res_def.handler:
                    content = await res_def.handler()
                else:
                    content = json.dumps({"error": "Resource handler not configured"})

                return ResourceContents(
                    uri=uri,
                    mimeType=res_def.mime_type,
                    text=content,
                )

            except Exception as e:
                logger.exception(f"Error reading resource {uri}")
                return ResourceContents(
                    uri=uri,
                    mimeType="application/json",
                    text=json.dumps({"error": str(e)})
                )

        # ── Prompts ──

        @server.list_prompts()
        async def list_prompts():
            prompts = []
            for prompt_def in ALL_PROMPTS:
                arguments = []
                if prompt_def.arguments:
                    for arg in prompt_def.arguments:
                        arguments.append(PromptArgument(
                            name=arg["name"],
                            description=arg.get("description", ""),
                            required=arg.get("required", False),
                        ))

                prompts.append(Prompt(
                    name=prompt_def.name,
                    description=prompt_def.description,
                    arguments=arguments if arguments else None,
                ))
            return prompts

        @server.get_prompt()
        async def get_prompt(name: str, arguments: dict[str, str] | None = None):
            prompt_def = None
            for p in ALL_PROMPTS:
                if p.name == name:
                    prompt_def = p
                    break

            if prompt_def is None:
                return {"error": f"Unknown prompt: {name}"}

            template = prompt_def.template
            if arguments:
                for key, value in arguments.items():
                    template = template.replace(f"{{{key}}}", value)

            return {
                "messages": [
                    PromptMessage(
                        role="user",
                        content=TextContent(type="text", text=template),
                    )
                ]
            }

        self._server = server
        return server

    async def run(self):
        """Run the MCP server using stdio transport."""
        server = self.create_server()

        logger.info("Starting Agent Identity Security MCP Server...")
        logger.info(f"Tools: {len(ALL_TOOLS)} ({', '.join(t.name for t in ALL_TOOLS)})")
        logger.info(f"Resources: {len(ALL_RESOURCES)} ({', '.join(r.name for r in ALL_RESOURCES)})")
        logger.info(f"Prompts: {len(ALL_PROMPTS)} ({', '.join(p.name for p in ALL_PROMPTS)})")

        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream, server.create_initialization_options())


def main():
    """Main entry point."""
    if not MCP_AVAILABLE:
        print("Error: MCP SDK not installed.", file=sys.stderr)
        print("Install with: pip install mcp", file=sys.stderr)
        sys.exit(1)

    asyncio.run(AgentIdentityMCPServer().run())


if __name__ == "__main__":
    main()
