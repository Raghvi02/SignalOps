"""API-key authentication.

Callers must include `X-API-Key: <key>` on protected endpoints. We compare
the provided key to the configured one using `hmac.compare_digest`, which
runs in constant time -- an attacker cannot guess the key one character
at a time by timing the response.
"""

import hmac

from fastapi import Header, HTTPException, status

from app.config import settings


def require_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    if x_api_key is None or not hmac.compare_digest(
        x_api_key.encode("utf-8"), settings.API_KEY.encode("utf-8")
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
            headers={"WWW-Authenticate": "ApiKey"},
        )
