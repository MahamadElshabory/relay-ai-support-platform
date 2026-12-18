
import json
import logging

from collections.abc import Iterable, Iterator


logger = logging.getLogger(__name__)


def encode_sse(chunks: Iterable[str]) -> Iterator[str]:

    try:

        for chunk in chunks:

            if not chunk:
                continue

            data = json.dumps(
                {"text": chunk},
                ensure_ascii=False,
            )

            yield f"event: chunk\ndata: {data}\n\n"

    except Exception:

        # Record the real failure on the server.
        logger.exception("LLM streaming failed")

        # Send a safe message to the client.
        error_data = json.dumps({
            "message": (
                "Draft generation failed. "
                "Please try again."
            )
        })

        yield f"event: error\ndata: {error_data}\n\n"
        return

    # Only send 'done' if generation completed successfully.
    yield "event: done\ndata: {}\n\n"
