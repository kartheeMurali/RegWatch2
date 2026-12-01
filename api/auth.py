"""Authentication and Role-Based Access Control (RBAC) for RegWatch."""
import base64
import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timezone
from typing import Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy.orm import Session
from api.database import get_db
from api.models import AuditLog

router = APIRouter(prefix="/auth", tags=["auth"])
security = HTTPBearer(auto_error=False)

AUTH_SECRET = os.getenv("REGWATCH_AUTH_SECRET", "regwatch-dev-secret-change-in-prod-2026")
TOKEN_TTL_SECONDS = 12 * 3600


def _hash_password(pw: str) -> str:
    return hashlib.sha256(f"rw-salt:{pw}".encode("utf-8")).hexdigest()


USERS: Dict[str, Dict[str, str]] = {
    "officer@regwatch.local": {
        "email": "officer@regwatch.local",
        "name": "Meera Nair (Chief Compliance Officer)",
        "role": "OFFICER",
        "password_hash": _hash_password(os.getenv("REGWATCH_OFFICER_PASSWORD", "RegWatch@2026")),
    },
    "analyst@regwatch.local": {
        "email": "analyst@regwatch.local",
        "name": "Rohan Verma (Compliance Analyst)",
        "role": "ANALYST",
        "password_hash": _hash_password(os.getenv("REGWATCH_ANALYST_PASSWORD", "Analyst@2026")),
    },
}


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    pad = "=" * ((4 - len(s) % 4) % 4)
    return base64.urlsafe_b64decode(s + pad)


def create_token(user: Dict[str, str]) -> str:
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    payload = _b64url_encode(
        json.dumps({
            "sub": user["email"],
            "name": user["name"],
            "role": user["role"],
            "exp": int(time.time()) + TOKEN_TTL_SECONDS,
        }).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64url_encode(hmac.new(AUTH_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def verify_token(token: str) -> Dict[str, str]:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Malformed token")
        header, payload, sig = parts
        signing_input = f"{header}.{payload}".encode("ascii")
        expected_sig = _b64url_encode(
            hmac.new(AUTH_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
        )
        if not hmac.compare_digest(sig, expected_sig):
            raise ValueError("Invalid signature")
        data = json.loads(_b64url_decode(payload).decode("utf-8"))
        if int(data.get("exp", 0)) < int(time.time()):
            raise ValueError("Token expired")
        return {
            "email": data["sub"],
            "name": data["name"],
            "role": data["role"],
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired authentication token: {exc}",
        )


def require_auth(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> Dict[str, str]:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    return verify_token(credentials.credentials)


def require_officer(user: Dict[str, str] = Depends(require_auth)) -> Dict[str, str]:
    if user.get("role") != "OFFICER":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Restricted action: Compliance Officer role required.",
        )
    return user


class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Dict[str, str]


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = USERS.get(email)
    if not user or not hmac.compare_digest(_hash_password(payload.password), user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    user_info = {"email": user["email"], "name": user["name"], "role": user["role"]}
    token = create_token(user_info)
    db.add(
        AuditLog(
            entity_type="auth",
            entity_id=0,
            actor=user["name"],
            action="USER_LOGIN",
            before_json=None,
            after_json=json.dumps({"email": user["email"], "role": user["role"]}),
            reason="Authenticated via RegWatch login gate",
            ts=datetime.now(timezone.utc),
        )
    )
    db.commit()
    return LoginResponse(access_token=token, user=user_info)


@router.get("/me")
def get_me(user: Dict[str, str] = Depends(require_auth)):
    return user
