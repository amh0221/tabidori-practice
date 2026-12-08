"""테스트용 데이터 만들기."""

import datetime as dt
from typing import Any

from sqlalchemy.orm import Session

from app.domains.spots.models import CuratedHours, CuratedSpot, PlaceLabel


def curated_spot(
    db: Session,
    area_id: int,
    place_id: str,
    name_ko: str,
    *,
    lat: float = 35.0,
    lng: float = 135.78,
    hours: list[tuple[str, str, list[int], str, str]] | None = None,
    category_code: str = "sight",
    **extra: Any,
) -> CuratedSpot:
    spot = CuratedSpot(
        place_id=place_id,
        name_ko=name_ko,
        name_ja=name_ko,
        category_code=category_code,
        area_id=area_id,
        official_url="https://example.com",
        latitude=lat,
        longitude=lng,
        **extra,
    )
    db.add(spot)
    db.flush()
    for start_md, end_md, dows, open_t, close_t in hours or []:
        db.add(
            CuratedHours(
                spot_id=spot.spot_id,
                start_md=start_md,
                end_md=end_md,
                dows=dows,
                open_time=dt.time.fromisoformat(open_t),
                close_time=dt.time.fromisoformat(close_t),
            )
        )
    db.commit()
    return spot


def place_label(db: Session, place_id: str, name_ko: str) -> None:
    db.add(PlaceLabel(place_id=place_id, name_ko=name_ko, name_ja=name_ko))
    db.commit()


def login(db: Session, client, *, role: str = "user", sub: str = "g-1") -> None:
    """그 사용자로 로그인한 쿠키를 client 에 심는다(Google 을 거치지 않음)."""
    from app.core.login_session import COOKIE
    from app.core.signing import sign
    from app.domains.me.models import User

    user = User(google_sub=sub, email=f"{sub}@example.com", role=role)
    db.add(user)
    db.commit()
    client.cookies.set(COOKIE, sign(str(user.user_id), "login"))
