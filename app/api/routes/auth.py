from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.core.security import create_token, hash_password, verify_password
from app.api.dependencies import TenantContext, get_tenant_context
from app.db.session import get_db
from app.models import Tenant, User
from app.schemas.auth import RegisterIn, LoginIn

router = APIRouter(prefix='/auth', tags=['auth'])


@router.post('/register', status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == str(data.email))):
        raise HTTPException(409, 'Email already registered')
    tenant = Tenant(name=data.tenant_name)
    db.add(tenant)
    db.flush()
    user = User(tenant_id=tenant.id, email=str(data.email), password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Email already registered')
    return {'user_id': user.id, 'tenant_id': tenant.id}


@router.post('/login')
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == str(data.email)))
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, 'Invalid credentials')
    return {'access_token': create_token(user.id, user.tenant_id), 'token_type': 'bearer'}


@router.get('/me')
def me(ctx: TenantContext = Depends(get_tenant_context)):
    return {'user_id': ctx.user_id, 'tenant_id': ctx.tenant_id}
