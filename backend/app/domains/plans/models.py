"""일정 표(plans). 칸 이름 · 제약은 DB 설계 (ERDCloud) 참고 """
import datetime as dt   # 칸 이름 data가 타입 data를 가리지 않게 모듈째 가져옴
import uuid   # UUID 타입
from typing import Any   # JSON칸 처럼 모양이 정해지지 않은 값

from sqlalchemy import (   # 칸 타입 · 제약
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Text,
    Time,
    Uuid,
    text,                   
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB   # PostgreSQL 전용 타입 (배열 · JSON)
from sqlalchemy.orm import Mapped, mapped_column   # 칸 하나를 정의하는 도구

from app.core.db import Base   # 3단계에서 만든 표의 부모

class Plan(Base):   # 클래스 하나 = 표 하나
    __tablename__ = "plans"  # DB의 표 이름
    __table_args__ = ( # 표 전체에 거는 규칙 (어기는 값은 DB가 저장을 거부)
        CheckConstraint( # 주인은 계정이나 익명 쿠키 중 하나는 꼭 있어야 함)
            "owner_id IS NOT NULL OR anon_session_id IS NOT NULL", name="ck_plans_has_owner"
        ),
        CheckConstraint( # 단계는 4단계 값만
            "status IN ('editing', 'vertiing', 'result', 'confirmed')", name="ck_plans_status"  
        ),
        CheckConstraint( # 이동수단은 1개 이상, walk · car · transit 안에서만 
            "cardinality(allowed_modes) >= 1 AND allowed_modes <@ ARRAY['walk', 'car', 'transit']",
            name="ck_plans_allowed_modes",
        ),
        CheckConstraint("loop_a_count BETWEEN 0 AND 30", name="ck_plans_loop_a_count"),  # 0~30회
    )
    
    plan_id: Mapped[uuid.UUID] = mapped_column( # 일정번호 = 채팅 스레드 ID (*필수)
        Uuid, primary_key=True, server_default=text("uuidv7()")  # 안 넣으면 DB가 만들어 줌
        
    ) 
    
    # 주인 · 필터 · 단계 칸 
    owner_id: Mapped[uuid.UUID | None] = mapped_column(  # 주인(계정), 로그인 전에는 비어 있음
        ForeignKey("users.user_id", ondelete="CASCADE")  # 계정을 지우면 일정도 같이 지움 
    )
    anon_session_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # 주인(익명 쿠키), 6단계에서 채움
    date: Mapped[dt.date | None] = mapped_column(Date)  # 여행 날짜
    start_time: Mapped[dt.time] = mapped_column(  # 첫 스팟 도착 시각 (기본값 09:00, 응답에는 항상 있음)
        Time, server_default=text("'09:00'")                                        
    )
    end_time: Mapped[dt.time | None] = mapped_column(Time)   # 마감 시각
    allowed_modes: Mapped[list[str]] = mapped_column(  # 이동수단 (기본값 walk · transit, 응답에는 항상 있음)
        ARRAY(Text), server_default=text("'{walk,transit}'")
    )
    filter_area_id: Mapped[int | None] = mapped_column(  # 도시 필터 = API의 area_id
        ForeignKey("areas.area_id", ondelete="SET NULL")  # 지역을 지우면 비움
    )
    status: Mapped[str] = mapped_column(Text, server_default=text("'editing'"))  # 단계 = API의 stage (기본값 editing)
    
    tray_version: Mapped[int] = mapped_column(Integer, server_default=text("0"))  # 트레이 버전 (기본값 0)
    undo_snapshot: Mapped[Any | None] = mapped_column(JSONB)   # 되돌리기 직전 트레이
    undo_turn: Mapped[int | None] = mapped_column(Integer)  # 되돌리기 대상 요청
    pending_confirm_at: Mapped[dt.datetime | None] = mapped_column(  # 확인 카드 대기 시작
        DateTime(timezone=True)    
    )
    loop_a_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))   # 트레이 버전 (기본값 0)
    replaces_plan_id: Mapped[uuid.UUID | None] = mapped_column(  # 이 초안이 대신할 확정본
        ForeignKey("plans.plan_id", ondelete="SET NULL"), unique=True   # 확정본 하나당 초안 하나
    )
    confirmed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))  # 확정 시각
    verified_tray_version: Mapped[int | None] = mapped_column(Integer)   # 검증한 트레이 버전
    verified_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))  # 검증 시각
    has_bottleneck: Mapped[bool | None] = mapped_column(Boolean)  # 병목 있음
    violations: Mapped[Any | None] = mapped_column(JSONB)  # 위반 요약 (배열)
    last_active_at: Mapped[dt.datetime] = mapped_column(  # 마지막 활동 (기본값 지금, 응답에는 항상 있음)
        DateTime(timezone=True), server_default=text("now()")
    )
    created_at: Mapped[dt.datetime] = mapped_column(  # 생성일 (기본값 지금, 응답에는 항상 있음)
        DateTime(timezone=True), server_default=text("now()")
    )
    