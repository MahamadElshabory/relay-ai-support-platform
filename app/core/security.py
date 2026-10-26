from datetime import datetime, timedelta, timezone
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
from app.core.config import get_settings

hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return hasher.verify(hashed, password)
    except (VerifyMismatchError, VerificationError):
        return False


def create_token(user_id: str, tenant_id: str) -> str:
    settings = get_settings()
    return jwt.encode(
        {'sub': user_id, 'tenant_id': tenant_id,
         'exp': datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_minutes)},
        settings.jwt_secret, algorithm='HS256'
    )
