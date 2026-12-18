
from fastapi import APIRouter, Depends , HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.api.dependencies import TenantContext, get_tenant_context
from app.services.llm.fallback import FallbackExecutor
from app.services.llm.model_router import ModelRouter, TaskType
from app.services.llm.runtime import get_llm_executor
from app.services.llm.sse import encode_sse

from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Ticket, TicketMessage
from app.repositories.tenant import TenantRepository

from collections.abc import Callable

from app.services.llm.metered_provider import MeteredLLMProvider
from app.services.llm.usage_meter import get_usage_recorder
from app.services.llm.prompts import load_support_prompt




router = APIRouter(
    prefix="/drafts",
    tags=["drafts"],
)


class DraftRequest(BaseModel):
    customer_message: str = Field(
        min_length=1,
        max_length=4000,
    )


@router.post("/stream")
def stream_draft(
    data: DraftRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    executor: FallbackExecutor = Depends(get_llm_executor),
    recorder: Callable[..., None] = Depends(get_usage_recorder),
       ):
    
    
    # Authentication and tenant context are resolved
    # before streaming begins.
    prompt = load_support_prompt("v1")
    
    messages = [
        {
            "role": "system",
            "content": prompt.content,
        },
        {
            "role": "user",
            "content": data.customer_message,
        },
    ]

    router = ModelRouter()

    models = router.get_models(
        TaskType.RESPONSE_GENERATION
    )

    
    metered_provider = MeteredLLMProvider(
        provider=executor.retrying_provider.provider,
        tenant_id=ctx.tenant_id,
        recorder=recorder,
        provider_type="ollama",
        prompt_version=prompt.version,
    )

    chunks = executor.stream(
        messages=messages,
        models=models,
        provider_override=metered_provider,
    )


    return StreamingResponse(
        encode_sse(chunks),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )




@router.post("/tickets/{ticket_id}/stream")
def stream_ticket_draft(
    ticket_id: str,
    db: Session = Depends(get_db),
    ctx: TenantContext = Depends(get_tenant_context),
    executor: FallbackExecutor = Depends(get_llm_executor),
    recorder: Callable[..., None] = Depends(get_usage_recorder),
        ):
    
    # 1. Find the ticket within the authenticated tenant.
    ticket = TenantRepository(db, ctx).get(
        Ticket, ticket_id
    )

    if ticket is None:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found",
        )

    # 2. Read a message belonging to this ticket and tenant.
    ticket_message = (
        db.query(TicketMessage)
        .filter(
            TicketMessage.tenant_id == ctx.tenant_id,
            TicketMessage.ticket_id == ticket.id,
        )
        .first()
    )

    if ticket_message is None:
        raise HTTPException(
            status_code=422,
            detail="Ticket has no messages",
        )

    prompt = load_support_prompt("v1")
    
    # 3. Build the AI prompt.
    messages = [
        {
            "role": "system",
            "content": prompt.content ,
        },
        {
            "role": "user",
            "content": (
                f"Ticket subject: {ticket.subject}\n"
                f"Customer message: {ticket_message.body}"
            ),
        },
    ]

    # 4. Get the primary and fallback models.
    model_router = ModelRouter()

    models = model_router.get_models(
        TaskType.RESPONSE_GENERATION
    )

    # 5. Generate text in chunks.
    
    metered_provider = MeteredLLMProvider(
        provider=executor.retrying_provider.provider,
        tenant_id=ctx.tenant_id,
        recorder=recorder,
        provider_type="ollama",
        prompt_version=prompt.version,
    )

    chunks = executor.stream(
        messages=messages,
        models=models,
        provider_override=metered_provider,
    )


    # 6. Send chunks as Server-Sent Events.
    return StreamingResponse(
        encode_sse(chunks),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
