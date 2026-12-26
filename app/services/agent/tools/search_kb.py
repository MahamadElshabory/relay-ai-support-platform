
import json
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field

from app.services.agent.runner import AgentTool
from app.services.agent.deadline import (
    has_active_deadline,
    remaining_seconds,
)


class SearchKBArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=3, ge=1, le=5)


class KBSearcher(Protocol):
    def search(
        self,
        tenant_id: str,
        query: str,
        limit: int,
    ) -> list[dict[str, Any]]:
        ...


def build_search_kb_tool(
    tenant_id: str,
    retriever: KBSearcher,
) -> AgentTool:

    if not tenant_id:
        raise ValueError("Trusted tenant_id is required")

    
    def execute(args: BaseModel) -> str:
        validated = SearchKBArgs.model_validate(args)

        # Check before retrieval.
        if has_active_deadline():
            remaining_seconds()

        results = retriever.search(
            tenant_id=tenant_id,
            query=validated.query,
            limit=validated.limit,
        )

        # Check after retrieval.
        if has_active_deadline():
            remaining_seconds()

        return json.dumps(
            {"results": results},
            ensure_ascii=False,
            default=str,
        )


    return AgentTool(
        name="search_kb",
        args_schema=SearchKBArgs,
        execute=execute,
    )
