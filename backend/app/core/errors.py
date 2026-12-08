"""서비스가 던지는 오류.

서비스는 HTTP 를 모르므로 이 예외를 던지고, main.py 가 상태 코드로 바꾼다.
"""


class AppError(Exception):
    status_code = 400

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class BadRequest(AppError):
    status_code = 400


class Unauthorized(AppError):
    status_code = 401


class Forbidden(AppError):
    status_code = 403


class NotFound(AppError):
    status_code = 404


class Conflict(AppError):
    status_code = 409


class TooManyRequests(AppError):
    status_code = 429


class Unavailable(AppError):
    status_code = 503
