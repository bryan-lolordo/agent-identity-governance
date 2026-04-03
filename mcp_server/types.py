"""
Shared types for MCP server — defines the shape of tools, resources, and prompts.
"""
from dataclasses import dataclass
from typing import Any, Callable, Optional


@dataclass
class ToolDefinition:
    """Definition of an MCP tool for registration."""
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable
    category: str = "general"


@dataclass
class ResourceDefinition:
    """Definition of an MCP resource for registration."""
    uri: str
    name: str
    description: str
    handler: Optional[Callable] = None
    mime_type: str = "application/json"


@dataclass
class PromptDefinition:
    """Definition of an MCP prompt template."""
    name: str
    description: str
    template: str
    arguments: Optional[list[dict]] = None
