from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OrchestrationPlan:
    use_memory: bool
    use_rag: bool
    tool_names: list[str]
    compress_context: bool


class ConversationPlanner:
    """Small policy object now, replaceable planner/executor agent later."""

    def plan(
        self,
        *,
        message: str,
        message_count: int,
        rag_enabled: bool,
        tools_enabled: bool,
        compression_threshold: int,
    ) -> OrchestrationPlan:
        lowered = message.lower()
        needs_time = any(token in lowered for token in ("time", "date", "today", "timezone"))
        retrieval_cues = (
            "?",
            "according to",
            "document",
            "docs",
            "knowledge",
            "policy",
            "manual",
            "source",
        )
        return OrchestrationPlan(
            use_memory=True,
            use_rag=rag_enabled and any(cue in lowered for cue in retrieval_cues),
            tool_names=["current_time"] if tools_enabled and needs_time else [],
            compress_context=message_count >= compression_threshold,
        )
