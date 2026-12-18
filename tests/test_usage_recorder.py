
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.db.session import get_db
from app.models import Tenant, UsageEvent

from app.services.llm.metered_provider import (
    MeteredLLMProvider,
)
from app.services.llm.mock_provider import (
    MockLLMProvider,
)
from app.services.llm.usage_meter import (
    build_usage_recorder,
)

from tests.conftest import user


def test_metered_call_is_saved_to_database(client):

    # Create a real tenant in the test database.
    user(client, "usage-test")

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)

    try:
        tenant = db.scalar(select(Tenant))

        assert tenant is not None

        # Use the same isolated test database.
        factory = sessionmaker(
            bind=db.get_bind(),
            expire_on_commit=False,
        )

        recorder = build_usage_recorder(factory)

        provider = MeteredLLMProvider(
            provider=MockLLMProvider("Hello Relay!"),
            tenant_id=tenant.id,
            recorder=recorder,
        )

        response = provider.generate(
            messages=[
                {
                    "role": "user",
                    "content": "Hello",
                }
            ],
            model="mock-model",
        )

        assert response.text == "Hello Relay!"

        # Verify the record was actually saved.
        events = db.scalars(
            select(UsageEvent).where(
                UsageEvent.tenant_id == tenant.id
            )
        ).all()

        assert len(events) == 1

        event = events[0]

        assert event.model == "mock-model"
        assert event.status == "success"
        assert event.input_tokens == 0
        assert event.output_tokens == 0
        assert event.latency_ms >= 0

    finally:
        db_generator.close()
