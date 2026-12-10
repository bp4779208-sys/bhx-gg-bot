import hashlib
import hmac
import json
import os
import secrets
from typing import Dict, Set

from aiohttp import web

from br_engine import BHXGloryEngine

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AUTH_FILE = os.path.join(BASE_DIR, "auth_config.json")
TEMPLATE_PATH = os.path.join(BASE_DIR, "templates", "index.html")

DEFAULT_USERNAME = "BHX-BOT"
DEFAULT_PASSWORD = "Bhanu77"

engine = BHXGloryEngine(base_dir=BASE_DIR)
ACTIVE_TOKENS: Set[str] = set()


def _hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120000).hex()


def load_auth_config() -> Dict[str, str]:
    if os.path.exists(AUTH_FILE):
        try:
            with open(AUTH_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and data.get("username") and data.get("password_hash") and data.get("salt"):
                    return {
                        "username": str(data["username"]),
                        "salt": str(data["salt"]),
                        "password_hash": str(data["password_hash"]),
                    }
        except Exception:
            pass

    salt = secrets.token_hex(16)
    cfg = {
        "username": DEFAULT_USERNAME,
        "salt": salt,
        "password_hash": _hash_password(DEFAULT_PASSWORD, salt),
    }
    save_auth_config(cfg)
    return cfg


def save_auth_config(cfg: Dict[str, str]) -> None:
    try:
        with open(AUTH_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass


AUTH_CFG = load_auth_config()


def _verify_credentials(username: str, password: str) -> bool:
    if username != AUTH_CFG["username"]:
        return False
    candidate_hash = _hash_password(password, AUTH_CFG["salt"])
    return hmac.compare_digest(candidate_hash, AUTH_CFG["password_hash"])


def _is_authenticated(request: web.Request) -> bool:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        return token in ACTIVE_TOKENS
    cookie_token = request.cookies.get("bhx_session", "")
    return cookie_token in ACTIVE_TOKENS


async def handle_index(request: web.Request) -> web.Response:
    if not os.path.exists(TEMPLATE_PATH):
        return web.Response(text="templates/index.html not found", status=404)
    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        html = f.read()
    return web.Response(text=html, content_type="text/html")


async def handle_login(request: web.Request) -> web.Response:
    try:
        data = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Invalid JSON body"}, status=400)

    username = str(data.get("username") or "").strip()
    password = str(data.get("password") or "").strip()

    if not _verify_credentials(username, password):
        return web.json_response({"ok": False, "error": "Invalid username or password"}, status=401)

    token = secrets.token_hex(24)
    ACTIVE_TOKENS.add(token)
    resp = web.json_response({"ok": True, "token": token, "username": AUTH_CFG["username"]})
    resp.set_cookie("bhx_session", token, httponly=True, samesite="Lax", path="/")
    return resp


async def handle_logout(request: web.Request) -> web.Response:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        ACTIVE_TOKENS.discard(auth_header.split(" ", 1)[1].strip())
    cookie_token = request.cookies.get("bhx_session", "")
    if cookie_token:
        ACTIVE_TOKENS.discard(cookie_token)
    resp = web.json_response({"ok": True})
    resp.del_cookie("bhx_session", path="/")
    return resp


async def handle_status(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return web.json_response({"ok": False, "error": "Unauthorized"}, status=401)
    status = engine.get_status()
    status["ok"] = True
    status["username"] = AUTH_CFG["username"]
    return web.json_response(status)


async def handle_start(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return web.json_response({"ok": False, "error": "Unauthorized"}, status=401)
    try:
        data = await request.json()
    except Exception:
        data = {}

    raw_count = data.get("bot_count", data.get("bots", 4))
    try:
        bot_count = int(raw_count)
    except Exception:
        bot_count = 4

    region = str(data.get("region") or "IND").strip().upper()
    target_id = str(data.get("target_id") or data.get("guild_id") or "").strip()

    status = await engine.start_push(bot_count=bot_count, region=region, target_id=target_id)
    status["ok"] = True
    return web.json_response(status)


async def handle_stop(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return web.json_response({"ok": False, "error": "Unauthorized"}, status=401)
    status = await engine.stop_push()
    status["ok"] = True
    return web.json_response(status)


async def handle_clear_logs(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return web.json_response({"ok": False, "error": "Unauthorized"}, status=401)
    engine.clear_logs()
    return web.json_response({"ok": True, "logs": engine.logs[-100:]})


async def handle_change_credentials(request: web.Request) -> web.Response:
    if not _is_authenticated(request):
        return web.json_response({"ok": False, "error": "Unauthorized"}, status=401)
    try:
        data = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Invalid JSON body"}, status=400)

    new_username = str(data.get("new_username") or data.get("username") or "").strip()
    new_password = str(data.get("new_password") or data.get("password") or "").strip()

    if len(new_username) < 3 or len(new_password) < 4:
        return web.json_response(
            {"ok": False, "error": "Username (min 3 chars) and password (min 4 chars) required"},
            status=400,
        )

    salt = secrets.token_hex(16)
    AUTH_CFG["username"] = new_username
    AUTH_CFG["salt"] = salt
    AUTH_CFG["password_hash"] = _hash_password(new_password, salt)
    save_auth_config(AUTH_CFG)

    return web.json_response({"ok": True, "username": AUTH_CFG["username"], "message": "Credentials updated"})


def create_app() -> web.Application:
    app = web.Application()
    app.router.add_get("/", handle_index)
    app.router.add_post("/api/login", handle_login)
    app.router.add_post("/api/logout", handle_logout)
    app.router.add_get("/api/status", handle_status)
    app.router.add_post("/api/start", handle_start)
    app.router.add_post("/api/stop", handle_stop)
    app.router.add_post("/api/clear-logs", handle_clear_logs)
    app.router.add_post("/api/credentials", handle_change_credentials)
    return app


if __name__ == "__main__":
    port_raw = os.environ.get("PORT") or os.environ.get("WEB_PORT") or "8080"
    try:
        port = int(port_raw)
    except Exception:
        port = 8080
    web.run_app(create_app(), host="0.0.0.0", port=port)
