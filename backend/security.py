"""Security utilities: RFC 7519 HS256 JWT (stdlib, zero external deps) & YooKassa webhook verification."""

from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import time
from typing import Any, Dict, Optional

from fastapi import Header, HTTPException, Request, status

from backend.config import settings


# Official YooKassa notification IP ranges
YOOKASSA_TRUSTED_CIDRS = [
    ipaddress.ip_network("185.71.76.0/27"),
    ipaddress.ip_network("185.71.77.0/27"),
    ipaddress.ip_network("77.75.153.0/25"),
    ipaddress.ip_network("77.75.156.11/32"),
    ipaddress.ip_network("77.75.156.35/32"),
    ipaddress.ip_network("77.75.154.128/25"),
    ipaddress.ip_network("2a02:5180::/32"),
]


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(token_part: str) -> bytes:
    padding = "=" * ((4 - len(token_part) % 4) % 4)
    return base64.urlsafe_b64decode(token_part + padding)


def create_access_token(
    subject: str,
    profile_type: str = "b2c",
    channel: str = "web",
    ttl_minutes: Optional[int] = None,
) -> str:
    """Sign an HS256 JWT token using Python stdlib hmac/hashlib."""
    now = int(time.time())
    exp = now + (ttl_minutes or settings.jwt_access_ttl_minutes) * 60
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": subject,
        "profile_type": profile_type,
        "channel": channel,
        "iat": now,
        "exp": exp,
        "iss": "vin.ai",
    }
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = ("%s.%s" % (header_b64, payload_b64)).encode("ascii")
    sig = hmac.new(settings.jwt_secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return "%s.%s.%s" % (header_b64, payload_b64, _b64url_encode(sig))


def decode_access_token(token: str) -> Dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid JWT structure")
    header_b64, payload_b64, sig_b64 = parts
    signing_input = ("%s.%s" % (header_b64, payload_b64)).encode("ascii")
    expected_sig = hmac.new(
        settings.jwt_secret_key.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    actual_sig = _b64url_decode(sig_b64)
    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Invalid JWT signature")
    payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("JWT token expired")
    return payload


async def get_optional_user_id(authorization: Optional[str] = Header(default=None)) -> str:
    """Resolve authenticated unified_user_id from Bearer JWT or return default demo user."""
    if not authorization:
        return "usr_demo_unified_01"
    if authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        try:
            payload = decode_access_token(token)
            return str(payload.get("sub") or "usr_demo_unified_01")
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired Bearer token: %s" % exc,
            )
    return "usr_demo_unified_01"


def is_trusted_yookassa_ip(ip_str: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip_str)
        return any(addr in net for net in YOOKASSA_TRUSTED_CIDRS)
    except ValueError:
        return False


def verify_yookassa_webhook(
    raw_body: bytes,
    request: Request,
    signature_header: Optional[str] = None,
) -> Dict[str, Any]:
    """Verify YooKassa webhook payload integrity via HMAC secret or trusted IP (with dev bypass)."""
    webhook_secret = settings.yookassa_webhook_secret.strip()
    if webhook_secret:
        if not signature_header:
            raise HTTPException(status_code=403, detail="Missing YooKassa webhook signature")
        expected = hmac.new(
            webhook_secret.encode("utf-8"), raw_body, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, signature_header.strip()):
            raise HTTPException(status_code=403, detail="Invalid YooKassa webhook signature")
    elif settings.app_env == "production":
        client_host = request.client.host if request.client else ""
        if client_host and not is_trusted_yookassa_ip(client_host):
            raise HTTPException(status_code=403, detail="Untrusted webhook source IP")

    try:
        return json.loads(raw_body.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Malformed webhook JSON: %s" % exc)
