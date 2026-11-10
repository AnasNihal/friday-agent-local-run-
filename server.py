"""
Friday MCP Server — Entry Point
Run with: python server.py
"""

from mcp.server.fastmcp import FastMCP
from friday.tools import register_all_tools
from friday.prompts import register_all_prompts
from friday.resources import register_all_resources
from friday.config import config

# Create the MCP server instance
mcp = FastMCP(
    name=config.server_name,
    instructions=(
        "You are FRIDAY, a private local AI assistant. "
        "You have access to a set of tools to help the user. "
        "Be concise, accurate, and a little witty."
    ),
    host="127.0.0.1",
    port=config.mcp_server_port,
)

# Register tools, prompts, and resources
register_all_tools(mcp)
register_all_prompts(mcp)
register_all_resources(mcp)

def main():
    if config.mcp_transport == "stdio":
        mcp.run(transport="stdio")
        return

    mcp.run(transport=config.mcp_transport)

if __name__ == "__main__":
    main()
