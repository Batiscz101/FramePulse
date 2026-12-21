"""Minimal PostgREST (Neon Data API) client without heavy dependencies."""

from __future__ import annotations

import base64
import json as _json
import logging
import math
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from typing import Any

import requests

from framepulse_agent.config import normalize_exe  # single source of truth

LOG = logging.getLogger(__name__)

TABLE_MISSING_CODES = frozenset({"42P01", "PGRST205"})
PERMISSION_CODES = frozenset({"42501"})
DUPLICATE_CODE = "23505"
JWT_REQUIRED_CODE = "PGRST302"

# The live_status table has a single row; this is its fixed id.
LIVE_STATUS_ID = "default"

DEFAULT_TIMEOUT = 20.0
DEFAULT_RETRIES = 3
DEFAULT_ANONYMOUS_TOKEN_TTL_SECONDS = 600.0
AUTH_TOKEN_REFRESH_MARGIN_SECONDS = 30.0


def is_jwt_token(value: str) -> bool:
    """True when `value` looks like a static JWT bearer token (`eyJ...`)."""
    return (value or "").strip().startswith("eyJ")


def derive_neon_auth_url(data_api_url: str, explicit_auth_url: str = "") -> str:
    """Derives the Neon Auth base URL from a Neon Data API URL, unless overridden.

    Replaces `.apirest.` with `.neonauth.` in the host and `/rest/v1` with `/auth`
    in the path. Returns `""` when no explicit URL is set and the Data API URL
    is not a Neon `.apirest.` endpoint.
    """
    explicit = (explicit_auth_url or "").strip().rstrip("/")
    if explicit:
        return explicit

    raw = (data_api_url or "").strip().rstrip("/")
    if not raw:
        return ""

    parts = urllib.parse.urlsplit(raw)
    if ".apirest." not in parts.netloc:
        return ""

    netloc = parts.netloc.replace(".apirest.", ".neonauth.", 1)
    path = parts.path.rstrip("/")
    if path.endswith("/rest/v1"):
        path = f"{path[:-len('/rest/v1')]}/auth"
    elif not path.endswith("/auth"):
        path = f"{path}/auth" if path else "/auth"

    return urllib.parse.urlunsplit((parts.scheme, netloc, path, "", "")).rstrip("/")


def extract_jwt_from_response(
    body: bytes | str | None, headers: Mapping[str, str] | None = None
) -> str | None:
    """Extracts a JWT token from Neon Auth JSON body or `set-auth-jwt` header."""
    if body:
        text = body.decode("utf-8", errors="replace") if isinstance(body, (bytes, bytearray)) else str(body)
        try:
            payload = _json.loads(text)
        except ValueError:
            payload = None
        if isinstance(payload, Mapping):
            for candidate in (
                payload.get("token"),
                payload.get("access_token"),
                payload.get("data", {}).get("token")
                if isinstance(payload.get("data"), Mapping)
                else None,
                payload.get("data", {}).get("access_token")
                if isinstance(payload.get("data"), Mapping)
                else None,
            ):
                if isinstance(candidate, str) and candidate.strip():
                    return candidate.strip()

    if headers:
        for key, value in headers.items():
            if str(key).lower() == "set-auth-jwt" and isinstance(value, str) and value.strip():
                return value.strip()

    return None


def _jwt_expiry_ttl(
    token: str, default_ttl: float = DEFAULT_ANONYMOUS_TOKEN_TTL_SECONDS
) -> float:
    """Computes effective cache TTL (seconds) using the JWT `exp` claim when present."""
    parts = token.split(".")
    if len(parts) >= 2:
        segment = parts[1]
        padded = segment + "=" * (-len(segment) % 4)
        try:
            claims = _json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
            exp = claims.get("exp") if isinstance(claims, Mapping) else None
            if isinstance(exp, (int, float)) and not isinstance(exp, bool) and math.isfinite(exp):
                remaining = float(exp) - time.time() - AUTH_TOKEN_REFRESH_MARGIN_SECONDS
                if remaining > 0:
                    return min(default_ttl, remaining)
        except Exception:
            pass
    return default_ttl

# ---------------------------------------------------------------------------
# Schema columns (mirror of neon/neon_schema.sql). Payloads are sanitized
# against these so a stray/invalid field only drops that field, never the
# whole write.
# ---------------------------------------------------------------------------

BOOLEAN_COLUMNS = frozenset({"is_playing", "thermal_throttling"})

# Columns PostgREST reads as integers; must stay Python `int` (not `123.0`)
# because PostgreSQL rejects floating-point syntax for `integer` columns.
INTEGER_COLUMNS = frozenset({"duration_seconds", "timestamp_offset"})

