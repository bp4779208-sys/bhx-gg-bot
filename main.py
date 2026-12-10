# -*- coding: utf-8 -*-
import asyncio
import hashlib
import json
import os
import re
import secrets
import sys
import time
import warnings
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

warnings.filterwarnings("ignore")
try:
    import urllib3
    urllib3.disable_warnings()
except Exception:
    pass

import aiohttp
import aiohttp.web

try:
    from guest_generator import AccountGenerator
    _GUEST_GEN_OK = True
except Exception:
    AccountGenerator = None
    _GUEST_GEN_OK = False

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_HOST = "0.0.0.0"
WEB_PORT = int(os.environ.get("PORT", os.environ.get("WEB_PORT", "20000")))
RELEASE_VERSION = "OB55"

ACCOUNTS_FILE = os.path.join(CURRENT_DIR, "accounts.json")
TOKEN_CACHE_FILE = os.path.join(CURRENT_DIR, "token_cache.json")
GLORY_FILE = os.path.join(CURRENT_DIR, "glory.json")
USERS_FILE = os.path.join(CURRENT_DIR, "users.json")
TEAMS_DIR = os.path.join(CURRENT_DIR, "teams")
TEMPLATES_DIR = os.path.join(CURRENT_DIR, "templates")
ASSETS_DIR = os.path.join(CURRENT_DIR, "assets")

os.makedirs(TEAMS_DIR, exist_ok=True)
os.makedirs(TEMPLATES_DIR, exist_ok=True)
os.makedirs(ASSETS_DIR, exist_ok=True)

DEFAULT_OWNER_USERNAME = os.environ.get("BHX_OWNER_USER", "BHX-BOT")
DEFAULT_OWNER_PASSWORD = os.environ.get("BHX_OWNER_PASS", "Bhanu77")
ADMIN_SECRET_KEY = os.environ.get("BHX_ADMIN_KEY", "vansh")

_IST = timezone(timedelta(hours=5, minutes=30))
_sessions: Dict[str, dict] = {}
_team_states: Dict[str, dict] = {}


def _now_hms() -> str:
    return datetime.now(_IST).strftime("%H:%M:%S")


def print_colored(text: str, color: str = "\033[97m"):
    print(f"{color}{text}\033[0m", flush=True)


def print_success(text: str):
    print_colored(f"[BHX ✓] {text}", "\033[92m")


def print_error(text: str):
    print_colored(f"[BHX ✗] {text}", "\033[91m")


def print_warning(text: str):
    print_colored(f"[BHX !] {text}", "\033[93m")


def print_info(text: str):
    print_colored(f"[BHX i] {text}", "\033[96m")


