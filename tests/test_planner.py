from app.agents.planner import ConversationPlanner


def test_planner_selects_time_tool() -> None:
    plan = ConversationPlanner().plan(
        message="What time is it today?",
        message_count=2,
        rag_enabled=True,
        tools_enabled=True,
        compression_threshold=10,
    )
    assert plan.tool_names == ["current_time"]


def test_planner_enables_context_compression() -> None:
    plan = ConversationPlanner().plan(
        message="Continue",
        message_count=50,
        rag_enabled=False,
        tools_enabled=False,
        compression_threshold=32,
    )
    assert plan.compress_context is True
