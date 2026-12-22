import hashlib
import secrets
from datetime import timedelta
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import models as m
from .storage import cache, session

DB = Annotated[Session, Depends(session)]
auth = APIRouter(tags=["Account"])
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe())
bearer = HTTPBearer(auto_error=False)


class Input(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class Credentials(Input):
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=128)


class Account(BaseModel):
    id: int
    email: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 43200


def digest(value: str):
    return hashlib.sha256(value.encode()).hexdigest()


def audit(conn, owner, action, row):
    conn.add(
        m.Audit(
            owner_id=owner,
            action=action,
            entity=row.__tablename__,
            record_id=row.id,
            **m.local(),
        )
    )


def resolve(conn, token):
    login = conn.scalar(
        select(m.LoginSession).where(
            m.LoginSession.digest == digest(token), m.LoginSession.expires_at > m.now()
        )
    )
    if not login:
        raise HTTPException(401, "Sign in required")
    return login


def current(
    conn: DB,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    return resolve(conn, credentials.credentials if credentials else "")


Identity = Annotated[m.LoginSession, Depends(current)]


def throttle(email):
    key = "tv:login:" + digest(email)
    count, _ = cache.pipeline().incr(key).expire(key, 60).execute()
    if count > 12:
        raise HTTPException(429, "Try again in a minute")


@auth.post("/auth/register", status_code=201, response_model=Account)
def register(body: Credentials, conn: DB):
    email = body.email.lower()
    throttle(email)
    user = m.User(
        email=email,
        password_hash=hasher.hash(body.password.get_secret_value()),
        **m.local(),
    )
    conn.add(user)
    conn.flush()
    audit(conn, user.id, "register", user)
    conn.commit()
    return user


@auth.post("/auth/login", response_model=Token)
def login(body: Credentials, conn: DB, response: Response):
    email = body.email.lower()
    throttle(email)
    user = conn.scalar(select(m.User).where(m.User.email == email))
    try:
        hasher.verify(
            user.password_hash if user else dummy, body.password.get_secret_value()
        )
    except VerifyMismatchError:
        raise HTTPException(401, "Invalid credentials") from None
    if not user:
        raise HTTPException(401, "Invalid credentials")
    token = secrets.token_urlsafe(36)
    conn.execute(delete(m.LoginSession).where(m.LoginSession.expires_at <= m.now()))
    conn.add(
        m.LoginSession(
            owner_id=user.id,
            digest=digest(token),
            expires_at=m.now() + timedelta(hours=12),
            **m.local(),
        )
    )
    audit(conn, user.id, "login", user)
    conn.commit()
    response.headers["Cache-Control"] = "no-store"
    return Token(access_token=token)


@auth.get("/users/me", response_model=Account)
def me(conn: DB, identity: Identity):
    return conn.get(m.User, identity.owner_id)


@auth.post("/auth/logout", status_code=204)
def logout(conn: DB, identity: Identity):
    audit(conn, identity.owner_id, "logout", identity)
    conn.delete(identity)
    conn.commit()
