from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import time
import urllib.request
from typing import Any

CERTS_URL = "https://www.googleapis.com/oauth2/v3/certs"
ISSUERS = {"accounts.google.com", "https://accounts.google.com"}
CLOCK_SKEW_SECONDS = 60
SHA256_DIGEST_INFO = bytes.fromhex("3031300d060960864801650304020105000420")

_cert_cache: dict[str, Any] = {"keys": {}, "expires_at": 0.0, "fetched_at": 0.0}


class GoogleAuthError(Exception):
    pass


class GoogleUnavailableError(Exception):
    pass


def allowed_client_ids() -> set[str]:
    values = [
        os.environ.get("GOOGLE_CLIENT_IDS", ""),
        os.environ.get("GOOGLE_CLIENT_ID", ""),
    ]
    ids = set()
    for value in values:
        for item in str(value or "").split(","):
            item = item.strip()
            if item:
                ids.add(item)
    return ids


def _b64url_decode(segment: str) -> bytes:
    if not isinstance(segment, str) or not segment:
        raise GoogleAuthError("malformed token")
    padding = "=" * (-len(segment) % 4)
    try:
        return base64.urlsafe_b64decode(segment + padding)
    except (ValueError, TypeError, binascii.Error) as exc:
        raise GoogleAuthError("malformed token") from exc


def _json_segment(segment: str) -> dict:
    try:
        value = json.loads(_b64url_decode(segment).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GoogleAuthError("malformed token") from exc
    if not isinstance(value, dict):
        raise GoogleAuthError("malformed token")
    return value


def _cache_ttl(headers) -> int:
    for part in str(headers.get("Cache-Control", "") if headers else "").split(","):
        part = part.strip()
        if part.lower().startswith("max-age="):
            try:
                return max(60, min(int(part.split("=", 1)[1]), 86400))
            except (ValueError, IndexError):
                return 3600
    return 3600


def fetch_google_certs(force: bool = False) -> dict[str, dict]:
    now = time.time()
    if not force and _cert_cache["keys"] and now < _cert_cache["expires_at"]:
        return _cert_cache["keys"]
    try:
        request = urllib.request.Request(
            CERTS_URL,
            headers={"Accept": "application/json", "User-Agent": "sab-theek-hai/0.1"},
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
            headers = response.headers
        keys = {
            str(item["kid"]): item
            for item in payload.get("keys", [])
            if isinstance(item, dict)
            and item.get("kid")
            and item.get("kty") == "RSA"
        }
        if not keys:
            raise ValueError("no Google signing keys")
    except Exception as exc:
        if _cert_cache["keys"]:
            return _cert_cache["keys"]
        raise GoogleUnavailableError("Google signing keys are unavailable") from exc
    _cert_cache.update(
        {
            "keys": keys,
            "expires_at": now + _cache_ttl(headers),
            "fetched_at": now,
        }
    )
    return keys


def _rsa_verify(signing_input: bytes, signature: bytes, jwk: dict) -> bool:
    try:
        modulus = int.from_bytes(_b64url_decode(str(jwk["n"])), "big")
        exponent = int.from_bytes(_b64url_decode(str(jwk["e"])), "big")
    except (KeyError, GoogleAuthError):
        return False
    if modulus <= 0 or exponent <= 0:
        return False
    key_size = (modulus.bit_length() + 7) // 8
    if len(signature) != key_size:
        return False
    decoded = pow(int.from_bytes(signature, "big"), exponent, modulus).to_bytes(key_size, "big")
    digest_info = SHA256_DIGEST_INFO + hashlib.sha256(signing_input).digest()
    padding_length = key_size - len(digest_info) - 3
    if padding_length < 8:
        return False
    expected = b"\x00\x01" + b"\xff" * padding_length + b"\x00" + digest_info
    return hmac.compare_digest(decoded, expected)


def verify_google_id_token(
    token: str,
    allowed_ids: set[str] | None = None,
    certs: dict[str, dict] | None = None,
    now: float | None = None,
) -> dict:
    parts = str(token or "").strip().split(".")
    if len(parts) != 3:
        raise GoogleAuthError("malformed token")
    header = _json_segment(parts[0])
    claims = _json_segment(parts[1])
    if header.get("alg") != "RS256":
        raise GoogleAuthError("unsupported algorithm")
    kid = str(header.get("kid") or "")
    if not kid:
        raise GoogleAuthError("missing key id")
    allowed = set(allowed_ids) if allowed_ids is not None else allowed_client_ids()
    if not allowed:
        raise GoogleUnavailableError("Google sign-in is not configured")
    keys = certs if certs is not None else fetch_google_certs()
    key = keys.get(kid)
    if key is None and certs is None:
        key = fetch_google_certs(force=True).get(kid)
    if not isinstance(key, dict) or key.get("kty") != "RSA":
        raise GoogleAuthError("unknown signing key")
    try:
        signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
    except UnicodeEncodeError as exc:
        raise GoogleAuthError("malformed token") from exc
    if not _rsa_verify(signing_input, _b64url_decode(parts[2]), key):
        raise GoogleAuthError("invalid signature")
    if str(claims.get("iss") or "") not in ISSUERS:
        raise GoogleAuthError("invalid issuer")
    audience = claims.get("aud")
    audiences = audience if isinstance(audience, list) else [audience]
    if not any(isinstance(item, str) and item in allowed for item in audiences):
        raise GoogleAuthError("invalid audience")
    current = time.time() if now is None else float(now)
    try:
        expires_at = float(claims["exp"])
        issued_at = float(claims["iat"])
    except (KeyError, TypeError, ValueError) as exc:
        raise GoogleAuthError("missing token time") from exc
    if expires_at + CLOCK_SKEW_SECONDS <= current:
        raise GoogleAuthError("token expired")
    if issued_at > current + CLOCK_SKEW_SECONDS:
        raise GoogleAuthError("token issued in the future")
    not_before = claims.get("nbf")
    if not_before is not None:
        try:
            if float(not_before) > current + CLOCK_SKEW_SECONDS:
                raise GoogleAuthError("token not active")
        except (TypeError, ValueError) as exc:
            raise GoogleAuthError("invalid token time") from exc
    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject.strip() or len(subject) > 255:
        raise GoogleAuthError("missing subject")
    return claims
