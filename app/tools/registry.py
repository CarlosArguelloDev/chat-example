from __future__ import annotations

from app.core.exceptions import ValidationAppError
from app.tools.base import Tool, ToolContext, ToolResult
from app.tools.datetime_tool import CurrentTimeTool


class ToolRegistry:
    def __init__(self, tools: list[Tool] | None = None) -> None:
        self._tools = {tool.name: tool for tool in (tools or [CurrentTimeTool()])}

    def schemas(self) -> list[dict[str, object]]:
        return [tool.llm_schema() for tool in self._tools.values()]

    def names(self) -> list[str]:
        return list(self._tools)

    async def execute(
        self,
        name: str,
        arguments: dict[str, object],
        context: ToolContext,
    ) -> ToolResult:
        tool = self._tools.get(name)
        if tool is None:
            raise ValidationAppError(f"Unknown tool: {name}")
        return await tool.run(arguments, context)
