
from dataclasses import dataclass


class ToolPermissionDenied(PermissionError):
    """The agent requested a tool it cannot use."""


@dataclass(frozen=True)
class ToolPermissionPolicy:
    allowed_tools: frozenset[str]

    def allows(self, tool_name: str) -> bool:
        return tool_name in self.allowed_tools
