"""스팟 찾기. 큐레이션 표(curated_*)는 이 도메인만 읽고 쓴다."""

import datetime as dt
import uuid

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFound, Unavailable
from app.core.rate_limit import RateLimit
from app.domains.spots.clients import PlacesClient
from app.domains.spots.models import (
    AdmissionTicket,
    Area,
    CuratedHours,
    CuratedSpot,
    CuratedSpotTag,
    PlaceLabel,
    Tag,
)
from tabidori_contracts.spots import AdmissionTicket as TicketOut
from tabidori_contracts.spots import Category as CategoryOut
from tabidori_contracts.spots import (
    OpeningHours,
    Photo,
    PlaceSearchResult,
    SpotDetail,
    SpotSummary,
)
from tabidori_contracts.spots import Tag as TagOut

CATEGORIES = [
    CategoryOut(code="sight", name_ko="관광지"),
    CategoryOut(code="activity", name_ko="액티비티"),
    CategoryOut(code="shopping", name_ko="쇼핑"),
    CategoryOut(code="restaurant", name_ko="맛집"),
    CategoryOut(code="cafe", name_ko="카페"),
    CategoryOut(code="etc", name_ko="기타"),
]


def list_categories() -> list[CategoryOut]:
    # 6개 고정이라 DB 없이도 답한다(화면 첫 로딩이 DB 에 기대지 않게)
    return CATEGORIES


# ── 읽기 ──
def _tags_of(db: Session, spot_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[TagOut]]:
    out: dict[uuid.UUID, list[TagOut]] = {s: [] for s in spot_ids}
    if not spot_ids:
        return out
    rows = db.execute(
        select(CuratedSpotTag.spot_id, Tag)
        .join(Tag, Tag.tag_id == CuratedSpotTag.tag_id)
        .where(CuratedSpotTag.spot_id.in_(spot_ids))
        .order_by(Tag.sort_order, Tag.tag_id)
    ).all()
    for spot_id, tag in rows:
        out[spot_id].append(_tag_out(tag))
    return out


def _tag_out(t: Tag) -> TagOut:
    return TagOut(
        tag_id=t.tag_id, tag_group=t.tag_group, name_ko=t.name_ko, sort_order=t.sort_order
    )  # type: ignore[arg-type]


def _photo(s: CuratedSpot) -> Photo | None:
    if not s.photo_url:
        return None
    return Photo(
        url=s.photo_url,
        author=s.photo_author,
        license=s.photo_license,
        source_url=s.photo_source_url,
    )


def _summary(s: CuratedSpot, tags: list[TagOut]) -> SpotSummary:
    return SpotSummary(
        spot_id=s.spot_id,
        place_id=s.place_id,
        name_ko=s.name_ko,
        name_ja=s.name_ja,
        category=s.category_code,  # type: ignore[arg-type]
        area_id=s.area_id,
        tags=tags,
        description=s.description,
        photo=_photo(s),
        latitude=s.latitude,
        longitude=s.longitude,
        dwell_min=s.dwell_min,
    )


def list_spots(
    db: Session, area_id: int | None, category: str | None, tag_ids: list[int]
) -> list[SpotSummary]:
    q = select(CuratedSpot).order_by(CuratedSpot.name_ko)
    if area_id is not None:
        q = q.where(CuratedSpot.area_id == area_id)
    if category is not None:
        q = q.where(CuratedSpot.category_code == category)
    for tag_id in tag_ids:  # 여러 태그면 모두 가진 스팟만
        q = q.where(
            exists().where(
                CuratedSpotTag.spot_id == CuratedSpot.spot_id, CuratedSpotTag.tag_id == tag_id
            )
        )
    spots = db.scalars(q).all()
    tags = _tags_of(db, [s.spot_id for s in spots])
    return [_summary(s, tags[s.spot_id]) for s in spots]


def _hours(db: Session, spot_id: uuid.UUID) -> list[OpeningHours]:
    rows = db.scalars(
        select(CuratedHours).where(CuratedHours.spot_id == spot_id).order_by(CuratedHours.hours_id)
    ).all()
    return [
        OpeningHours(
            start_md=r.start_md,
            end_md=r.end_md,
            dows=list(r.dows),
            open_time=r.open_time,
            close_time=r.close_time,
        )
        for r in rows
    ]


