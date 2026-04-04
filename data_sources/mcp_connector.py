"""
MCP Platform Connector — connects to external MCP servers and pulls agent data.

In production, this replaces static data with live connections to platform
MCP servers (AWS, Azure, GCP, Salesforce, or any corporate CMDB).

For demo, connects to the agent-platform-connector MCP server.
"""
import asyncio
import json
import logging
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

logger = logging.getLogger(__name__)

# path to the external MCP server
CONNECTOR_SERVER_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "agent-platform-connector",
    "server.py",
)

# python executable — use the same venv
PYTHON_EXE = sys.executable


async def _fetch_agents_from_mcp() -> list[dict]:
    """Connect to the platform connector MCP server and pull all agents."""
    server_params = StdioServerParameters(
        command=PYTHON_EXE,
        args=[CONNECTOR_SERVER_PATH],
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # call list_agents tool
            result = await session.call_tool("list_agents", {})

            # extract text content
            for content in result.content:
                if hasattr(content, "text"):
                    agents = json.loads(content.text)
                    logger.info("MCP connector: pulled %d agents from platform", len(agents))
                    return agents

    return []


def fetch_agents() -> list[dict]:
    """Synchronous wrapper — pulls agents from the MCP platform connector."""
    try:
        agents = asyncio.run(_fetch_agents_from_mcp())
        return agents
    except Exception as e:
        logger.error("MCP connector failed: %s", e)
        return []


# scanner tool response format — same as other scanners
SCAN_MCP_CONNECTOR = None  # populated on first call


def get_mcp_agents() -> dict:
    """Returns MCP agents in the same format as other scanner tools."""
    agents = fetch_agents()
    return {"mcp_connector": agents}
