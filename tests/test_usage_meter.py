
from decimal import Decimal

from sqlalchemy import select

from app.main import app
from app.db.session import get_db
from app.models import Tenant, UsageEvent
from app.services.llm.usage_meter import record_usage

from tests.conftest import user

def test_record_usage(client):

    # Register a tenant in the isolated test database.
    user(client, "meteringtest")

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)

    try:
        tenant = db.scalar(select(Tenant))
        assert tenant is not None

        event = record_usage(
            db=db,
            tenant_id=tenant.id,
            model="gemma2:2b",
            status="success",
            input_tokens=100,
            output_tokens=50,
            latency_ms=1500,
            estimated_cost_usd=Decimal("0.00"),
            prompt_version="v1",
        )

        saved = db.get(UsageEvent, event.id)

        assert saved is not None
        assert saved.tenant_id == tenant.id
        assert saved.model == "gemma2:2b"
        assert saved.status == "success"
        assert saved.input_tokens == 100
        assert saved.output_tokens == 50
        assert saved.latency_ms == 1500
        assert saved.estimated_cost_usd == Decimal("0.00")
        assert saved.prompt_version == "v1"

    finally:
        db_generator.close()