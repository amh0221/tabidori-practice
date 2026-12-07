"""areas tags seed

지역 착지 좌표 칸을 만들고 지역 2개 · 태그 18개를 넣는다. 공식 URL 은 선택 칸으로.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# 착지 중심 좌표 (이슈 #58)
AREAS = [
    {"name_ko": "오사카", "latitude": 34.6873, "longitude": 135.5259},
    {"name_ko": "교토", "latitude": 35.0035, "longitude": 135.768},
]
# 스팟 등록 폼(tabidori-spot-form)의 태그 18개
TAGS = {
    "scenery": ["야경", "전망좋음", "포토스팟", "인스타감성", "한적함"],
    "season": ["벚꽃", "단풍", "일루미네이션", "눈경치", "불꽃놀이"],
    "facility": ["실내", "와이파이", "24시간", "휠체어 이용가능"],
    "audience": ["아이동반 가능", "커플추천", "혼자여행 추천", "단체여행 가능"],
}


def upgrade() -> None:
    op.add_column("areas", sa.Column("latitude", sa.Double(), nullable=True))
    op.add_column("areas", sa.Column("longitude", sa.Double(), nullable=True))
    # 이미 같은 이름의 지역이 있으면 좌표만 채운다
    for a in AREAS:
        op.execute(
            sa.text(
                "INSERT INTO areas (name_ko, latitude, longitude)"
                " VALUES (:name_ko, :latitude, :longitude)"
                " ON CONFLICT (name_ko) DO UPDATE"
                " SET latitude = EXCLUDED.latitude, longitude = EXCLUDED.longitude"
            ).bindparams(**a)
        )
    op.alter_column("areas", "latitude", nullable=False)
    op.alter_column("areas", "longitude", nullable=False)
    op.create_check_constraint("ck_areas_latitude", "areas", "latitude BETWEEN -90 AND 90")
    op.create_check_constraint("ck_areas_longitude", "areas", "longitude BETWEEN -180 AND 180")

    for group, names in TAGS.items():
        for name in names:
            op.execute(
                sa.text(
                    "INSERT INTO tags (tag_group, name_ko) VALUES (:g, :n)"
                    " ON CONFLICT (name_ko) DO NOTHING"
                ).bindparams(g=group, n=name)
            )

    op.alter_column("curated_spots", "official_url", nullable=True)


def downgrade() -> None:
    # 되돌릴 때 공식 URL 이 빈 스팟이 있으면 실패한다 — 먼저 채워야 한다
    op.alter_column("curated_spots", "official_url", nullable=False)
    # 태그 · 지역 행은 지우지 않는다(이미 스팟이 쓰고 있을 수 있어서). 좌표 칸만 뺀다
    op.drop_constraint("ck_areas_longitude", "areas", type_="check")
    op.drop_constraint("ck_areas_latitude", "areas", type_="check")
    op.drop_column("areas", "longitude")
    op.drop_column("areas", "latitude")
