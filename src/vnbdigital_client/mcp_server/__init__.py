"""
MCP server for vnbdigital.de grid operator data (optional extra ``mcp``).

Exposes the client's lookups as Model Context Protocol tools. Install with
``pip install "vnbdigital-client[mcp]"`` and start it with ``vnbdigital-mcp``
(stdio transport).
"""

import sys


def main() -> None:
    """Start the vnbdigital MCP server (stdio transport)."""
    try:
        from vnbdigital_client.mcp_server.server import main as _run
    except ImportError as exc:
        if (exc.name or "").split(".")[0] != "mcp":
            raise
        sys.exit(
            "vnbdigital-mcp needs the optional extra 'mcp': "
            'pip install "vnbdigital-client[mcp]" '
            '(or: uvx --from "vnbdigital-client[mcp]" vnbdigital-mcp)'
        )
    _run()