# Columns PostgREST reads as floating-point numbers; string values in these
# columns are parsed, anything not numeric is dropped instead of failing the request.
NUMERIC_COLUMNS = frozenset({
    "current_fps", "gpu_temp", "cpu_temp", "gpu_load", "cpu_load",
    "avg_fps", "min_fps", "max_fps", "low_1pct", "low_0_1pct",
    "gpu_temp_avg", "gpu_temp_max", "gpu_load_avg", "cpu_temp_avg", "cpu_temp_max", "cpu_load_avg",
    "fps",
})

LIVE_STATUS_COLUMNS = frozenset({
    "id", "is_playing", "game_name", "process_name", "started_at",
    "current_fps", "gpu_temp", "cpu_temp", "gpu_load", "cpu_load",
    "resolution", "graphics_api", "updated_at",
})

SESSIONS_COLUMNS = frozenset({
    "id", "game_id", "played_at", "avg_fps", "min_fps", "max_fps",
    "low_1pct", "low_0_1pct",
    "duration_seconds", "resolution", "display_mode", "graphics_api",
    "game_settings", "note", "gpu_temp_avg", "gpu_temp_max", "gpu_load_avg",
    "cpu_temp_avg", "cpu_temp_max", "cpu_load_avg",
    "thermal_throttling", "thermal_throttling_reason",
})

FPS_SAMPLES_COLUMNS = frozenset({
    "session_id", "timestamp_offset", "fps", "gpu_temp", "cpu_temp",
    "gpu_load", "cpu_load",
})


def sanitize_row(columns: frozenset[str], row: Mapping[str, Any]) -> dict[str, Any]:
    """Keeps only schema columns with usable values; drops the rest.

    Numbers must convert to finite ints/floats (strings accepted), other values
    must be non-empty strings or mappings/lists – invalid entries are dropped
    one by one instead of failing the whole request.
    """
    sanitized: dict[str, Any] = {}
    for key, value in row.items():
        if key not in columns:
            continue
        if value is None:
            sanitized[key] = None
            continue
        if isinstance(value, bool) and key in BOOLEAN_COLUMNS:
            sanitized[key] = value
            continue
        try:
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                number = float(value)
                if math.isfinite(number):
                    sanitized[key] = int(round(number)) if key in INTEGER_COLUMNS else number
                continue
            if isinstance(value, str):
                text = value.strip()
                if not text:
                    continue
                if key in INTEGER_COLUMNS:
                    number = float(text)
                    if math.isfinite(number):
                        sanitized[key] = int(round(number))
                    continue
                if key in NUMERIC_COLUMNS:
                    number = float(text)
                    if math.isfinite(number):
                        sanitized[key] = number
                    continue
                sanitized[key] = text
                continue
            if isinstance(value, dict):
                if value:
                    sanitized[key] = value
                continue
            if isinstance(value, (list, tuple)):
                if value:
                    sanitized[key] = list(value)
                continue
        except (TypeError, ValueError):
            continue
    return sanitized


class SupabaseError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        code: str | None = None,
        details: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.details = details


def is_duplicate(error: SupabaseError) -> bool:
    """True when the write hit an existing row (unique constraint)."""
    return error.code == DUPLICATE_CODE or error.status == 409


def describe_response(status: int, payload: dict[str, Any] | None) -> SupabaseError:
    """Converts the PostgREST error response to a readable message."""
    payload = payload or {}
    code = str(payload.get("code") or "")
    message = str(payload.get("message") or "")
    details = str(payload.get("details") or "") or None
    lowered = message.lower()

    if code in TABLE_MISSING_CODES or "schema cache" in lowered:
        return SupabaseError(
            "The tables are not created. Run neon/neon_schema.sql in the SQL Editor.",
            status=status,
            code=code,
            details=details,
        )

    if code in PERMISSION_CODES or "permission denied" in lowered:
        return SupabaseError(
            "The database rejected the write – missing grants. "
            "Run neon/neon_schema.sql again.",
            status=status,
            code=code,
            details=details,
        )

    if status == 401 and (
        code == JWT_REQUIRED_CODE
        or "pgrst302" in lowered
        or "bearer token in jwt format" in lowered
    ):
        return SupabaseError(
            "The data endpoint requires a JWT token (PGRST302) – enable Neon Auth "
            "in the Neon Console or check neon_url / neon_auth_url / neon_api_key in config.json.",
            status=status,
            code=code,
            details=details,
        )

    if status in (401, 403):
        return SupabaseError(
            "The data endpoint rejected the request – check the neon_url and "
            "neon_api_key in config.json.",
            status=status,
            code=code,
            details=details,
        )

    return SupabaseError(
        message or f"The data endpoint returned HTTP {status}.",
        status=status,
        code=code,
        details=details,
    )


