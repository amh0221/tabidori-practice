import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_https_배포인데_비밀키가_비어_있으면_켜지지_않는다():
    with pytest.raises(ValidationError, match="SESSION_SECRET"):
        Settings(_env_file=None, cookie_secure=True, session_secret="")


def test_비밀키가_있거나_localhost_면_켜진다():
    assert Settings(_env_file=None, cookie_secure=True, session_secret="x" * 32).cookie_secure
    assert not Settings(_env_file=None, cookie_secure=False, session_secret="").cookie_secure
