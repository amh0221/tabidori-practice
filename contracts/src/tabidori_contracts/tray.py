"""트레이(일정에 담은 스팟) 요청 · 응답."""

from uuid import UUID

from pydantic import BaseModel, Field

from tabidori_contracts.closure import ClosureCheck
from tabidori_contracts.common import TravelMode

MAX_SPOTS = 10
"""일정 하나에 담을 수 있는 스팟 수. 넘으면 400."""


class TrayItem(BaseModel):
    place_id: str = Field(description="Google 장소 ID. 큐레이션 스팟도 같은 ID")
    name: str = Field(description="한국어 이름. 큐레이션이면 큐레이션 표, 아니면 장소 이름 표에서")
    name_ja: str | None = Field(
        default=None, description="현지 표기(東福寺). 이름표가 없는 장소면 비어 있다"
    )
    is_curated: bool = Field(description="팀이 조사한 큐레이션 스팟인가")
    position: int = Field(ge=1, le=MAX_SPOTS, description="1부터 시작하는 순서")
    dwell_min: int | None = Field(
        default=None, description="사용자가 정한 체류시간(분). 비면 큐레이션 값 → 60분"
    )
    mode_to_next: TravelMode | None = Field(
        default=None,
        description=(
            "다음 스팟까지 직접 고른 이동수단. "
            "비면 서버의 기본 규칙(15분 이하 도보 → 가장 빠른 수단)"
        ),
    )
    closure: ClosureCheck | None = Field(default=None, description="날짜가 없으면 비어 있다")


class TrayResponse(BaseModel):
    """트레이를 바꾸는 API 는 모두 바뀐 뒤의 트레이 전체를 돌려준다.
    화면은 이걸로 통째로 다시 그린다."""

    plan_id: UUID
    tray_version: int = Field(description="편집할 때마다 +1. 순서 바꾸기 요청에 그대로 돌려보낸다")
    items: list[TrayItem]


class AddSpotRequest(BaseModel):
    place_id: str = Field(min_length=1, description="담을 장소의 Google 장소 ID")
    dwell_min: int | None = Field(
        default=None, ge=10, le=600, description="처음부터 정할 체류시간(분). 보통 비워 둔다"
    )


class ReorderRequest(BaseModel):
    place_ids: list[str] = Field(
        min_length=1,
        max_length=MAX_SPOTS,
        description="새 순서의 트레이 전체. 빠지거나 더한 장소가 있으면 400",
    )
    tray_version: int = Field(
        description=(
            "화면이 들고 있던 버전. 그 사이 다른 탭 · 채팅이 트레이를 바꿨으면 409 "
            "— 옛 화면 순서로 덮어쓰지 않게"
        )
    )


class UpdateTrayItemRequest(BaseModel):
    """보낸 칸만 바꾼다. 칸을 null 로 보내면 직접 정한 값을 지우고 기본 규칙으로 되돌린다."""

    dwell_min: int | None = Field(default=None, ge=10, le=600, description="체류시간(분)")
    mode_to_next: TravelMode | None = Field(default=None, description="다음 스팟까지 이동수단")
