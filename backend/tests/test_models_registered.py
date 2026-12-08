"""앱만 켜도 표 모델이 전부 등록된다.

DB 테스트는 같은 프로세스에서 마이그레이션(env.py → app.models)을 돌려 모델이 저절로 다 불린다.
그래서 앱에서 users 모델이 빠져 일정 만들기가 500 이 나도 테스트는 통과했다(12/08).
새 프로세스로 본다.
"""

import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]

SCRIPT = """
import app.main
from sqlalchemy.orm import configure_mappers
from app.core.db import Base
configure_mappers()
for t in Base.metadata.sorted_tables:  # 외래키가 가리키는 표를 못 찾으면 여기서 터진다
    pass
print(sorted(Base.metadata.tables))
"""


def test_앱만_불러도_외래키가_가리키는_표를_모두_안다():
    res = subprocess.run(
        [sys.executable, "-c", SCRIPT], cwd=BACKEND, capture_output=True, text=True, check=False
    )
    assert res.returncode == 0, res.stderr
    assert "'users'" in res.stdout
