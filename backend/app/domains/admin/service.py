"""관리자 화면이 쓰는 함수. 큐레이션 표를 바꾸는 건 여기서만 한다."""

import datetime as dt
import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import BadRequest, Conflict, NotFound
from app.domains.plans.models import Plan
from app.domains.spots import service as spots_service
from app.domains.spots.models import (
    AdmissionTicket,
    Area,
    CuratedHours,
    CuratedSpot,
    CuratedSpotTag,
    PlaceLabel,
    Tag,
)
from app.domains.tray.models import TrayItemRow
from tabidori_contracts.admin import (
    AdminSpot,
    AdminSpotListItem,
    AreaWriteRequest,
    PlaceLabelUpdateRequest,
    SpotStat,
    SpotWriteRequest,
    TagWriteRequest,
)
from tabidori_contracts.admin import (
    PlaceLabel as PlaceLabelOut,
)
from tabidori_contracts.areas import Area as AreaOut
from tabidori_contracts.spots import AdmissionTicket as TicketOut
from tabidori_contracts.spots import OpeningHours, Photo
from tabidori_contracts.spots import Tag as TagOut

HOURS_STALE_DAYS = 365  # 영업시간을 확인한 지 1년이 지나면 다시 확인하라고 표시한다


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def _commit(db: Session, conflict: str) -> None:
    """UNIQUE · 외래키에 걸리면 409 로 알린다(DB 가 마지막으로 막는다)."""
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        raise Conflict(conflict) from e


# ── 큐레이션 스팟 ──
def list_spots(db: Session, today: dt.date) -> list[AdminSpotListItem]:
    rows = db.scalars(select(CuratedSpot).order_by(CuratedSpot.area_id, CuratedSpot.name_ko))
    stale_before = today - dt.timedelta(days=HOURS_STALE_DAYS)
    return [
        AdminSpotListItem(
            spot_id=s.spot_id,
            place_id=s.place_id,
            name_ko=s.name_ko,
            category=s.category_code,  # type: ignore[arg-type]
            area_id=s.area_id,
            hours_checked_at=s.hours_checked_at,
            hours_stale=s.hours_checked_at is None or s.hours_checked_at < stale_before,
        )
        for s in rows
    ]


def _spot(db: Session, spot_id: uuid.UUID) -> CuratedSpot:
    spot = db.get(CuratedSpot, spot_id)
    if spot is None:
        raise NotFound("없는 스팟이에요")
    return spot


def get_spot(db: Session, spot_id: uuid.UUID) -> AdminSpot:
    s = _spot(db, spot_id)
    tag_ids = db.scalars(
        select(CuratedSpotTag.tag_id).where(CuratedSpotTag.spot_id == s.spot_id)
    ).all()
    hours = db.scalars(
        select(CuratedHours)
        .where(CuratedHours.spot_id == s.spot_id)
        .order_by(CuratedHours.hours_id)
    )
    tickets = db.scalars(
        select(AdmissionTicket)
        .where(AdmissionTicket.spot_id == s.spot_id)
        .order_by(AdmissionTicket.ticket_id)
    )
    photo = (
        Photo(
            url=s.photo_url,
            author=s.photo_author,
            license=s.photo_license,
            source_url=s.photo_source_url,
        )
        if s.photo_url
        else None
    )
    return AdminSpot(
        spot_id=s.spot_id,
        updated_at=s.updated_at,
        place_id=s.place_id,
        name_ko=s.name_ko,
        name_ja=s.name_ja,
        category=s.category_code,  # type: ignore[arg-type]
        area_id=s.area_id,
        tag_ids=sorted(tag_ids),
        description=s.description,
        photo=photo,
        latitude=s.latitude,
        longitude=s.longitude,
        dwell_min=s.dwell_min,
        official_url=s.official_url,
        notice_url=s.notice_url,
        parking=s.parking,  # type: ignore[arg-type]
        reservation_required=s.reservation_required,
        fee_status=s.fee_status,  # type: ignore[arg-type]
        admission_note=s.admission_note,
        hours=[
            OpeningHours(
                start_md=h.start_md,
                end_md=h.end_md,
                dows=list(h.dows),
                open_time=h.open_time,
                close_time=h.close_time,
            )
            for h in hours
        ],
        tickets=[
            TicketOut(
                label=t.label,
                price_adult=t.price_adult,
                price_teen=t.price_teen,
                price_senior=t.price_senior,
                price_child=t.price_child,
                ticket_note=t.ticket_note,
            )
            for t in tickets
        ],
        hours_checked_at=s.hours_checked_at,
    )


