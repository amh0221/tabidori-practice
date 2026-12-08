"""계정. 다른 도메인은 users 표를 직접 읽지 않고 이 함수들을 쓴다."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.me.models import User
from tabidori_contracts.users import MeResponse
from tabidori_contracts.users import User as UserOut


def get_user(db: Session, user_id: uuid.UUID | None) -> User | None:
    return db.get(User, user_id) if user_id else None


def upsert_google_user(db: Session, google_sub: str, email: str) -> User:
    # 이메일은 바뀔 수 있어 Google 계정 식별자로 찾는다
    user = db.scalar(select(User).where(User.google_sub == google_sub))
    if user is None:
        user = User(google_sub=google_sub, email=email)
        db.add(user)
    else:
        user.email = email
    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user: User) -> None:
    # 일정 · 트레이는 FK(삭제 시 함께 삭제)로 같이 지워진다
    db.delete(user)
    db.commit()


def me_response(user: User | None) -> MeResponse:
    if user is None:
        return MeResponse(logged_in=False)
    return MeResponse(
        logged_in=True,
        user=UserOut(user_id=user.user_id, email=user.email, role=user.role),  # type: ignore[arg-type]
    )
