
import pytest

from app.services.llm.prompts import (
    load_support_prompt,
)

def test_load_support_prompt_v1():

    prompt = load_support_prompt("v1")

    assert prompt.version == "v1"

    assert "customer support agent" in (
        prompt.content
    )

    assert "Do not invent refund policies" in (
        prompt.content
    )

def test_invalid_prompt_version():

    with pytest.raises(
        ValueError,
        match="Unsupported prompt version",
    ):
        load_support_prompt("v99")