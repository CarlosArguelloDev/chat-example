from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from app.tools.base import Tool, ToolContext, ToolResult


class CurrentTimeArgs(BaseModel):
    timezone: str = Field(default="UTC", description="IANA timezone name, such as UTC or America/Mexico_City")


class CurrentTimeTool(Tool):
    name = "current_time"
    description = "Get the current date and time for a specific IANA timezone."
    args_schema = CurrentTimeArgs

    async def run(self, arguments: dict[str, object], context: ToolContext) -> ToolResult:
        args = self.args_schema.model_validate(arguments)
        try:
            tz = ZoneInfo(args.timezone)
        except Exception:
            tz = UTC
        now = datetime.now(tz)
        return ToolResult(
            content=now.isoformat(),
            data={"timezone": str(tz), "iso": now.isoformat()},
        )
