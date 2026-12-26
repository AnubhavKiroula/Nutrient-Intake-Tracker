"""Database engine and per-request sessions."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

CONNECT_TIMEOUT_SECONDS = 5


def create_db_engine(database_url: str) -> Engine:
    """Create the engine. No connection is opened until the first query."""
    return create_engine(
        database_url,
        # Check a pooled connection before using it, so one the server closed
        # (restart, idle timeout) is replaced instead of failing a request.
        pool_pre_ping=True,
        # Fail quickly when the database host is unreachable rather than hanging.
        connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS},
    )


def get_db(request: Request) -> Iterator[Session]:
    """Yield a session for one request and close it afterwards."""
    session_factory: sessionmaker[Session] = request.app.state.session_factory
    with session_factory() as session:
        yield session


DbSession = Annotated[Session, Depends(get_db)]