class BotState:
    def __init__(self):
        self.accounts: Dict[str, dict] = {}
        self.account_credentials: Dict[str, dict] = {}
        self.account_workers: Dict[str, asyncio.Task] = {}
        self.auth_to_game_id: Dict[str, str] = {}
        self.game_to_auth_id: Dict[str, str] = {}
        self.writers: Dict[str, list] = {}
        self.logs: List[dict] = []
        self.total_matches = 0
        self.matches_started = 0
        self.total_exp_gained = 0
        self.session_glory_gained = 0
        self.push_active = False
        self.create_progress: List[str] = []
        self.creating = False
        self.create_meta: Dict[str, Any] = {
            "active": False,
            "step": 0,
            "done": 0,
            "total": 4,
            "region": "IND",
            "clan_id": "",
            "started_at": 0.0,
            "stage_text": "Idle",
        }
        self.start_time = time.time()
        self.paused: set = set()
        self.on_match_complete_cb = None

    def reset_for_new_push(self, region: str, clan_id: str, bot_count: int):
        self.session_glory_gained = 0
        self.total_matches = 0
        self.matches_started = 0
        self.total_exp_gained = 0
        self.push_active = True
        self.paused.clear()
        for acc in self.accounts.values():
            acc["matches"] = 0
            acc["matches_played"] = 0
            acc["active_matches"] = 0
            acc["gained_exp"] = 0
            acc["is_paused"] = False
            acc["status"] = "CONNECTING"
            acc["clan_id"] = str(clan_id or "")
            acc["region"] = str(region or "IND").upper()
        self.log(f"Push started ({bot_count} bots · {region} · Guild: {clan_id or 'None'})", "success")

    def log(self, msg: str, level: str = "info"):
        try:
            t = _now_hms()
            s = str(msg)
            self.logs.append({"t": time.time(), "time": t, "message": s, "level": level})
            if len(self.logs) > 600:
                self.logs = self.logs[-600:]
            print(f"  {t} | {s}", flush=True)
        except Exception:
            pass

    def _resolve_uid(self, uid: Any) -> str:
        s = str(uid)
        if s in self.accounts:
            return s
        mapped = self.auth_to_game_id.get(s)
        if mapped and mapped in self.accounts:
            return mapped
        mapped2 = self.game_to_auth_id.get(s)
        if mapped2 and mapped2 in self.accounts:
            return mapped2
        return mapped or s

    def get_account(self, uid: Any) -> dict:
        if not uid:
            return {}
        return self.accounts.get(self._resolve_uid(uid), {})

    def register_account(self, uid, nickname, region="IND", level=1, exp=0,
                         likes=0, token=None, auth_uid=None, group_id=None, clan_id=None):
        uid = str(uid)
        auth_s = str(auth_uid) if auth_uid else None
        existing = dict(self.accounts.get(uid, {}))
        if auth_s and auth_s != uid and auth_s in self.accounts:
            old_rec = self.accounts.pop(auth_s)
            for k, v in old_rec.items():
                existing.setdefault(k, v)
        if auth_s:
            self.auth_to_game_id[auth_s] = uid
            self.game_to_auth_id[uid] = auth_s
            if auth_s in self.paused:
                self.paused.add(uid)
        prev_status = existing.get("status")
        cur_status = prev_status if prev_status in ("PAUSED", "IN_MATCH", "SEARCHING", "IN_TEAM", "ONLINE") else "CONNECTING"
        self.accounts[uid] = {
            "uid": uid,
            "account_id": uid,
            "nickname": nickname,
            "region": region,
            "level": level,
            "exp": exp,
            "likes": likes,
            "token": token or existing.get("token"),
            "auth_uid": auth_s or existing.get("auth_uid"),
            "group_id": group_id or existing.get("group_id"),
            "clan_id": clan_id if clan_id is not None else existing.get("clan_id", ""),
            "status": cur_status,
            "current_exp": exp,
            "initial_exp": existing.get("initial_exp", exp),
            "gained_exp": existing.get("gained_exp", 0),
            "matches": existing.get("matches", 0),
            "matches_played": existing.get("matches", 0),
            "active_matches": existing.get("active_matches", 0),
            "last_match_time": existing.get("last_match_time", "Ready"),
            "is_paused": (cur_status == "PAUSED"),
            "updated_at": time.time(),
        }

    def update_status(self, uid, status, matches=0):
        key = self._resolve_uid(uid)
        if key in self.accounts:
            self.accounts[key]["status"] = status
            self.accounts[key]["active_matches"] = matches
            self.accounts[key]["is_paused"] = (status == "PAUSED")
            self.accounts[key]["updated_at"] = time.time()

    def update_exp(self, uid, exp, level=None):
        key = self._resolve_uid(uid)
        if key in self.accounts:
            a = self.accounts[key]
            old = a.get("current_exp", 0)
            if exp > old:
                diff = exp - old
                a["gained_exp"] = a.get("gained_exp", 0) + diff
                self.total_exp_gained += diff
                if self.push_active:
                    self.session_glory_gained += diff
            a["current_exp"] = exp
            a["exp"] = exp
            if level:
                a["level"] = level
            a["updated_at"] = time.time()

    def increment_match(self, uid):
        self.total_matches += 1
        key = self._resolve_uid(uid)
        if key in self.accounts:
            m = self.accounts[key].get("matches", 0) + 1
            self.accounts[key]["matches"] = m
            self.accounts[key]["matches_played"] = m
            self.accounts[key]["last_match_time"] = _now_hms()
            self.accounts[key]["updated_at"] = time.time()

    def increment_match_started(self):
        self.matches_started += 1

    def record_glory_gain(self, amount: int = 1):
        try:
            amt = int(amount or 0)
        except Exception:
            amt = 0
        if amt > 0 and self.push_active:
            self.session_glory_gained += amt

    def is_paused(self, uid: str) -> bool:
        s = str(uid)
        key = self._resolve_uid(s)
        alt = self.game_to_auth_id.get(key)
        return (s in self.paused) or (key in self.paused) or (bool(alt) and alt in self.paused)

    def toggle_pause(self, uid: str, state: Optional[bool] = None) -> bool:
        s = str(uid)
        key = self._resolve_uid(s)
        alt = self.game_to_auth_id.get(key)
        if state is None:
            state = not self.is_paused(s)
        targets = {x for x in (s, key, alt) if x}
        if state:
            self.paused.update(targets)
            self.update_status(key, "PAUSED")
        else:
            self.paused.difference_update(targets)
            self.update_status(key, "CONNECTING")
        return state

    def register_writer(self, uid, w):
        self.writers.setdefault(str(uid), []).append(w)

    def unregister_writer(self, uid, w):
        try:
            self.writers.get(str(uid), []).remove(w)
        except Exception:
            pass

    def close_writers_for_account(self, uid):
        for w in list(self.writers.get(str(uid), [])):
            try:
                w.close()
            except Exception:
                pass
        self.writers[str(uid)] = []


