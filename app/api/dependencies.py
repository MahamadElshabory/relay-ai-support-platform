from dataclasses import dataclass
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.db.session import get_db
from app.models import User

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class TenantContext:
    tenant_id: str
    user_id: str


def get_tenant_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> TenantContext:
    if not credentials:
        raise HTTPException(401, 'Authentication required')
    try:
        payload = jwt.decode(credentials.credentials, get_settings().jwt_secret, algorithms=['HS256'])
        user_id = payload['sub']
        token_tenant = payload['tenant_id']
    except (jwt.PyJWTError, KeyError, TypeError):
        raise HTTPException(401, 'Invalid or expired token')
    user = db.get(User, user_id)
    if user is None or user.tenant_id != token_tenant:
        raise HTTPException(401, 'Invalid identity')
    return TenantContext(tenant_id=user.tenant_id, user_id=user.id)
