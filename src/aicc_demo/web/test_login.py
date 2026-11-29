"""Name + shared-password login for the cloud test app (on when APP_PASSWORD is set).

Test scaffolding only. Everyone shares one password; the name they type
keeps their projects apart. It is not a secret, so this only separates
trusted testers. Inside AICC, AICC's own login says who the user is: replace
`current_user` with a lookup of AICC's user and delete the rest of this file
(and web/src/components/LoginScreen.tsx).
"""
import base64
import binascii
import hashlib
import hmac
import re
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

SESSION_COOKIE = "aicc_session"
SESSION_DAYS = 7
NAME_CHARS = re.compile(r"[a-z0-9 ._-]{1,40}")
_USER_KEY = "aicc_user"


class Login(BaseModel):
    name: str = Field(max_length=200)
    password: str = Field(max_length=200)


def normalize_name(raw: str) -> str | None:
    """'  Dr  Smith ' -> 'dr smith'; None when it isn't a usable name."""
    name = " ".join(raw.split()).lower()
    return name if NAME_CHARS.fullmatch(name) else None


def _signature(password: str, name: str) -> str:
    return hmac.new(password.encode(), b"aicc-session-v2|" + name.encode(), hashlib.sha256).hexdigest()


def session_value(password: str, name: str) -> str:
    """`<name, base64url>.<hmac>`: changing the password logs everyone out."""
    encoded = base64.urlsafe_b64encode(name.encode()).decode().rstrip("=")
    return f"{encoded}.{_signature(password, name)}"


def user_from_session(password: str, cookie: str) -> str | None:
    encoded, _, signature = cookie.partition(".")
    try:
        name = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode()
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return None
    if normalize_name(name) != name:
        return None
    return name if hmac.compare_digest(signature, _signature(password, name)) else None


def current_user(request: Request) -> str | None:
    """Who is using the app: the logged-in tester's name, or None when there's no login (one shared workspace)."""
    return request.scope.get(_USER_KEY)


def install(app: FastAPI, password: str) -> None:
    @app.middleware("http")
    async def require_login(request: Request, call_next):
        # The page and its assets load freely (they hold no data) so they can show the login form.
        path = request.url.path
        if path.startswith("/api") and path not in ("/api/login", "/api/logout"):
            user = user_from_session(password, request.cookies.get(SESSION_COOKIE, ""))
            if user is None:
                return JSONResponse(status_code=401, content={"detail": "login required"})
            request.scope[_USER_KEY] = user
        return await call_next(request)

    @app.post("/api/login", status_code=204)
    def login(body: Login):
        name = normalize_name(body.name)
        if name is None:
            raise HTTPException(422, "Enter a name of 1–40 letters, numbers, spaces, dots, dashes or underscores.")
        if not hmac.compare_digest(body.password.encode(), password.encode()):
            time.sleep(1)  # slows guessing; the password is long and random anyway
            raise HTTPException(401, "Wrong password")
        response = Response(status_code=204)
        response.set_cookie(SESSION_COOKIE, session_value(password, name), max_age=SESSION_DAYS * 86400,
                            httponly=True, secure=True, samesite="lax", path="/")
        return response

    @app.post("/api/logout", status_code=204)
    def logout():
        response = Response(status_code=204)
        response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, secure=True, samesite="lax")
        return response
