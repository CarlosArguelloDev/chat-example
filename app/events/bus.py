from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from redis.asyncio import Redis


class EventBus:
    """Redis Streams event bus for channel adapters and worker fan-out."""

    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    async def publish(self, stream: str, event: dict[str, Any]) -> str:
        return await self.redis.xadd(stream, {"payload": json.dumps(event, default=str)})

    async def consume(
        self,
        stream: str,
        *,
        last_id: str = "$",
        block_ms: int = 5000,
    ) -> AsyncIterator[dict[str, Any]]:
        current_id = last_id
        while True:
            response = await self.redis.xread({stream: current_id}, block=block_ms, count=10)
            for _, events in response:
                for event_id, values in events:
                    current_id = event_id
                    yield json.loads(values["payload"])
