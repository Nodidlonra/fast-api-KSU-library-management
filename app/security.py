import base64
import hashlib
import hmac
import json
import secrets
import time

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Member

bearer = HTTPBearer(auto_error=False, scheme_name="bearerAuth")
_PBKDF2_ITERATIONS = 260_000


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${_b64url(salt)}${_b64url(derived)}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, rounds, salt_text, digest_text = password_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), _b64url_decode(salt_text), int(rounds))
        return hmac.compare_digest(actual, _b64url_decode(digest_text))
    except (ValueError, TypeError):
        return False


def create_access_token(member: Member) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {"sub": str(member.id), "role": member.role, "exp": int(time.time()) + settings.access_token_minutes * 60}
    head = _b64url(json.dumps(header, separators=(",", ":")).encode())
    body = _b64url(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{head}.{body}".encode("ascii")
    signature = hmac.new(settings.jwt_secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{head}.{body}.{_b64url(signature)}"


def decode_access_token(token: str) -> dict:
    try:
        head, body, signature = token.split(".")
        signing_input = f"{head}.{body}".encode("ascii")
        expected = hmac.new(settings.jwt_secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64url_decode(signature)):
            raise ValueError("Invalid signature")
        header = json.loads(_b64url_decode(head))
        payload = json.loads(_b64url_decode(body))
        if header.get("alg") != "HS256" or int(payload.get("exp", 0)) <= int(time.time()):
            raise ValueError("Invalid or expired token")
        return payload
    except Exception as exc:
        raise ValueError("Invalid or expired token") from exc


def get_current_member(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Member:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "A valid bearer token is required"})
    try:
        payload = decode_access_token(credentials.credentials)
        member_id = int(payload.get("sub", "0"))
    except (ValueError, TypeError):
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "The bearer token is invalid or expired"})
    member = db.get(Member, member_id)
    if member is None or not member.is_active:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "The account is unavailable"})
    return member


def require_librarian(member: Member = Depends(get_current_member)) -> Member:
    if member.role != "librarian":
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN", "message": "This operation is restricted to librarians"})
    return member


def require_owner_or_librarian(member_id: int, member: Member) -> None:
    if member.role != "librarian" and member.id != member_id:
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN", "message": "You can only access your own member records"})