bot_state = BotState()


def _load_engine_module():
    for mod_name in ("br_engine", "br_engine_2"):
        try:
            mod = __import__(mod_name)
            if callable(getattr(mod, "set_bot_state", None)):
                mod.set_bot_state(bot_state)
            elif hasattr(mod, "bot_state"):
                setattr(mod, "bot_state", bot_state)
            return mod
        except Exception:
            continue
    return None


_engine_mod = _load_engine_module()


async def _start_guest_loop_safe(uid: str, pwd: str, region_override: str, clan_override: Optional[str], group_id: str) -> None:
    if _engine_mod is not None and callable(getattr(_engine_mod, "account_loop_guest", None)):
        await _engine_mod.account_loop_guest(
            uid,
            pwd,
            region_override=region_override,
            clan_override=clan_override,
            group_id=group_id,
        )
        return
    bot_state.update_status(uid, "OFFLINE", 0)


def _hash_password(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()


def load_users() -> dict:
    default_owner_key = DEFAULT_OWNER_USERNAME.strip().lower()
    default_owner_hash = _hash_password(DEFAULT_OWNER_PASSWORD)
    if not os.path.exists(USERS_FILE):
        default_users = {
            default_owner_key: {
                "display_username": DEFAULT_OWNER_USERNAME,
                "password": default_owner_hash,
                "is_admin": True,
                "credits": 999999,
                "guilds": [],
                "created": time.time(),
            }
        }
        save_users(default_users)
        return default_users
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or not data:
            data = {
                default_owner_key: {
                    "display_username": DEFAULT_OWNER_USERNAME,
                    "password": default_owner_hash,
                    "is_admin": True,
                    "credits": 999999,
                    "guilds": [],
                    "created": time.time(),
                }
            }
            save_users(data)
        return data
    except Exception:
        return {
            default_owner_key: {
                "display_username": DEFAULT_OWNER_USERNAME,
                "password": default_owner_hash,
                "is_admin": True,
                "credits": 999999,
                "guilds": [],
                "created": time.time(),
            }
        }


def save_users(users: dict):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2)


def _make_session_token() -> str:
    return secrets.token_urlsafe(32)


def _current_user(request):
    token = request.cookies.get("session")
    if not token or token not in _sessions:
        return None
    sess = dict(_sessions[token])
    sess["admin_unlocked"] = bool(sess.get("admin_unlocked", False))
    return sess


