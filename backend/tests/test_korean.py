import pytest

from app.core.korean import josa


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("도쿄", "는"),  # 일본 도시 이름은 대부분 받침이 없다
        ("삿포로", "는"),
        ("다음 주 일요일", "은"),
        ("2월 30일", "은"),
        ("3", "은"),  # 삼
        ("2", "는"),  # 이
        ("'교토'", "는"),  # 따옴표는 건너뛴다
        ("Tokyo", "은(는)"),  # 판단 못 하면 둘 다
        ("", "은(는)"),
    ],
)
def test_받침에_맞는_조사를_고른다(word, expected):
    assert josa(word, "은", "는") == expected


def test_다른_조사_쌍도_같은_규칙():
    assert josa("일요일", "이", "가") == "이"
    assert josa("버스", "을", "를") == "를"
