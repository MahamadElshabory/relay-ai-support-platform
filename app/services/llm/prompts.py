
from dataclasses import dataclass
from pathlib import Path

PROMPTS_DIR = (
    Path(__file__).resolve().parents[2]
    / "prompts"
)

@dataclass(frozen=True)
class PromptTemplate:
    version: str
    content: str

def load_support_prompt(
    version: str = "v1",
) -> PromptTemplate:

    if version not in {"v1"}:
        raise ValueError(
            f"Unsupported prompt version: {version}"
        )

    path = (
        PROMPTS_DIR
        / "support_draft"
        / f"{version}.txt"
    )

    content = path.read_text(
        encoding="utf-8"
    ).strip()

    return PromptTemplate(
        version=version,
        content=content,
    )