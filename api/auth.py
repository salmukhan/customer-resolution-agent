import os
import secrets

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)


def require_api_token(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> None:
    expected = os.environ.get("API_TOKEN")
    if not expected:
        raise HTTPException(503, "Fail closed")
    if creds is None or not secrets.compare_digest(creds.credentials.encode(), expected.encode()):
        raise HTTPException(401, "Unauthorized", headers={"WWW-Authenticate": "Bearer"})
