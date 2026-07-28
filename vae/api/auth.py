import os
from fastapi import Header, HTTPException


async def require_api_key(x_api_key: str = Header(None)) -> None:
    expected = os.getenv("ADMIN_API_KEY")
    if not expected:
        # No key configured: mutating endpoints stay open, matching the
        # documented "put it behind your own gateway" stance for deployments
        # that don't opt in to this check.
        return
    if x_api_key != expected:
        raise HTTPException(status_code=401, detail="Missing or invalid X-API-Key header")
