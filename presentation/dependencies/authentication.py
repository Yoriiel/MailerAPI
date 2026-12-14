import os
from fastapi import Header, HTTPException, Depends

def require_api_key(
    provided: str | None = Header(default=None, alias="X-API-Key")
):
    expected = os.getenv("API_KEY")

    if not expected:
        raise HTTPException(503, "API_KEY is not configured")

    if provided != expected:
        print(provided , " ", expected)
        raise HTTPException(401, "Invalid API key")