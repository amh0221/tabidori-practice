"""spec constraints

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-04 11:23:09.798273

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# 명세(DB 설계 SQL)에만 있던 제약 · 외래키 동작 · 인덱스를 맞춘다.
# CHECK 제약은 autogenerate 가 찾지 못해서 손으로 적었다
MD = r"'^(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$'"  # 기간 날짜 MM-DD
CHECKS = [
    ("ck_plans_confirmed_pair", "plans", "(status = 'confirmed') = (confirmed_at IS NOT NULL)"),
    ("ck_plans_replaces_not_self", "plans", "replaces_plan_id <> plan_id"),
    (
        "ck_plans_verify_together",
        "plans",
        "(verified_at IS NULL) = (verified_tray_version IS NULL)"
        " AND (verified_at IS NULL) = (has_bottleneck IS NULL)"
        " AND (verified_at IS NULL) = (violations IS NULL)",
    ),
    (
        "ck_plans_result_needs_verify",
        "plans",
        "status NOT IN ('result', 'confirmed') OR verified_at IS NOT NULL",
    ),
    (
        "ck_plans_violations_array",
        "plans",
        "violations IS NULL OR jsonb_typeof(violations) = 'array'",
    ),
    ("ck_curated_spots_latlng", "curated_spots", "(latitude IS NULL) = (longitude IS NULL)"),
    (
        "ck_curated_hours_dows_range",
        "curated_hours",
        "dows <@ ARRAY[0, 1, 2, 3, 4, 5, 6]::smallint[]",
    ),
    (
        "ck_curated_hours_start_md",
        "curated_hours",
        "start_md ~ " + MD,
    ),
    (
        "ck_curated_hours_end_md",
        "curated_hours",
        "end_md ~ " + MD,
    ),
    ("ck_admission_tickets_price_adult", "admission_tickets", "price_adult >= 0"),
    ("ck_admission_tickets_price_teen", "admission_tickets", "price_teen >= 0"),
    ("ck_admission_tickets_price_senior", "admission_tickets", "price_senior >= 0"),
    ("ck_admission_tickets_price_child", "admission_tickets", "price_child >= 0"),
]
FK = "fk_curated_spot_tags_tag_id_tags"


def upgrade() -> None:
    # 예전 코드가 넣었을 수 있는 JSON null 을 SQL NULL 로 (검증 칸 짝 제약 전에)
    op.execute("UPDATE plans SET violations = NULL WHERE violations = 'null'::jsonb")
    for name, table, condition in CHECKS:
        op.create_check_constraint(name, table, condition)

    # 쓰이는 태그는 못 지우게 (CASCADE → 기본 동작)
    op.drop_constraint(FK, "curated_spot_tags", type_="foreignkey")
    op.create_foreign_key(FK, "curated_spot_tags", "tags", ["tag_id"], ["tag_id"])

    op.create_index("admission_tickets_spot_idx", "admission_tickets", ["spot_id"])
    op.create_index("curated_hours_spot_idx", "curated_hours", ["spot_id"])
    op.create_index("curated_spot_tags_tag_idx", "curated_spot_tags", ["tag_id"])
    op.create_index(
        "plans_anon_cleanup_idx",
        "plans",
        ["last_active_at"],
        postgresql_where=sa.text("owner_id IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("plans_anon_cleanup_idx", table_name="plans")
    op.drop_index("curated_spot_tags_tag_idx", table_name="curated_spot_tags")
    op.drop_index("curated_hours_spot_idx", table_name="curated_hours")
    op.drop_index("admission_tickets_spot_idx", table_name="admission_tickets")

    op.drop_constraint(FK, "curated_spot_tags", type_="foreignkey")
    op.create_foreign_key(
        FK, "curated_spot_tags", "tags", ["tag_id"], ["tag_id"], ondelete="CASCADE"
    )

    for name, table, _ in reversed(CHECKS):
        op.drop_constraint(name, table, type_="check")