def save_team_file(clan_id: str, region: str, accounts: list, group_id: Optional[str] = None) -> str:
    gid = group_id or (str(clan_id) if str(clan_id).isdigit() else "main_squad")
    path = os.path.join(TEAMS_DIR, f"group_{gid}.json")
    data = {
        "clan_id": str(clan_id or ""),
        "region": str(region).upper(),
        "group_id": str(gid),
        "created_at": time.time(),
        "accounts": accounts,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return str(gid)


def load_all_team_files() -> list:
    teams = []
    if not os.path.exists(TEAMS_DIR):
        return teams
    for f in sorted(os.listdir(TEAMS_DIR)):
        if f.startswith("group_") and f.endswith(".json"):
            try:
                with open(os.path.join(TEAMS_DIR, f), "r", encoding="utf-8") as fp:
                    d = json.load(fp)
                    accs = d.get("accounts", [])
                    if isinstance(accs, list) and accs:
                        d["uids"] = [str(a.get("uid")) for a in accs if a.get("uid")]
                        d["account_ids"] = [str(a.get("account_id")) for a in accs if a.get("account_id")]
                        d["count"] = len(accs)
                        teams.append(d)
            except Exception:
                pass
    return teams


def _collect_existing_accounts() -> List[Dict[str, str]]:
    seen_uids = set()
    collected: List[Dict[str, str]] = []
    for team in load_all_team_files():
        for a in team.get("accounts", []):
            uid = str(a.get("uid", "")).strip()
            pwd = str(a.get("password", "")).strip()
            if uid and pwd and uid not in seen_uids:
                seen_uids.add(uid)
                collected.append({
                    "uid": uid,
                    "password": pwd,
                    "nickname": str(a.get("nickname") or f"BHX_{uid[-4:]}"),
                    "account_id": str(a.get("account_id") or uid),
                })
    if os.path.exists(ACCOUNTS_FILE):
        try:
            with open(ACCOUNTS_FILE, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, list):
                for a in raw:
                    if isinstance(a, dict):
                        uid = str(a.get("uid", "")).strip()
                        pwd = str(a.get("password", "")).strip()
                        if uid and pwd and uid not in seen_uids:
                            seen_uids.add(uid)
                            collected.append({
                                "uid": uid,
                                "password": pwd,
                                "nickname": str(a.get("nickname") or a.get("name") or f"BHX_{uid[-4:]}"),
                                "account_id": str(a.get("account_id") or uid),
                            })
        except Exception:
            pass
    return collected


async def _launch_bot_workers(accounts: List[Dict[str, str]], region: str, clan_id: str, group_id: str) -> None:
    if _engine_mod is not None:
        try:
            if clan_id and clan_id.isdigit():
                setattr(_engine_mod, "CLAN_ID", str(clan_id))
                setattr(_engine_mod, "AUTO_JOIN_CLAN", True)
            setattr(_engine_mod, "TEAM_BOTS", max(1, len(accounts)))
            setattr(_engine_mod, "TEAM_SIZE", max(1, len(accounts)))
        except Exception:
            pass

    for i, a in enumerate(accounts):
        uid_s = str(a["uid"]).strip()
        pwd_s = str(a["password"]).strip()
        if not uid_s or not pwd_s:
            continue
        old_task = bot_state.account_workers.get(uid_s)
        if old_task and not old_task.done():
            old_task.cancel()
        bot_state.toggle_pause(uid_s, False)
        acc_id_s = str(a.get("account_id") or uid_s)
        bot_state.register_account(
            uid=acc_id_s,
            nickname=str(a.get("nickname") or f"BHX_{uid_s[-4:]}"),
            region=region,
            level=2,
            exp=48,
            likes=0,
            auth_uid=uid_s,
            group_id=group_id,
            clan_id=str(clan_id or ""),
        )
        bot_state.update_status(acc_id_s, "CONNECTING", 0)
        task = asyncio.create_task(_start_guest_loop_safe(
            uid_s,
            pwd_s,
            region,
            clan_id if (clan_id and clan_id.isdigit()) else None,
            group_id,
        ))
        bot_state.account_workers[uid_s] = task
        bot_state.log(f"Bot {i+1}/{len(accounts)} started (UID: {uid_s})", "info")
        await asyncio.sleep(0.25)


async def run_push_accounts(region: str, clan_id: str, count: int = 4, group_id: Optional[str] = None):
    bot_state.creating = True
    bot_state.create_progress = []
    bot_state.create_meta = {
        "active": True,
        "step": 1,
        "done": 0,
        "total": count,
        "region": region,
        "clan_id": str(clan_id or ""),
        "started_at": time.time(),
        "stage_text": "Checking saved bots...",
    }

    def _prog(s: str):
        bot_state.create_progress.append(s)
        bot_state.create_meta["stage_text"] = str(s)
        m = re.search(r"(\d+)\s*/\s*(\d+)", str(s))
        if m:
            try:
                bot_state.create_meta["done"] = min(count, int(m.group(1)))
                bot_state.create_meta["step"] = 2
            except Exception:
                pass
        bot_state.log(s, "info")

    try:
        existing = _collect_existing_accounts()
        if len(existing) >= count:
            selected = existing[:count]
            gid = save_team_file(clan_id, region, selected, group_id=group_id)
            _prog(f"Reusing {len(selected)} saved bots (no extra bots created)")
            await _launch_bot_workers(selected, region, str(clan_id or ""), gid)
            return selected

        if AccountGenerator is None:
            _prog("AccountGenerator unavailable.")
            return []

        needed = max(0, count - len(existing))
        _prog(f"Generating {needed} new BHX bots on {region}...")
        loop = asyncio.get_running_loop()
        created = await loop.run_in_executor(
            None,
            lambda: AccountGenerator.generate_batch(
                count=needed,
                region=region,
                prefix="BHX",
                active_mode=True,
                callback=_prog,
            ),
        )
        combined = list(existing)
        seen = {str(x["uid"]) for x in combined}
        for c in (created or []):
            uid_c = str(c.get("uid", "")).strip()
            pwd_c = str(c.get("password", "")).strip()
            if uid_c and pwd_c and uid_c not in seen:
                seen.add(uid_c)
                combined.append({
                    "uid": uid_c,
                    "password": pwd_c,
                    "nickname": str(c.get("name") or c.get("nickname") or f"BHX_{uid_c[-4:]}"),
                    "account_id": str(c.get("account_id") or uid_c),
                })

        if not combined:
            _prog("No accounts available right now.")
            return []

        final_pool = combined[:count]
        gid = save_team_file(clan_id, region, final_pool, group_id=group_id)
        _prog(f"Saved Group {gid} ({len(final_pool)} bots)")
        await _launch_bot_workers(final_pool, region, str(clan_id or ""), gid)
        return final_pool
    except Exception as e:
        _prog(f"Push error: {e}")
        return []
    finally:
        bot_state.creating = False
        bot_state.create_meta["active"] = False


async def serve_index(request):
    path = os.path.join(TEMPLATES_DIR, "index.html")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return aiohttp.web.Response(text=f.read(), content_type="text/html")
    return aiohttp.web.Response(text="<h1>BHX CONTROL CENTER</h1><p>index.html not found</p>", content_type="text/html")


async def api_ping(request):
    return aiohttp.web.json_response({"pong": True, "app": "BHX BR RANK GLORY", "version": RELEASE_VERSION})


async def api_stats(request):
    accs = list(bot_state.accounts.values())
    actually_online = sum(
        1 for a in accs
        if not a.get("is_paused")
        and str(a.get("status", "")).upper() in ("ONLINE", "IN_MATCH", "SEARCHING", "IN_TEAM")
    )
    active_matches = sum(int(a.get("active_matches", 0) or 0) for a in accs) if bot_state.push_active else 0
    uptime = max(1, int(time.time() - bot_state.start_time))
    uptime_h = max(0.016, uptime / 3600.0)
    shown_glory = int(bot_state.session_glory_gained) if bot_state.push_active else 0

    data = {
        "accounts": accs,
        "logs": bot_state.logs[-150:],
        "total_accounts": len(accs),
        "total_online": actually_online if bot_state.push_active else 0,
        "total_matches": bot_state.total_matches if bot_state.push_active else 0,
        "total_matches_started": bot_state.matches_started if bot_state.push_active else 0,
        "total_active_matches": active_matches,
        "total_gained_exp": bot_state.total_exp_gained if bot_state.push_active else 0,
        "total_glory": shown_glory,
        "uptime": uptime,
        "exp_per_hour": int(bot_state.total_exp_gained / uptime_h) if bot_state.push_active else 0,
        "matches_per_hour": int(bot_state.matches_started / uptime_h) if bot_state.push_active else 0,
        "creating": bot_state.creating,
        "create_meta": bot_state.create_meta,
        "create_progress": bot_state.create_progress[-30:],
        "team_size": sum(len(ts["peers"]) for ts in _team_states.values() if isinstance(ts, dict) and "peers" in ts),
    }
    return aiohttp.web.Response(
        text=json.dumps(data, default=str, ensure_ascii=False),
        content_type="application/json",
        charset="utf-8",
    )


async def api_state(request):
    return aiohttp.web.json_response({
        "creating": bot_state.creating,
        "create_meta": bot_state.create_meta,
        "create_progress": bot_state.create_progress[-40:],
        "accounts": list(bot_state.accounts.values()),
        "team_groups": list(_team_states.keys()),
    })


async def api_progress(request):
    return aiohttp.web.json_response({
        "creating": bot_state.creating,
        "create_meta": bot_state.create_meta,
        "create_progress": bot_state.create_progress[-50:],
    })


async def api_logs_clear(request):
    bot_state.logs = []
    return aiohttp.web.json_response({"ok": True})


async def api_account_pause_all(request):
    try:
        accs = list(bot_state.accounts.keys())
        all_paused = all(bot_state.is_paused(u) for u in accs) if accs else False
        new_state = not all_paused
        for u in accs:
            bot_state.toggle_pause(u, new_state)
        if new_state:
            bot_state.push_active = False
            for t in list(bot_state.account_workers.values()):
                if t and not t.done():
                    t.cancel()
        return aiohttp.web.json_response({"status": "ok", "all_paused": new_state})
    except Exception as e:
        return aiohttp.web.json_response({"status": "error", "error": str(e)})


async def api_login(request):
    body = await request.json()
    u_raw = str(body.get("username", "")).strip()
    u = u_raw.lower()
    p = str(body.get("password", "")).strip()
    admin_key_input = str(body.get("admin_key", "")).strip()

    users = load_users()
    user_rec = users.get(u)
    if not user_rec or user_rec.get("password") != _hash_password(p):
        return aiohttp.web.json_response({"ok": False, "error": "Invalid username or password"})

    admin_unlocked = (admin_key_input == ADMIN_SECRET_KEY)
    tok = _make_session_token()
    display_name = user_rec.get("display_username") or u_raw
    _sessions[tok] = {
        "username": u,
        "display_username": display_name,
        "admin_unlocked": admin_unlocked,
    }
    resp = aiohttp.web.json_response({
        "ok": True,
        "username": display_name,
        "is_admin": admin_unlocked,
    })
    resp.set_cookie("session", tok, max_age=86400 * 7, httponly=True, samesite="Lax")
    return resp


async def api_logout(request):
    tok = request.cookies.get("session")
    if tok and tok in _sessions:
        del _sessions[tok]
    resp = aiohttp.web.json_response({"ok": True})
    resp.del_cookie("session")
    return resp


async def api_me(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not authenticated"})
    users = load_users()
    user_rec = users.get(s["username"], {})
    admin_unlocked = bool(s.get("admin_unlocked", False))
    return aiohttp.web.json_response({
        "ok": True,
        "username": user_rec.get("display_username") or s.get("display_username") or s["username"],
        "is_admin": admin_unlocked,
        "credits": user_rec.get("credits", 0),
        "guilds": user_rec.get("guilds", []),
    })


async def api_start_guild(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not logged in"})
    body = await request.json()
    mode = body.get("mode", 4)
    region = str(body.get("region", "IND")).upper()
    if region not in ("IND", "BD"):
        region = "IND"
    guild_id = str(body.get("clan_id") or body.get("guild_id", "")).strip()

    if bot_state.creating:
        return aiohttp.web.json_response({"ok": False, "error": "Push already in progress"})

    try:
        count = int(mode) if str(mode).lower() != "renewal" else 4
    except Exception:
        count = 4
    if count not in (4, 8, 12):
        count = 4

    bot_state.reset_for_new_push(region, guild_id, count)
    asyncio.create_task(run_push_accounts(region, guild_id, count))
    return aiohttp.web.json_response({"ok": True, "message": f"Started {count} Bots ({region})"})


async def api_change_password(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not logged in"}, status=401)
    if not s.get("admin_unlocked"):
        return aiohttp.web.json_response({"ok": False, "error": "Admin key required to change credentials"}, status=403)

    body = await request.json()
    old_pw = str(body.get("old_password", "")).strip()
    new_pw = str(body.get("new_password", "")).strip()
    new_user_raw = str(body.get("new_username", "")).strip()

    if not old_pw or not new_pw:
        return aiohttp.web.json_response({"ok": False, "error": "Current and new password required"})
    if len(new_pw) < 4:
        return aiohttp.web.json_response({"ok": False, "error": "New password must be at least 4 characters"})

    users = load_users()
    old_key = s["username"]
    u = users.get(old_key)
    if not u or u.get("password") != _hash_password(old_pw):
        return aiohttp.web.json_response({"ok": False, "error": "Incorrect current password"})

    target_display = new_user_raw if new_user_raw else (u.get("display_username") or old_key)
    target_key = target_display.lower()

    updated_rec = dict(u)
    updated_rec["display_username"] = target_display
    updated_rec["password"] = _hash_password(new_pw)
    updated_rec["is_admin"] = True

    if target_key != old_key:
        users.pop(old_key, None)
    users[target_key] = updated_rec
    save_users(users)

    tok = request.cookies.get("session")
    if tok and tok in _sessions:
        _sessions[tok]["username"] = target_key
        _sessions[tok]["display_username"] = target_display
        _sessions[tok]["admin_unlocked"] = True

    return aiohttp.web.json_response({"ok": True, "username": target_display, "is_admin": True})


async def api_teams(request):
    if not bot_state.push_active:
        return aiohttp.web.json_response({"ok": True, "teams": []})
    teams = load_all_team_files()
    enriched = []
    for t in teams:
        t_copy = dict(t)
        bots_live = []
        for a in t.get("accounts", []):
            auid = str(a.get("uid", ""))
            gid = str(a.get("account_id", "") or auid)
            live = bot_state.get_account(auid) or bot_state.get_account(gid)
            bots_live.append({
                "uid": str(live.get("uid") or gid),
                "auth_uid": auid,
                "nickname": live.get("nickname") or a.get("nickname") or f"BHX_{auid[-4:]}",
                "status": str(live.get("status") or "CONNECTING").upper(),
                "is_paused": bool(live.get("is_paused", False)),
                "active_matches": int(live.get("active_matches", 0) or 0),
                "matches_played": int(live.get("matches_played", 0) or 0),
                "level": int(live.get("level") or a.get("level") or 2),
                "gained_glory": 0,
            })
        t_copy["bots_live"] = bots_live
        t_copy["group_glory_gained"] = int(bot_state.session_glory_gained)
        enriched.append(t_copy)
    return aiohttp.web.json_response({"ok": True, "teams": enriched})


def create_web_app() -> aiohttp.web.Application:
    app = aiohttp.web.Application()
    app.router.add_get("/", serve_index)
    app.router.add_get("/index", serve_index)
    app.router.add_get("/login", serve_index)
    app.router.add_get("/dashboard", serve_index)
    if os.path.exists(ASSETS_DIR):
        app.router.add_static("/assets/", ASSETS_DIR, name="assets")
    app.router.add_get("/api/ping", api_ping)
    app.router.add_get("/api/stats", api_stats)
    app.router.add_get("/api/state", api_state)
    app.router.add_get("/api/progress", api_progress)
    app.router.add_post("/api/logs/clear", api_logs_clear)
    app.router.add_post("/api/account/pause_all", api_account_pause_all)
    app.router.add_get("/api/teams", api_teams)
    app.router.add_post("/api/auth/login", api_login)
    app.router.add_post("/api/auth/logout", api_logout)
    app.router.add_get("/api/auth/me", api_me)
    app.router.add_post("/api/user/start_guild", api_start_guild)
    app.router.add_post("/api/user/change_password", api_change_password)
    return app


async def run_web_server():
    load_users()
    app = create_web_app()
    runner = aiohttp.web.AppRunner(app)
    await runner.setup()
    site = aiohttp.web.TCPSite(runner, WEB_HOST, WEB_PORT)
    await site.start()
    print_success(f"BHX BR RANK GLORY Web Server running on http://{WEB_HOST}:{WEB_PORT}")
    while True:
        await asyncio.sleep(3600)


if __name__ == "__main__":
    try:
        asyncio.run(run_web_server())
    except KeyboardInterrupt:
        print_warning("BHX BR System stopped.")
