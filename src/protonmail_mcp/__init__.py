"""protonmail-mcp: an MCP server for Proton Mail via ProtonMail Bridge.

The version has a single source, ``version`` in pyproject.toml; here it is read
from the installed package's metadata. The server reports the same version in serverInfo.
"""
from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("protonmail-mcp")
except PackageNotFoundError:  # run from the source without the package installed
    __version__ = "0+unknown"
