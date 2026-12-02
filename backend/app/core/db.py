"""DB 연결. 요청 하나마다 세션 하나를 열고, 요청이 끝나면 닫는다."""  # [남김]

from collections.abc import Iterator  # yield 로 값을 하나씩 내주는 함수의 타입
from functools import lru_cache  # 함수 결과를 한 번 만들어 두고 재사용

from sqlalchemy import Engine, create_engine  # Engine = DB 와 연결을 관리하는 것
from sqlalchemy.orm import DeclarativeBase, Session  # Session = DB 와 주고받는 작업 단위

from app.core.config import settings  # .env 의 DATABASE_URL 을 읽어 둔 설정


class Base(DeclarativeBase):  # 모든 표 모델의 부모. 4단계에서 표를 만들 때 이걸 상속
    pass

@lru_cache # 엔진은 서버 전체에서 하나만 만들어 같이 사용
def get_engine() -> Engine:
    # 처음 쓸 때 만든다 - DB 주소가 없는 CI 에서도 app을 import할 수 있게  # [남김]
    return create_engine(settings.database_url, pool_pre_ping=True)   # pool_pre_ping: 끊긴 연결을 쓰기 전에 확인


def get_db() -> Iterator[Session]:  # 라우터가 Depends(get_db) 로 받아 쓸 함수
    with Session(get_engine(), expire_on_commit=False) as db:  # 세션 열기 (with 끝나면 자동으로 닫힘)
        yield db  # 요청을 처리하는 동안 이 세션을 빌려줌
