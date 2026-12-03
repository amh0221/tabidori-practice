"""DB 연결. 요청 하나마다 세션 하나를 열고, 요청이 끝나면 닫는다."""

from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from app.core.config import settings


class Base(DeclarativeBase):
    # 제약 이름을 고정해야 마이그레이션이 PC 마다 같은 이름을 만든다
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


@lru_cache
def get_engine() -> Engine:
    # 처음 쓸 때 만든다 — DB 주소가 없는 CI 단계에서도 app 을 import 할 수 있게
    return create_engine(settings.database_url, pool_pre_ping=True)


def get_db() -> Iterator[Session]:
    with Session(get_engine(), expire_on_commit=False) as db:
        yield db


DbSession = Annotated[Session, Depends(get_db)]
"""라우터 · 의존성 인자에 `db: DbSession` 으로 쓴다."""