def _tickets(db: Session, spot_id: uuid.UUID) -> list[TicketOut]:
    rows = db.scalars(
        select(AdmissionTicket)
        .where(AdmissionTicket.spot_id == spot_id)
        .order_by(AdmissionTicket.label)
    ).all()
    return [
        TicketOut(
            label=r.label,
            price_adult=r.price_adult,
            price_teen=r.price_teen,
            price_senior=r.price_senior,
            price_child=r.price_child,
            ticket_note=r.ticket_note,
        )
        for r in rows
    ]


def get_spot_detail(db: Session, place_id: str, date: dt.date | None) -> SpotDetail:
    s = db.scalar(select(CuratedSpot).where(CuratedSpot.place_id == place_id))
    if s is None:
        raise NotFound("큐레이션 스팟이 아니에요")
    base = _summary(s, _tags_of(db, [s.spot_id])[s.spot_id])
    return SpotDetail(
        **base.model_dump(),
        official_url=s.official_url,
        notice_url=s.notice_url,
        parking=s.parking,  # type: ignore[arg-type]
        reservation_required=s.reservation_required,
        fee_status=s.fee_status,  # type: ignore[arg-type]
        admission_note=s.admission_note,
        hours=_hours(db, s.spot_id),
        tickets=_tickets(db, s.spot_id),
        hours_checked_at=s.hours_checked_at,
        closure=None,  # 그날 배지는 임시휴무 확인(#45)에서 붙인다
    )


def list_tags(db: Session) -> list[TagOut]:
    return [_tag_out(t) for t in db.scalars(select(Tag).order_by(Tag.sort_order, Tag.tag_id))]


# ── 다른 도메인이 쓰는 함수 ──
def area_exists(db: Session, area_id: int) -> bool:
    return db.get(Area, area_id) is not None


def _area_center(db: Session, area_id: int) -> tuple[float, float] | None:
    # 지역 표에는 좌표가 없어서, 그 지역 큐레이션 스팟 좌표의 평균을 중심으로 쓴다
    lat, lng = db.execute(
        select(func.avg(CuratedSpot.latitude), func.avg(CuratedSpot.longitude)).where(
            CuratedSpot.area_id == area_id, CuratedSpot.latitude.is_not(None)
        )
    ).one()
    return None if lat is None else (float(lat), float(lng))


def search_places(
    db: Session,
    client: PlacesClient,
    limit: RateLimit,
    who: str,
    query: str,
    area_id: int | None,
) -> list[PlaceSearchResult]:
    if not client.enabled:
        raise Unavailable("장소 검색 키(GOOGLE_MAPS_SERVER_KEY)가 없어 검색할 수 없어요")
    limit.hit(who)
    near = _area_center(db, area_id) if area_id is not None else None
    found = client.search(query, near)
    curated = set(
        db.scalars(
            select(CuratedSpot.place_id).where(
                CuratedSpot.place_id.in_([f.place_id for f in found])
            )
        )
    )
    return [
        PlaceSearchResult(
            place_id=f.place_id,
            name=f.name,
            address=f.address,
            latitude=f.latitude,
            longitude=f.longitude,
            is_curated=f.place_id in curated,
        )
        for f in found
    ]


def names_of(db: Session, place_ids: list[str]) -> dict[str, tuple[str, bool]]:
    """장소 ID → (한국어 이름, 큐레이션인가). 큐레이션 → 이름표 → 장소 ID 순으로 찾는다."""
    out: dict[str, tuple[str, bool]] = {}
    if not place_ids:
        return out
    for pid, name in db.execute(
        select(CuratedSpot.place_id, CuratedSpot.name_ko).where(CuratedSpot.place_id.in_(place_ids))
    ):
        out[pid] = (name, True)
    rest = [p for p in place_ids if p not in out]
    if rest:
        for pid, name in db.execute(
            select(PlaceLabel.place_id, PlaceLabel.name_ko).where(PlaceLabel.place_id.in_(rest))
        ):
            out[pid] = (name, False)
    for p in place_ids:
        out.setdefault(p, (p, False))
    return out
