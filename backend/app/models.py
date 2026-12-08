"""모든 표 모델을 한곳에서 불러온다. Alembic 과 테스트가 표 전체를 알아야 해서 쓴다."""

from app.core.db import Base
from app.domains.closure import models as closure_models
from app.domains.me import models as me_models
from app.domains.plans import models as plans_models
from app.domains.spots import models as spots_models
from app.domains.tray import models as tray_models
from app.domains.verify import models as verify_models

__all__ = [
    "Base",
    "closure_models",
    "me_models",
    "plans_models",
    "spots_models",
    "tray_models",
    "verify_models",
]
