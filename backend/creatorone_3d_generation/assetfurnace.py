"""AssetFurnace MCP bridge. It drives the existing local studio; it does not copy its UI."""
from __future__ import annotations
import asyncio, os
from pathlib import Path
from typing import Any

class AssetFurnaceClient:
    def __init__(self, lab_path: str | None = None):
        self.lab_path = str(Path(lab_path or os.environ.get("CREATORONE_ASSETFURNACE_LAB", "")).expanduser())
        if not self.lab_path or not Path(self.lab_path).is_file():
            raise RuntimeError("Set CREATORONE_ASSETFURNACE_LAB to the installed AssetFurnace lab executable")

    async def _call(self, tool: str, arguments: dict[str, Any]) -> Any:
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
        except ImportError as exc:
            raise RuntimeError("Install the MCP Python client in the CreatorOne generation worker") from exc
        params = StdioServerParameters(command=self.lab_path, args=["mcp"], env=os.environ.copy())
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool, arguments=arguments)
                if getattr(result, "isError", False):
                    raise RuntimeError("AssetFurnace: " + "; ".join(getattr(c, "text", "") for c in result.content))
                return result

    async def create(self, *, task: str, prompt: str = "", image_path: str | None = None, options: dict | None = None) -> Any:
        want = "character" if task == "character" else "prop"
        args = {"want": want, "description": prompt, "add_wording": True}
        if image_path:
            args["image_path"] = str(Path(image_path).expanduser().resolve())
        if options:
            args.update(options)
        return await self._call("create", args)

    async def status(self, run_id: str, wait_seconds: int = 10) -> Any:
        return await self._call("run_status", {"run_id": run_id, "wait_seconds": min(max(wait_seconds, 0), 50)})
