
import hashlib
from datetime import datetime, timezone
from uuid import UUID

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.revoked_token import RevokedToken


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def revoke_token(
    db: Session,
    token: str,
    user_id: UUID,
) -> None:
    token_hash = hash_token(token)

    existing_token = db.scalar(
        select(RevokedToken).where(
            RevokedToken.token_hash == token_hash
        )
    )

    if existing_token:
        return

    payload = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )

    expires_at = datetime.fromtimestamp(
        payload["exp"],
        tz=timezone.utc,
    )

    revoked_token = RevokedToken(
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at,
    )

    db.add(revoked_token)
    db.commit()


def is_token_revoked(
    db: Session,
    token: str,
) -> bool:
    token_hash = hash_token(token)

    revoked_token = db.scalar(
        select(RevokedToken).where(
            RevokedToken.token_hash == token_hash
        )
    )

    return revoked_token is not None
