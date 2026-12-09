"""정리 작업: 오래된 비로그인 일정 · 기한 지난 임시 보관.

로그인하지 않고 만든 일정(owner_id 없음)은 마지막 활동 후 30일이 지나면 지운다.
트레이는 외래키(ON DELETE CASCADE)로 같이 지워진다.
로그인한 사람의 일정 · 확정된 일정은 지우지 않는다 — 확정은 로그인해야 할 수 있어 owner_id 가 있다.

TODO(배포): 에이전트 대화 스레드(스레드 ID = 일정 ID)는 여기서 지우지 않는다.
지금은 langgraph dev 메모리라 서버를 껐다 켜면 사라지지만,
Postgres 체크포인터로 바꾸면 지운 일정의 스레드도 같이 지워야 한다.
"""

import datetime as dt

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.domains.plans.models import Plan
from app.domains.verify.models import SessionCache

ANON_PLAN_DAYS = 30


def delete_old_anon_plans(db: Session, now: dt.datetime | None = None) -> int:
    """지운 일정 수를 돌려준다."""
    now = now or dt.datetime.now(dt.UTC)
    cutoff = now - dt.timedelta(days=ANON_PLAN_DAYS)
    # plans_anon_cleanup_idx(last_active_at, owner_id IS NULL) 를 타는 조건 그대로
    result = db.execute(delete(Plan).where(Plan.owner_id.is_(None), Plan.last_active_at < cutoff))
    db.commit()
    return result.rowcount or 0


def delete_expired_cache(db: Session, now: dt.datetime | None = None) -> int:
    """기한(30분)이 지난 임시 보관(session_cache: 검증 결과 · Places 상세)을 지운다.
    읽을 때도 기한을 보지만, 지우지 않으면 표에 계속 쌓인다. 지운 줄 수를 돌려준다."""
    now = now or dt.datetime.now(dt.UTC)
    result = db.execute(delete(SessionCache).where(SessionCache.expires_at <= now))
    db.commit()
    return result.rowcount or 0