def _check_refs(db: Session, body: SpotWriteRequest) -> None:
    if not spots_service.area_exists(db, body.area_id):
        raise BadRequest("없는 여행 지역이에요")
    if (body.latitude is None) != (body.longitude is None):
        raise BadRequest("좌표는 위도 · 경도를 함께 넣어 주세요")
    known = set(db.scalars(select(Tag.tag_id).where(Tag.tag_id.in_(body.tag_ids))))
    if missing := set(body.tag_ids) - known:
        raise BadRequest(f"없는 태그예요: {sorted(missing)}")


def _write(db: Session, spot: CuratedSpot, body: SpotWriteRequest) -> None:
    """기본 칸을 채우고 태그 · 영업시간 · 입장권은 통째로 바꾼다(한 트랜잭션)."""
    spot.place_id = body.place_id
    spot.name_ko = body.name_ko
    spot.name_ja = body.name_ja
    spot.category_code = body.category
    spot.area_id = body.area_id
    spot.description = body.description
    spot.latitude = body.latitude
    spot.longitude = body.longitude
    spot.dwell_min = body.dwell_min
    spot.official_url = body.official_url
    spot.notice_url = body.notice_url
    spot.parking = body.parking
    spot.reservation_required = body.reservation_required
    spot.fee_status = body.fee_status
    spot.admission_note = body.admission_note
    spot.photo_url = body.photo.url if body.photo else None
    spot.photo_author = body.photo.author if body.photo else None
    spot.photo_license = body.photo.license if body.photo else None
    spot.photo_source_url = body.photo.source_url if body.photo else None
    spot.hours_checked_at = body.hours_checked_at
    spot.updated_at = _now()
    db.flush()
    for table in (CuratedSpotTag, CuratedHours, AdmissionTicket):
        db.execute(delete(table).where(table.spot_id == spot.spot_id))
    db.add_all(CuratedSpotTag(spot_id=spot.spot_id, tag_id=t) for t in set(body.tag_ids))
    db.add_all(
        CuratedHours(spot_id=spot.spot_id, **h.model_dump(exclude={"dows"}), dows=h.dows)
        for h in body.hours
    )
    db.add_all(AdmissionTicket(spot_id=spot.spot_id, **t.model_dump()) for t in body.tickets)


def create_spot(db: Session, body: SpotWriteRequest) -> AdminSpot:
    _check_refs(db, body)
    spot = CuratedSpot()
    db.add(spot)
    _write_safely(db, spot, body)
    return get_spot(db, spot.spot_id)


def update_spot(db: Session, spot_id: uuid.UUID, body: SpotWriteRequest) -> AdminSpot:
    spot = _spot(db, spot_id)
    _check_refs(db, body)
    old = (spot.place_id, spot.name_ko, spot.name_ja)
    _write_safely(db, spot, body)
    if old[0] != body.place_id:
        # 옛 place_id 로 담긴 트레이 항목은 그대로 남는다 — 이름만이라도 보이게 이름표를 남긴다
        spots_service.remember_labels(db, [old])
    return get_spot(db, spot_id)


def _write_safely(db: Session, spot: CuratedSpot, body: SpotWriteRequest) -> None:
    try:
        _write(db, spot, body)
    except IntegrityError as e:  # flush 때 place_id 가 겹침
        db.rollback()
        raise Conflict("이미 등록된 장소예요(place_id)") from e
    _commit(db, "이미 등록된 장소예요(place_id)")


def delete_spot(db: Session, spot_id: uuid.UUID) -> None:
    """태그 연결 · 영업시간 · 입장권은 외래키(CASCADE)로 함께 지워진다.
    트레이에 담긴 같은 장소는 남는다(큐레이션 밖 장소가 될 뿐).
    큐레이션 스팟은 장소 이름표가 없으니, 지우기 전에 이름표를 남겨 트레이에 place_id 원문이
    보이지 않게 한다(이미 있는 이름표는 덮지 않음)."""
    spot = _spot(db, spot_id)
    spots_service.remember_labels(db, [(spot.place_id, spot.name_ko, spot.name_ja)])
    db.delete(spot)
    db.commit()


# ── 태그 ──
def _tag(db: Session, tag_id: int) -> Tag:
    tag = db.get(Tag, tag_id)
    if tag is None:
        raise NotFound("없는 태그예요")
    return tag


def _tag_out(t: Tag) -> TagOut:
    return TagOut(
        tag_id=t.tag_id,
        tag_group=t.tag_group,  # type: ignore[arg-type]
        name_ko=t.name_ko,
        sort_order=t.sort_order,
    )


def create_tag(db: Session, body: TagWriteRequest) -> TagOut:
    tag = Tag(**body.model_dump())
    db.add(tag)
    _commit(db, "같은 이름의 태그가 있어요")
    return _tag_out(tag)


