"""Shared FastAPI dependencies.

`CurrentCouple` is how an owner route learns who is signed in. Partner routes
use `CurrentActor` for the same session plus the member, when one is named.
Swapping this login stub for a real identity provider (D23) means changing
`load_session` / `load_actor`, and nothing about the routes that depend on them.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.db import get_session
from app.identity.models import Couple
from app.identity.service import Actor, load_actor, load_session

DbSessionDep = Annotated[Session, Depends(get_session)]

SessionTokenDep = Annotated[
    str | None,
    Header(
        alias="X-Session-Token",
        description="Session token, held by the web app as an HttpOnly cookie",
    ),
]


def current_couple(session: DbSessionDep, token: SessionTokenDep = None) -> Couple:
    return load_session(session, token=token)


def current_actor(session: DbSessionDep, token: SessionTokenDep = None) -> Actor:
    return load_actor(session, token=token)


CurrentCouple = Annotated[Couple, Depends(current_couple)]
CurrentActor = Annotated[Actor, Depends(current_actor)]