class SupabaseClient:
    """Thin wrapper over the Neon Data API (PostgREST) endpoints
    for tables games/sessions/fps_samples/live_status."""

    def __init__(
        self,
        url: str,
        key: str = "",
        *,
        auth_url: str = "",
        email: str = "",
        password: str = "",
        timeout: float = DEFAULT_TIMEOUT,
        retries: int = DEFAULT_RETRIES,
        token_ttl: float = DEFAULT_ANONYMOUS_TOKEN_TTL_SECONDS,
        session: requests.Session | None = None,
    ) -> None:
        base = url.rstrip("/")
        # The Neon Data API URL already ends with /rest/v1; append it only
        # when it is missing (a bare project base used to be appended before).
        if not base.endswith("/rest/v1"):
            base += "/rest/v1"
        self._base = base
        self._key = (key or "").strip()
        self._static_jwt = is_jwt_token(self._key)
        self._auth_url = "" if self._static_jwt else derive_neon_auth_url(base, auth_url)
        self._email = (email or "").strip()
        self._password = password or ""
        self._timeout = timeout
        self._retries = max(1, retries)
        self._token_ttl = max(1.0, float(token_ttl))
        self._auth_lock = threading.Lock()
        self._anon_token: str | None = None
        self._anon_token_expires_at: float = 0.0
        self._session = session or requests.Session()
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        # Static JWT keys (eyJ...) and non-Neon keys are sent directly on the
        # session; otherwise dynamic Neon Auth anonymous JWTs are fetched per
        # demand and cached in memory.
        if self._key and (self._static_jwt or not self._auth_url):
            headers["apikey"] = self._key
            headers["Authorization"] = f"Bearer {self._key}"
        self._session.headers.update(headers)

    def set_credentials(self, email: str, password: str) -> None:
        with self._auth_lock:
            self._email = (email or "").strip()
            self._password = password or ""
            self._anon_token = None
            self._anon_token_expires_at = 0.0

    def close(self) -> None:
        try:
            self._session.close()
        except Exception:
            pass

    # -- public operations -----------------------------------------------------

    def check_health(self) -> None:
        """Verifies the URL, the key and the table existence."""
        self._request("GET", "/games", params={"select": "id", "limit": "1"})

    def list_games(self) -> list[dict[str, Any]]:
        rows = self._request(
            "GET", "/games", params={"select": "id,name,process_name", "order": "name.asc"}
        )
        return rows if isinstance(rows, list) else []

    def list_hidden_processes(self) -> frozenset[str]:
        """Returns a set of process names that are marked as hidden (is_hidden=true)."""
        rows = self._request(
            "GET",
            "/games",
            params={
                "select": "process_name",
                "is_hidden": "eq.true",
                "process_name": "not.is.null",
            },
        )
        if not isinstance(rows, list):
            return frozenset()
        return frozenset(
            normalize_exe(str(game.get("process_name") or ""))
            for game in rows
            if game.get("process_name")
        )

    def find_game(self, process_name: str) -> dict[str, Any] | None:
        rows = self._request(
            "GET",
            "/games",
            params={
                "select": "id,name,process_name,icon",
                "process_name": f"eq.{normalize_exe(process_name)}",
                "limit": "1",
            },
        )
        if isinstance(rows, list) and rows:
            return rows[0]
        return None

    def create_game(
        self,
        name: str,
        process_name: str,
        game_id: str | None = None,
        icon: str | None = None,
    ) -> dict[str, Any] | None:
        body: dict[str, Any] = {"name": name, "process_name": process_name}
        if game_id:
            body["id"] = game_id
        if icon:
            body["icon"] = icon

        try:
            rows = self._request(
                "POST",
                "/games",
                json=body,
                prefer="return=representation",
            )
        except SupabaseError as exc:
            # Someone else created the game in the meantime – the caller will find it again.
            if is_duplicate(exc):
                LOG.debug("Game %s already exists.", process_name)
                return None
            raise

        if isinstance(rows, list) and rows:
            return rows[0]
        return None

    def create_session(
        self,
        *,
        session_id: str,
        game_id: str,
        played_at: str,
        avg_fps: float,
        min_fps: float,
        max_fps: float,
        duration_seconds: int,
        resolution: str | None = None,
        display_mode: str | None = None,
        graphics_api: str | None = None,
        game_settings: dict[str, Any] | None = None,
        gpu_temp_avg: float | None = None,
        gpu_temp_max: float | None = None,
        gpu_load_avg: float | None = None,
        cpu_temp_avg: float | None = None,
        cpu_temp_max: float | None = None,
        cpu_load_avg: float | None = None,
        low_1pct: float | None = None,
        low_0_1pct: float | None = None,
        thermal_throttling: bool = False,
        thermal_throttling_reason: str | None = None,
        note: str | None = None,
    ) -> None:
        row: dict[str, Any] = {
            "id": session_id,
            "game_id": game_id,
            "played_at": played_at,
            "avg_fps": avg_fps,
            "min_fps": min_fps,
            "max_fps": max_fps,
            "duration_seconds": duration_seconds,
            "thermal_throttling": thermal_throttling,
        }
        if note is not None:
            row["note"] = note
        if thermal_throttling_reason is not None:
            row["thermal_throttling_reason"] = thermal_throttling_reason
        if low_1pct is not None:
            row["low_1pct"] = low_1pct
        if low_0_1pct is not None:
            row["low_0_1pct"] = low_0_1pct
        if resolution is not None:
            row["resolution"] = resolution
        if display_mode is not None:
            row["display_mode"] = display_mode
        if graphics_api is not None:
            row["graphics_api"] = graphics_api
        if game_settings is not None:
            row["game_settings"] = game_settings
        if gpu_temp_avg is not None:
            row["gpu_temp_avg"] = gpu_temp_avg
        if gpu_temp_max is not None:
            row["gpu_temp_max"] = gpu_temp_max
        if gpu_load_avg is not None:
            row["gpu_load_avg"] = gpu_load_avg
        if cpu_temp_avg is not None:
            row["cpu_temp_avg"] = cpu_temp_avg
        if cpu_temp_max is not None:
            row["cpu_temp_max"] = cpu_temp_max
        if cpu_load_avg is not None:
            row["cpu_load_avg"] = cpu_load_avg
        try:
            self._request("POST", "/sessions", json=sanitize_row(SESSIONS_COLUMNS, row))
        except SupabaseError as exc:
            # The ID is a UUID generated by the agent – an existing row means
            # the session was already uploaded (e.g., after a crash mid-upload).
            if is_duplicate(exc):
                LOG.debug("Session %s already exists, continuing with samples.", session_id)
                return
            raise

    def update_game_icon(self, game_id: str, icon: str) -> None:
        """Stores the icon extracted from the game executable on the game row."""
        self._request("PATCH", "/games", params={"id": f"eq.{game_id}"}, json={"icon": icon})

    def upsert_live_status(self, row: dict[str, Any]) -> bool:
        """Inserts or updates the singleton `live_status` row (id = 'default').

        Returns True when the server accepted the write; returns False (never
        raises) on `SupabaseError`, so callers can retry (e.g. clearing
        `is_playing=false` until confirmed).
        """
        row = sanitize_row(LIVE_STATUS_COLUMNS, dict(row))
        live_id = self._current_user_id() or LIVE_STATUS_ID
        row["id"] = live_id
        row["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        try:
            updated = self._request(
                "PATCH",
                "/live_status",
                params={"id": f"eq.{live_id}"},
                json=row,
                prefer="return=representation",
            )
            if not updated:
                # No row yet (e.g., first contact after a fresh install) – create it.
                self._request("POST", "/live_status", json=row)
            return True
        except SupabaseError as exc:
            LOG.warning("upsert_live_status failed: %s", exc)
            return False

    def delete_samples(self, session_id: str) -> None:
        self._request("DELETE", "/fps_samples", params={"session_id": f"eq.{session_id}"})

    def insert_samples(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        sanitized = [sanitize_row(FPS_SAMPLES_COLUMNS, row) for row in rows]
        self._request("POST", "/fps_samples", json=sanitized)

    # -- HTTP & Neon Auth ----------------------------------------------------

    def _current_user_id(self) -> str | None:
        token = self._get_auth_token()
        if not token or token.count(".") < 2:
            return None
        try:
            import base64
            _, payload_b64, *_ = token.split(".")
            pad = payload_b64 + "=" * ((4 - len(payload_b64) % 4) % 4)
            claims = _json.loads(base64.urlsafe_b64decode(pad.encode("ascii")).decode("utf-8"))
            sub = claims.get("sub")
            return str(sub).strip() if sub else None
        except Exception:
            return None


    def _fetch_email_jwt(self) -> str | None:
        if not self._auth_url or not self._email or not self._password:
            return None
        sign_url = f"{self._auth_url}/sign-in/email"
        payload = _json.dumps({"email": self._email, "password": self._password}).encode("utf-8")
        req = urllib.request.Request(
            sign_url,
            data=payload,
            method="POST",
            headers={"Content-Type": "application/json", "Accept": "application/json", "Origin": "http://localhost", "User-Agent": "FramePulseAgent/1.3.0"},
        )
        try:
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
            with opener.open(req, timeout=self._timeout) as response:
                body = response.read()
                jwt_tok = response.headers.get("set-auth-jwt")
                if jwt_tok and jwt_tok.strip().startswith("eyJ"):
                    return jwt_tok.strip()
                cand = extract_jwt_from_response(body, response.headers)
                if cand and cand.startswith("eyJ"):
                    return cand
                if cand:
                    treq = urllib.request.Request(f"{self._auth_url}/token", headers={"Accept": "application/json", "Authorization": f"Bearer {cand}"})
                    with opener.open(treq, timeout=self._timeout) as tres:
                        return extract_jwt_from_response(tres.read(), tres.headers)
                return None
        except Exception as exc:
            LOG.warning("Could not sign in with email at %s: %s", sign_url, exc)
            return None

    def _fetch_anonymous_jwt(self) -> str | None:
        if not self._auth_url:
            return None
        token_url = f"{self._auth_url}/token/anonymous"
        req = urllib.request.Request(
            token_url,
            method="GET",
            headers={
                "Accept": "application/json",
                "User-Agent": "FramePulseAgent/1.3.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as response:
                body = response.read()
                token = extract_jwt_from_response(body, response.headers)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            LOG.warning("Could not fetch Neon anonymous JWT from %s: %s", token_url, exc)
            return None

        if not token:
            LOG.warning("Neon Auth endpoint %s did not return a JWT token.", token_url)
            return None
        return token

    def _get_auth_token(self, *, force_refresh: bool = False) -> str | None:
        if self._static_jwt:
            return self._key
        if not self._auth_url:
            return None

        with self._auth_lock:
            now = time.monotonic()
            if not force_refresh and self._anon_token and now < self._anon_token_expires_at:
                return self._anon_token
            if force_refresh:
                self._anon_token = None
                self._anon_token_expires_at = 0.0

            token = self._fetch_email_jwt() if (self._email and self._password) else self._fetch_anonymous_jwt()
            if token:
                ttl = _jwt_expiry_ttl(token, self._token_ttl)
                self._anon_token = token
                self._anon_token_expires_at = time.monotonic() + ttl
            return token

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, str] | None = None,
        json: Any = None,
        prefer: str | None = None,
    ) -> Any:
        url = f"{self._base}{path}"
        uses_dynamic_auth = bool(self._auth_url) and not self._static_jwt
        auth_retried = False
        last_error: SupabaseError | None = None
        attempt = 1

        while attempt <= self._retries:
            headers: dict[str, str] = {"Prefer": prefer} if prefer else {}
            if uses_dynamic_auth:
                token = self._get_auth_token()
                if token:
                    headers["Authorization"] = f"Bearer {token}"

            try:
                response = self._session.request(
                    method,
                    url,
                    params=params,
                    json=json,
                    headers=headers,
                    timeout=self._timeout,
                )
            except requests.RequestException as exc:
                last_error = SupabaseError(f"Could not connect to the data endpoint: {exc}")
                if attempt < self._retries:
                    self._backoff(attempt)
                    attempt += 1
                    continue
                raise last_error from exc

            if response.ok:
                if not response.content:
                    return None
                try:
                    return response.json()
                except ValueError:
                    return None

            try:
                payload = response.json()
            except ValueError:
                payload = {"message": response.text[:300]}

            payload_code = str(payload.get("code") or "") if isinstance(payload, dict) else ""
            if (
                uses_dynamic_auth
                and not auth_retried
                and (response.status_code == 401 or payload_code == JWT_REQUIRED_CODE)
            ):
                auth_retried = True
                LOG.debug("Neon Data API returned %s (%s); refreshing anonymous JWT.", response.status_code, payload_code)
                if self._get_auth_token(force_refresh=True):
                    continue

            error = describe_response(response.status_code, payload)

            # Transient server errors are retried.
            if response.status_code >= 500 and attempt < self._retries:
                LOG.warning(
                    "The data endpoint returned HTTP %s (%s), attempt %s/%s",
                    response.status_code,
                    error,
                    attempt,
                    self._retries,
                )
                last_error = error
                self._backoff(attempt)
                attempt += 1
                continue

            raise error

        raise last_error or SupabaseError("Unknown Supabase communication error.")

    @staticmethod
    def _backoff(attempt: int) -> None:
        time.sleep(min(2 ** (attempt - 1), 8))