def update_tag(db: Session, tag_id: int, body: TagWriteRequest) -> TagOut:
    tag = _tag(db, tag_id)
    for key, value in body.model_dump().items():
        setattr(tag, key, value)
    _commit(db, "같은 이름의 태그가 있어요")
    return _tag_out(tag)


def delete_tag(db: Session, tag_id: int) -> None:
    """스팟에 붙어 있는 태그는 지우지 않는다(DB 가 RESTRICT 로 막음) — 조용히 빠지지 않게."""
    db.delete(_tag(db, tag_id))
    _commit(db, "스팟에 붙어 있는 태그예요 — 스팟에서 먼저 떼 주세요")


# ── 여행 지역 ──
def _area(db: Session, area_id: int) -> Area:
    area = db.get(Area, area_id)
    if area is None:
        raise NotFound("없는 여행 지역이에요")
    return area


def _area_out(a: Area) -> AreaOut:
    return AreaOut(area_id=a.area_id, name=a.name_ko, lat=a.latitude, lng=a.longitude)


def create_area(db: Session, body: AreaWriteRequest) -> AreaOut:
    area = Area(**body.model_dump())
    db.add(area)
    _commit(db, "같은 이름의 지역이 있어요")
    return _area_out(area)


def update_area(db: Session, area_id: int, body: AreaWriteRequest) -> AreaOut:
    area = _area(db, area_id)
    for key, value in body.model_dump().items():
        setattr(area, key, value)
    _commit(db, "같은 이름의 지역이 있어요")
    return _area_out(area)


def delete_area(db: Session, area_id: int) -> None:
    """그 지역에 스팟이 남아 있으면 409. 일정의 도시 필터는 비워진다(SET NULL)."""
    area = _area(db, area_id)
    if db.scalar(select(func.count()).where(CuratedSpot.area_id == area_id)):
        raise Conflict("이 지역에 스팟이 남아 있어요 — 스팟을 먼저 옮기거나 지워 주세요")
    db.delete(area)
    _commit(db, "이 지역을 쓰는 데이터가 남아 있어요")


# ── 장소 이름표 ──
def _label_out(r: PlaceLabel) -> PlaceLabelOut:
    return PlaceLabelOut(
        place_id=r.place_id,
        name_ko=r.name_ko,
        name_ja=r.name_ja,
        source=r.source,  # type: ignore[arg-type]
        updated_at=r.updated_at,
    )


def list_place_labels(db: Session) -> list[PlaceLabelOut]:
    rows = db.scalars(select(PlaceLabel).order_by(PlaceLabel.updated_at.desc()))
    return [_label_out(r) for r in rows]


def update_place_label(db: Session, place_id: str, body: PlaceLabelUpdateRequest) -> PlaceLabelOut:
    """관리자가 고친 이름은 source=admin 이 되어 채팅이 다시 덮지 않는다."""
    row = db.get(PlaceLabel, place_id)
    if row is None:
        raise NotFound("이름표가 없는 장소예요")
    row.name_ko = body.name_ko
    if body.name_ja is not None:
        row.name_ja = body.name_ja
    row.source = "admin"
    row.updated_at = _now()
    db.commit()
    return _label_out(row)


# ── 장소 이용 집계 ──
def spot_stats(
    db: Session, today: dt.date, days: int | None, curated: bool | None, limit: int = 50
) -> list[SpotStat]:
    """장소를 담은 일정 수(많은 순). days 를 주면 최근 그만큼 만든 일정만 센다.
    curated=false 면 큐레이션 밖 장소만 — 큐레이션 추가 후보 찾기."""
    count = func.count(func.distinct(TrayItemRow.plan_id)).label("n")
    q = select(TrayItemRow.place_id, count).join(Plan, Plan.plan_id == TrayItemRow.plan_id)
    if days is not None:
        since = dt.datetime.combine(today - dt.timedelta(days=days), dt.time(), dt.UTC)
        q = q.where(Plan.created_at >= since)
    curated_ids = select(CuratedSpot.place_id)
    if curated is True:
        q = q.where(TrayItemRow.place_id.in_(curated_ids))
    elif curated is False:
        q = q.where(TrayItemRow.place_id.not_in(curated_ids))
    q = q.group_by(TrayItemRow.place_id).order_by(count.desc(), TrayItemRow.place_id).limit(limit)
    rows = db.execute(q).all()
    names = spots_service.names_of(db, [r.place_id for r in rows])
    return [
        SpotStat(
            place_id=r.place_id,
            name=names[r.place_id].ko,
            is_curated=names[r.place_id].curated,
            tray_count=r.n,
        )
        for r in rows
    ]
