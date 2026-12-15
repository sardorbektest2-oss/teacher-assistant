"""Lokal dashboard himoyasi (auth yöq): Host tekşiruvi va faqat JSON yozuvlar."""

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.core.config import LOOPBACK_HOSTS

WRITE_METHODS = frozenset({"POST", "PUT", "PATCH"})


async def _json_only_writes(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    # Boşqa sayt brauzer orqali form yuborsa (CSRF), content-type JSON bölmaydi — rad etiladi
    if request.method in WRITE_METHODS and request.url.path.startswith("/api/"):
        content_type = request.headers.get("content-type", "")
        if not content_type.startswith("application/json"):
            return JSONResponse(
                {"detail": "Faqat application/json qabul qilinadi."},
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            )
    return await call_next(request)


def install_local_guards(app: FastAPI) -> None:
    """Auth örnini bosuvçi çoralarni qöşadi.

    DNS rebinding'ga qarşi faqat loopback Host header qabul qilinadi.
    """
    app.middleware("http")(_json_only_writes)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=sorted(LOOPBACK_HOSTS))
