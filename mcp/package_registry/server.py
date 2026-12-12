from mcp.server.fastmcp import FastMCP

from backend.app.services.bisect import PACKAGE_FIXTURES


mcp = FastMCP("Package Patrol Synthetic Registry")


@mcp.tool()
def search_package(query: str) -> dict:
    """Search the synthetic package registry."""
    return {
        "mode": "SIMULATED",
        "packages": [name for name in PACKAGE_FIXTURES if query.lower() in name.lower()],
    }


@mcp.tool()
def list_versions(package_name: str) -> dict:
    """List deterministic versions for a synthetic package."""
    return {
        "mode": "SIMULATED",
        "package_name": package_name,
        "versions": PACKAGE_FIXTURES.get(package_name, []),
    }


@mcp.tool()
def get_package_metadata(package_name: str) -> dict:
    """Get metadata for a synthetic package."""
    return {
        "mode": "SIMULATED",
        "package_name": package_name,
        "source": "synthetic fixture",
        "versions": PACKAGE_FIXTURES.get(package_name, []),
        "dependencies": {"demo-core": ">=1.0"},
    }


@mcp.tool()
def get_dependencies(package_name: str) -> dict:
    """Get synthetic dependency information."""
    return {
        "mode": "SIMULATED",
        "package_name": package_name,
        "dependencies": {"demo-core": ">=1.0"},
    }


if __name__ == "__main__":
    mcp.run()
