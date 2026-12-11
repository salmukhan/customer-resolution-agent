import os
import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)


def require_api_token(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> None:
    expected = os.environ.get("API_TOKEN")
    if not expected:
        raise HTTPException(503, "Fail closed")
    elif creds is None:
        raise HTTPException(401, "Unauthraized")
    elif secrets.compare_digest(creds.credentials.encode(), expected.encode()) is False:
        raise HTTPException(401, "Unauthraized")
