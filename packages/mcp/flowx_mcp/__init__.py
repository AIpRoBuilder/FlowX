"""FlowX MCP server — wrap core + ag_ui_workflow as MCP tools."""

from importlib.metadata import PackageNotFoundError, version

from .server import main, create_server


def _distribution_version() -> str:
    try:
        return version("flowx")
    except PackageNotFoundError:
        return "1.0.2"


__all__ = ["main", "create_server"]
__version__ = _distribution_version()
