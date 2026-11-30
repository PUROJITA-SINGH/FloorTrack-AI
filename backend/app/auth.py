"""Prototype-level shared token for requests that change data.

Every caller uses the same token. It identifies nobody, never expires and
travels in clear text over HTTP, so this is not production authentication.
Reading needs no token.
"""

import hmac
from typing import Any

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app import config

# Every other method needs the token, so a new write route is covered too.
READ_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
SECURITY_SCHEME = "sharedToken"


def token_matches(authorization: str | None) -> bool:
    scheme, _, supplied = (authorization or "").partition(" ")
    if not config.API_TOKEN or scheme.lower() != "bearer":
        return False
    return hmac.compare_digest(
        supplied.encode("latin-1"), config.API_TOKEN.encode("latin-1")
    )


class WriteTokenMiddleware:
    """Refuses a write before its body is read."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope["method"] not in READ_METHODS
            and not token_matches(Headers(scope=scope).get("authorization"))
        ):
            detail = (
                "Missing or wrong access token"
                if config.API_TOKEN
                else "The server has no access token configured, "
                "so it accepts no changes"
            )
            response = JSONResponse(
                {"detail": detail},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


def document_write_token(schema: dict[str, Any]) -> dict[str, Any]:
    """Show in the OpenAPI document which operations need the token."""
    schemes = schema.setdefault("components", {}).setdefault("securitySchemes", {})
    schemes[SECURITY_SCHEME] = {
        "type": "http",
        "scheme": "bearer",
        "description": (
            "Prototype-level shared token (FLOORTRACK_API_TOKEN). "
            "Not production authentication."
        ),
    }
    for operations in schema["paths"].values():
        for method, operation in operations.items():
            if method.upper() not in READ_METHODS:
                operation["security"] = [{SECURITY_SCHEME: []}]
                operation["responses"]["401"] = {
                    "description": "Missing or wrong access token"
                }
    return schema
