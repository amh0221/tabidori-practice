# 설계: notes/intake.md
"""화면 문구용 한국어 도우미."""

# 숫자를 한국어로 읽을 때 받침이 있는 것: 0 영 · 1 일 · 3 삼 · 6 육 · 7 칠 · 8 팔
_DIGIT_HAS_FINAL = {"0", "1", "3", "6", "7", "8"}


def _has_final(word: str) -> bool | None:
    """마지막 글자에 받침이 있나. 한글 · 숫자가 아니면 None(판단 못 함)."""
    for ch in reversed(word.strip()):
        if "가" <= ch <= "힣":
            return (ord(ch) - ord("가")) % 28 != 0
        if ch.isdigit():
            return ch in _DIGIT_HAS_FINAL
        if ch.isalpha():
            return None
        # 따옴표 · 괄호 · 마침표는 건너뛰고 그 앞 글자로 판단한다
    return None


def josa(word: str, with_final: str, without_final: str) -> str:
    """받침에 맞는 조사. josa("도쿄", "은", "는") → "는". 판단 못 하면 "은(는)"."""
    final = _has_final(word)
    if final is None:
        return f"{with_final}({without_final})"
    return with_final if final else without_final
