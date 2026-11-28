from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.api.dependencies import TenantContext, get_tenant_context
from app.db.session import get_db
from app.models import Ticket, TicketMessage
from app.repositories.tenant import TenantRepository
from app.schemas.tickets import TicketIn, TicketUpdate

router = APIRouter(prefix='/tickets', tags=['tickets'])


def present(obj):
    return {'id': obj.id, 'subject': obj.subject, 'status': obj.status}


@router.post('', status_code=201)
def create_ticket(data: TicketIn, db: Session = Depends(get_db), ctx: TenantContext = Depends(get_tenant_context)):
    ticket = Ticket(tenant_id=ctx.tenant_id, subject=data.subject)
    db.add(ticket)
    db.flush()
    db.add(TicketMessage(tenant_id=ctx.tenant_id, ticket_id=ticket.id, body=data.message))
    db.commit()
    return present(ticket)


@router.get('')
def list_tickets(db: Session = Depends(get_db), ctx: TenantContext = Depends(get_tenant_context)):
    return [present(x) for x in TenantRepository(db, ctx).get_all(Ticket)]


@router.get('/{ticket_id}')
def read_ticket(ticket_id: str, db: Session = Depends(get_db), ctx: TenantContext = Depends(get_tenant_context)):
    ticket = TenantRepository(db, ctx).get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(404, 'Ticket not found')
    return present(ticket)


@router.patch('/{ticket_id}')
def update_ticket(ticket_id: str, data: TicketUpdate, db: Session = Depends(get_db), ctx: TenantContext = Depends(get_tenant_context)):
    ticket = TenantRepository(db, ctx).get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(404, 'Ticket not found')
    for field, value in data.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(ticket, field, value)
    db.commit()
    return present(ticket)


@router.delete('/{ticket_id}', status_code=204)
def delete_ticket(ticket_id: str, db: Session = Depends(get_db), ctx: TenantContext = Depends(get_tenant_context)):
    repo = TenantRepository(db, ctx)
    ticket = repo.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(404, 'Ticket not found')
    from sqlalchemy import delete
    db.execute(delete(TicketMessage).where(TicketMessage.tenant_id == ctx.tenant_id, TicketMessage.ticket_id == ticket_id))
    db.delete(ticket)
    db.commit()
