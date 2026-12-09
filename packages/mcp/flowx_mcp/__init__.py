# Modified 2026-12-07: sort imports for Ruff while retaining the public exports.
"""FlowX MCP server — wrap core + ag_ui_workflow as MCP tools."""

from importlib.metadata import PackageNotFoundError, version

from .server import create_server, main


def _distribution_version() -> str:
    try:
        return version("flowx")
    except PackageNotFoundError:
        return "1.0.2"


__all__ = ["main", "create_server"]
__version__ = _distribution_version()
