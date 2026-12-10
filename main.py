# -*- coding: utf-8 -*-
# ==============================================================================
#  BHX,@BhanuModz BR RANK GLORY — Master Web System & Core Automation
#  Brand: BHX | Mode: Battle Royale (BR Rank Glory) | Architecture: AIOHTTP Web
# ==============================================================================

import asyncio
import hashlib
import json
import os
import random
import re
import secrets
import sys
import time
import unicodedata
import warnings
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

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
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
import httpx

try:
    import infoClan_pb2
    _INFO_CLAN_PB_OK = True
except Exception:
    infoClan_pb2 = None
    _INFO_CLAN_PB_OK = False

try:
    from guest_generator import AccountGenerator
    _GUEST_GEN_OK = True
except Exception:
    AccountGenerator = None
    _GUEST_GEN_OK = False

# ==================== CONFIGURATION ====================
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_HOST = "0.0.0.0"
WEB_PORT = int(os.environ.get("PORT", os.environ.get("WEB_PORT", "20000")))
RELEASE_VERSION = "OB55"

ACCOUNTS_FILE = os.path.join(CURRENT_DIR, "accounts.json")
TOKEN_CACHE_FILE = os.path.join(CURRENT_DIR, "token_cache.json")
DEVICES_FILE = os.path.join(CURRENT_DIR, "devices.json")
GLORY_FILE = os.path.join(CURRENT_DIR, "glory.json")
CLAN_HISTORY_FILE = os.path.join(CURRENT_DIR, "clan_history.json")
USERS_FILE = os.path.join(CURRENT_DIR, "users.json")
COUPONS_FILE = os.path.join(CURRENT_DIR, "coupons.json")
NOTICES_FILE = os.path.join(CURRENT_DIR, "notices.json")
TEAMS_DIR = os.path.join(CURRENT_DIR, "teams")
TEMPLATES_DIR = os.path.join(CURRENT_DIR, "templates")
ASSETS_DIR = os.path.join(CURRENT_DIR, "assets")

os.makedirs(TEAMS_DIR, exist_ok=True)
os.makedirs(TEMPLATES_DIR, exist_ok=True)
os.makedirs(ASSETS_DIR, exist_ok=True)

TOKEN_CACHE_TTL = 3600
DEFAULT_OWNER_USERNAME = os.environ.get("BHX_OWNER_USER", "BHX-BOT")
DEFAULT_OWNER_PASSWORD = os.environ.get("BHX_OWNER_PASS", "Bhanu77")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", DEFAULT_OWNER_PASSWORD)

AES_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
AES_IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])

_sessions: Dict[str, dict] = {}
_team_states: Dict[str, dict] = {}
_global_match_counter: Dict[str, int] = {}
_global_match_lock = asyncio.Lock()


# ==================== TERMINAL OUTPUT & LOGGING ====================
class Colors:
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    RESET = "\033[0m"


class _NEO:
    R = "\033[0m"
    B = "\033[1m"
    CYAN = "\033[38;5;45m"
    VIOLET = "\033[38;5;208m"
    EMERALD = "\033[38;5;49m"
    GOLD = "\033[38;5;220m"
    AMBER = "\033[38;5;214m"
    CRIMSON = "\033[38;5;196m"
    ICE = "\033[38;5;255m"
    SLATE = "\033[38;5;242m"
    TEAL = "\033[38;5;43m"


_ANSI_RE = re.compile(r"\033\[[0-9;]*m")


def _ui_width(default: int = 60) -> int:
    try:
        import shutil as _sh
        cols = _sh.get_terminal_size((default + 4, 24)).columns
        return max(50, min(default, cols - 4))
    except Exception:
        return default


def _vis_len(text: str) -> int:
    clean = _ANSI_RE.sub("", str(text))
    w = 0
    for ch in clean:
        if ord(ch) >= 0x1F000 or unicodedata.east_asian_width(ch) in ("W", "F"):
            w += 2
        elif unicodedata.combining(ch):
            continue
        else:
            w += 1
    return w


def _clip_vis(text: str, max_w: int) -> str:
    if _vis_len(text) <= max_w:
        return text
    raw = _ANSI_RE.sub("", str(text))
    out, cur = [], 0
    for ch in raw:
        cw = 2 if (ord(ch) >= 0x1F000 or unicodedata.east_asian_width(ch) in ("W", "F")) else (0 if unicodedata.combining(ch) else 1)
        if cur + cw > max(1, max_w - 3):
            break
        out.append(ch)
        cur += cw
    return "".join(out) + "..."


def _print_mini_box(tag: str, msg: str, t: str, color: str):
    N = _NEO
    w = _ui_width(60)
    body_txt = _clip_vis(str(msg), w - 6)
    line_rule = "─" * max(6, w - _vis_len(tag) - len(t) - 10)
    print(
        f"  {color}┃{N.R} {color}{N.B}◆ {tag}{N.R} {N.SLATE}{line_rule} [{t}]{N.R}\n"
        f"  {color}┗━▸{N.R} {N.ICE}{body_txt}{N.R}",
        flush=True,
    )


def print_colored(text: str, color: str = Colors.WHITE):
    print(f"{color}{text}{Colors.RESET}", flush=True)


def print_success(text: str):
    print_colored(f"[BHX ✓] {text}", Colors.GREEN)


def print_error(text: str):
    print_colored(f"[BHX ✗] {text}", Colors.RED)


def print_warning(text: str):
    print_colored(f"[BHX !] {text}", Colors.YELLOW)


def print_info(text: str):
    print_colored(f"[BHX i] {text}", Colors.CYAN)


# ==================== BOT STATE ====================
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

    def log(self, msg: str, level: str = "info"):
        try:
            N = _NEO
            t = datetime.now().strftime("%H:%M:%S")
            s = str(msg)
            self.logs.append({"t": time.time(), "time": t, "message": s, "level": level})
            if len(self.logs) > 600:
                self.logs = self.logs[-600:]

            lvl = (level or "info").lower()
            up = s.upper()

            if "[MATCH FOUND]" in up:
                _print_mini_box("MATCH FOUND", s, t, N.GOLD)
            elif "[SEARCH]" in up:
                _print_mini_box("MATCHMAKING", s, t, N.CYAN)
            elif "COMPLETE" in up or "GLORY +" in up or "FINISHED NATURALLY" in up or "END CMD=" in up:
                _print_mini_box("MATCH DONE", s, t, N.EMERALD)
            elif "[SQUAD]" in up or "[TEAM]" in up or "FULL TEAM" in up:
                _print_mini_box("SQUAD", s, t, N.VIOLET)
            elif "[MATCH #" in up or "[ONLINE]" in up:
                _print_mini_box("LIVE", s, t, N.TEAL)
            else:
                if lvl in ("success", "ok"):
                    c, sym = N.EMERALD, "●"
                elif lvl == "error":
                    c, sym = N.CRIMSON, "✖"
                elif lvl in ("warning", "warn"):
                    c, sym = N.AMBER, "▲"
                else:
                    c, sym = N.CYAN, "▸"
                print(
                    f"  {N.SLATE}{t}{N.R} {c}{N.B}{sym}{N.R} {N.ICE}{s}{N.R}",
                    flush=True,
                )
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
        cur_status = prev_status if prev_status in ("PAUSED", "IN_MATCH", "SEARCHING", "IN_TEAM") else "ONLINE"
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
            "clan_id": clan_id or existing.get("clan_id"),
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
            self.accounts[key]["last_match_time"] = datetime.now().strftime("%H:%M:%S")
            self.accounts[key]["updated_at"] = time.time()

    def increment_match_started(self):
        self.matches_started += 1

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
            self.update_status(key, "ONLINE")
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

try:
    import br_engine as _br_engine_mod
except Exception as _br_imp_err:
    _br_engine_mod = None
    print_warning(f"[INIT] br_engine import warning: {_br_imp_err}")

if _br_engine_mod is not None:
    if callable(getattr(_br_engine_mod, "set_bot_state", None)):
        try:
            _br_engine_mod.set_bot_state(bot_state)
        except Exception as _sbs_err:
            print_warning(f"[INIT] set_bot_state warning: {_sbs_err}")
    elif hasattr(_br_engine_mod, "bot_state"):
        try:
            setattr(_br_engine_mod, "bot_state", bot_state)
        except Exception:
            pass


def _get_max_concurrent_matches() -> int:
    if _br_engine_mod is not None:
        try:
            return int(getattr(_br_engine_mod, "MAX_CONCURRENT_MATCHES", 0) or 0)
        except Exception:
            pass
    return 0


def _br_cache_get(uid: str) -> Optional[dict]:
    if _br_engine_mod is not None and callable(getattr(_br_engine_mod, "cache_get", None)):
        try:
            return _br_engine_mod.cache_get(uid)
        except Exception:
            pass
    return None


def _br_cache_set(uid: str, entry: dict) -> None:
    if _br_engine_mod is not None and callable(getattr(_br_engine_mod, "cache_set", None)):
        try:
            _br_engine_mod.cache_set(uid, entry)
        except Exception:
            pass


async def _start_guest_loop_safe(uid: str, pwd: str, region_override: str, clan_override: Optional[str], group_id: str) -> None:
    if _br_engine_mod is not None and callable(getattr(_br_engine_mod, "account_loop_guest", None)):
        await _br_engine_mod.account_loop_guest(
            uid,
            pwd,
            region_override=region_override,
            clan_override=clan_override,
            group_id=group_id,
        )
        return
    bot_state.log(f"⚠️ account_loop_guest unavailable for UID {uid}; keeping online status.", "warning")
    while not bot_state.is_paused(uid):
        bot_state.update_status(uid, "ONLINE", 0)
        await asyncio.sleep(5.0)
    bot_state.update_status(uid, "PAUSED", 0)


# ==================== GLORY PERSISTENCE ====================
def _load_glory() -> int:
    if os.path.exists(GLORY_FILE):
        try:
            with open(GLORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return int(data.get("glory", 0))
        except Exception:
            pass
    return 0


# ==================== USERS & OWNER CREDENTIALS ====================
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
    users = load_users()
    u_rec = users.get(sess.get("username", ""), {})
    sess["is_admin"] = bool(u_rec.get("is_admin", sess.get("is_admin", False)))
    return sess


# ==================== TEAMS STORAGE ====================
def save_team_file(clan_id: str, region: str, accounts: list, group_id: Optional[str] = None) -> str:
    gid = group_id or str(clan_id)
    path = os.path.join(TEAMS_DIR, f"group_{gid}.json")
    data = {
        "clan_id": str(clan_id),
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
    for f in os.listdir(TEAMS_DIR):
        if f.startswith("group_") and f.endswith(".json"):
            try:
                with open(os.path.join(TEAMS_DIR, f), "r", encoding="utf-8") as fp:
                    d = json.load(fp)
                    accs = d.get("accounts", [])
                    if accs:
                        d["uids"] = [str(a.get("uid")) for a in accs if a.get("uid")]
                        d["account_ids"] = [str(a.get("account_id")) for a in accs if a.get("account_id")]
                        d["count"] = len(accs)
                        teams.append(d)
            except Exception:
                pass
    return teams


# ==================== TOKEN CACHE ====================
_token_cache_memo: Dict[str, Any] = {}
_token_cache_memo_time: float = 0.0
_TOKEN_CACHE_MEMO_TTL = 30.0


def _json_serializer(obj):
    if isinstance(obj, (bytes, bytearray)):
        return {"__bytes_hex__": bytes(obj).hex()}
    raise TypeError(f"Type {type(obj)} not serializable")


def _json_deserializer(obj):
    if isinstance(obj, dict):
        if "__bytes_hex__" in obj and len(obj) == 1:
            try:
                return bytes.fromhex(obj["__bytes_hex__"])
            except Exception:
                return b""
        return {k: _json_deserializer(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_deserializer(x) for x in obj]
    return obj


def _load_token_cache() -> dict:
    global _token_cache_memo, _token_cache_memo_time
    now = time.time()
    if _token_cache_memo and (now - _token_cache_memo_time) < _TOKEN_CACHE_MEMO_TTL:
        return _token_cache_memo
    if os.path.exists(TOKEN_CACHE_FILE):
        try:
            with open(TOKEN_CACHE_FILE, "r", encoding="utf-8") as f:
                content = f.read().strip()
            if content:
                parsed = _json_deserializer(json.loads(content))
                if isinstance(parsed, dict):
                    _token_cache_memo = parsed
                    _token_cache_memo_time = now
                    return parsed
        except Exception:
            pass
    return {}


def _save_token_cache(cache: dict) -> None:
    global _token_cache_memo, _token_cache_memo_time
    try:
        tmp = TOKEN_CACHE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2, default=_json_serializer)
        os.replace(tmp, TOKEN_CACHE_FILE)
        _token_cache_memo = cache
        _token_cache_memo_time = time.time()
    except Exception:
        pass


def cache_get(uid: str) -> Optional[dict]:
    cache = _load_token_cache()
    entry = cache.get(str(uid))
    if not entry:
        return None
    ts = entry.get("cached_at") or entry.get("timestamp") or 0
    if time.time() - ts > TOKEN_CACHE_TTL:
        del cache[str(uid)]
        _save_token_cache(cache)
        return None
    if isinstance(entry.get("aes_ak"), str) and entry["aes_ak"]:
        try:
            entry["aes_ak"] = bytes.fromhex(entry["aes_ak"])
        except Exception:
            entry["aes_ak"] = AES_KEY
    if isinstance(entry.get("iv_i"), str) and entry["iv_i"]:
        try:
            entry["iv_i"] = bytes.fromhex(entry["iv_i"])
        except Exception:
            entry["iv_i"] = AES_IV
    return entry


def cache_set(uid: str, data: dict) -> None:
    cache = _load_token_cache()
    entry = dict(data)
    jitter = random.uniform(-TOKEN_CACHE_TTL * 0.20, TOKEN_CACHE_TTL * 0.20)
    now_t = time.time() + jitter
    entry["timestamp"] = now_t
    entry["cached_at"] = now_t
    cache[str(uid)] = entry
    _save_token_cache(cache)


# ==================== SQUAD CREATION ====================
async def create_four_accounts(region: str, clan_id: str, count: int = 4, password_prefix: str = "BHX",
                               owner_username: Optional[str] = None, group_id: Optional[str] = None):
    bot_state.creating = True
    bot_state.create_progress = []
    bot_state.create_meta = {
        "active": True,
        "step": 1,
        "done": 0,
        "total": count,
        "region": region,
        "clan_id": str(clan_id),
        "started_at": time.time(),
        "stage_text": f"Connecting to {region} guest service...",
    }

    def _prog(s: str):
        bot_state.create_progress.append(s)
        bot_state.create_meta["stage_text"] = str(s)
        low = str(s).lower()
        if any(k in low for k in ("generated", "active guest", "account ", "saving", "token")):
            bot_state.create_meta["step"] = max(2, bot_state.create_meta.get("step", 2))
        m = re.search(r"(\d+)\s*/\s*(\d+)", str(s))
        if m:
            try:
                bot_state.create_meta["done"] = min(count, int(m.group(1)))
                bot_state.create_meta["step"] = 2
            except Exception:
                pass
        bot_state.log(s, "info")

    try:
        if not _GUEST_GEN_OK or AccountGenerator is None:
            _prog("❌ AccountGenerator unavailable.")
            return []

        _prog(f"🚀 [BHX GENERATOR] Initializing Active Guest Generation ({count} bots, Region: {region})...")
        bot_state.create_meta["step"] = 2
        bot_state.create_meta["stage_text"] = f"Generating accounts · 0 of {count}"
        loop = asyncio.get_running_loop()

        accounts = await loop.run_in_executor(
            None,
            lambda: AccountGenerator.generate_batch(
                count=count,
                region=region,
                prefix="BHX",
                active_mode=True,
                callback=_prog,
            ),
        )

        if not accounts:
            _prog("❌ Account generation failed. Please try again.")
            bot_state.create_meta["active"] = False
            return []

        bot_state.create_meta["done"] = len(accounts)
        bot_state.create_meta["step"] = 3
        bot_state.create_meta["stage_text"] = f"Preparing group for clan {clan_id}..."

        team_accounts = [
            {
                "uid": str(a["uid"]),
                "password": str(a["password"]),
                "account_id": str(a.get("account_id", "")),
                "nickname": str(a.get("name", "")),
                "jwt_token": str(a.get("jwt_token") or a.get("token") or ""),
                "server_url": str(a.get("server_url") or ""),
                "functional_addrs": str(a.get("functional_addrs") or ""),
                "informational_addrs": str(a.get("informational_addrs") or ""),
                "server_time": int(a.get("server_time") or time.time()),
                "aes_ak": a.get("aes_ak", ""),
                "iv_i": a.get("iv_i", ""),
            }
            for a in accounts
        ]
        gid = save_team_file(clan_id, region, team_accounts, group_id=group_id)
        _prog(f"📦 [TEAM SAVED] Created Group {gid} ({len(accounts)} bots)")

        for a in accounts:
            uid_s = str(a["uid"])
            tok_val = a.get("jwt_token") or a.get("token")
            if not tok_val:
                continue
            ak_val = a.get("aes_ak")
            if isinstance(ak_val, str) and ak_val:
                try:
                    ak_val = bytes.fromhex(ak_val)
                except Exception:
                    ak_val = AES_KEY
            elif not isinstance(ak_val, (bytes, bytearray)):
                ak_val = AES_KEY

            iv_val = a.get("iv_i")
            if isinstance(iv_val, str) and iv_val:
                try:
                    iv_val = bytes.fromhex(iv_val)
                except Exception:
                    iv_val = AES_IV
            elif not isinstance(iv_val, (bytes, bytearray)):
                iv_val = AES_IV

            st_val = int(a.get("server_time") or time.time())

            entry = {
                "uid": uid_s,
                "password": str(a["password"]),
                "account_id": str(a.get("account_id") or uid_s),
                "nickname": str(a.get("name") or a.get("nickname") or f"BHX_{uid_s[-4:]}"),
                "region": region,
                "level": int(a.get("level", 2) or 2),
                "exp": int(a.get("exp", 48) or 48),
                "likes": 0,
                "token": tok_val,
                "server_url": a.get("server_url") or "https://clientbp.ppmainecoonghj.com",
                "functional_addrs": a.get("functional_addrs") or "202.81.106.94:39699",
                "informational_addrs": a.get("informational_addrs") or "202.81.106.13:39801",
                "access_token": a.get("access_token"),
                "auth_type": "guest",
                "auth_uid": uid_s,
                "auth_password": str(a["password"]),
                "release_version": "OB55",
                "client_version": "1.132.21",
                "aes_ak": ak_val,
                "iv_i": iv_val,
                "server_time": st_val,
            }
            _existing_c = _br_cache_get(uid_s) or cache_get(uid_s)
            if not entry.get("access_token") and isinstance(_existing_c, dict) and _existing_c.get("access_token"):
                entry["access_token"] = _existing_c["access_token"]
            if entry.get("access_token"):
                cache_set(uid_s, entry)
                _br_cache_set(uid_s, entry)

        _prog(f"⚡ Launching {len(accounts)} BR Glory bot workers into lobby...")
        for i, a in enumerate(accounts):
            uid_s = str(a["uid"])
            acc_id_s = str(a.get("account_id") or uid_s)
            bot_state.register_account(
                uid=acc_id_s,
                nickname=str(a.get("name") or a.get("nickname") or f"BHX_{uid_s[-4:]}"),
                region=region,
                level=int(a.get("level", 2) or 2),
                exp=int(a.get("exp", 48) or 48),
                likes=0,
                token=a.get("jwt_token") or a.get("token"),
                auth_uid=uid_s,
                group_id=gid,
                clan_id=str(clan_id),
            )
            bot_state.update_status(acc_id_s, "CONNECTING", 0)
            task = asyncio.create_task(_start_guest_loop_safe(
                uid_s,
                a["password"],
                region,
                clan_id or None,
                gid,
            ))
            bot_state.account_workers[uid_s] = task
            _prog(f"   ✓ Bot worker {i+1}/{len(accounts)} active (UID: {a['uid']})")
            await asyncio.sleep(0.2)

        bot_state.create_meta["stage_text"] = f"Group ready · {len(accounts)}/{count} bots live!"
        _prog(f"🎉 All {len(accounts)} BHX BR Rank Glory bots active & matchmaking!")
        return accounts

    except Exception as e:
        _prog(f"❌ Error during squad creation: {e}")
        return []
    finally:
        bot_state.creating = False
        bot_state.create_meta["active"] = False


# ==================== WEB HANDLERS & ROUTING ====================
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
    online = sum(
        1 for a in accs
        if not a.get("is_paused")
        and any(k in str(a.get("status", "")).upper() for k in ("ONLINE", "IN_MATCH", "SEARCHING", "IN_TEAM", "JOINING", "CONNECTING"))
    )
    active_matches = sum(int(a.get("active_matches", 0) or 0) for a in accs)
    uptime = max(1, int(time.time() - bot_state.start_time))
    uptime_h = max(0.016, uptime / 3600.0)
    clan_hist = _load_clan_history()
    teams_raw = load_all_team_files()
    clan_summaries = {}
    for cid in {str(t.get("clan_id") or "") for t in teams_raw if t.get("clan_id")}:
        ch = clan_hist.get(cid, {})
        latest = dict(_clan_info_cache.get(cid, {}).get("data") or ch.get("last_info") or {})
        if not latest:
            latest = {
                "clan_id": cid,
                "clan_name": f"Guild {cid}",
                "level": 1,
                "member_count": 0,
                "capacity": 55,
                "captain_uid": 0,
                "slogan": "",
                "total_glory": 0,
                "weekly_glory": 0,
                "initial_total_glory": 0,
                "initial_weekly_glory": 0,
                "total_gained": 0,
                "weekly_gained": 0,
                "history": [],
            }
        else:
            init_t = int(ch.get("initial_total_glory", latest.get("total_glory", 0)) or 0)
            init_w = int(ch.get("initial_weekly_glory", latest.get("weekly_glory", 0)) or 0)
            cur_t = int(latest.get("total_glory", 0) or 0)
            cur_w = int(latest.get("weekly_glory", 0) or 0)
            latest["initial_total_glory"] = init_t
            latest["initial_weekly_glory"] = init_w
            latest["total_gained"] = max(0, cur_t - init_t)
            latest["weekly_gained"] = max(0, cur_w - init_w)
            latest["history"] = ch.get("history", [])[-40:]
        clan_summaries[cid] = latest

    data = {
        "accounts": accs,
        "logs": bot_state.logs[-150:],
        "total_accounts": len(accs),
        "total_online": online,
        "total_matches": bot_state.total_matches,
        "total_matches_started": bot_state.matches_started,
        "total_active_matches": active_matches,
        "total_gained_exp": bot_state.total_exp_gained,
        "total_glory": _load_glory(),
        "uptime": uptime,
        "exp_per_hour": int(bot_state.total_exp_gained / uptime_h),
        "matches_per_hour": int(bot_state.matches_started / uptime_h),
        "creating": bot_state.creating,
        "create_meta": bot_state.create_meta,
        "create_progress": bot_state.create_progress[-30:],
        "team_size": sum(len(ts["peers"]) for ts in _team_states.values() if isinstance(ts, dict) and "peers" in ts),
        "max_concurrent_matches": _get_max_concurrent_matches(),
        "clans": clan_summaries,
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
        return aiohttp.web.json_response({"status": "ok", "all_paused": new_state})
    except Exception as e:
        return aiohttp.web.json_response({"status": "error", "error": str(e)})


async def api_login(request):
    body = await request.json()
    u_raw = str(body.get("username", "")).strip()
    u = u_raw.lower()
    p = str(body.get("password", "")).strip()
    users = load_users()
    user_rec = users.get(u)
    if not user_rec or user_rec.get("password") != _hash_password(p):
        return aiohttp.web.json_response({"ok": False, "error": "Invalid username or password"})
    tok = _make_session_token()
    is_admin = bool(user_rec.get("is_admin", False))
    display_name = user_rec.get("display_username") or u_raw
    _sessions[tok] = {"username": u, "display_username": display_name, "is_admin": is_admin}
    resp = aiohttp.web.json_response({"ok": True, "username": display_name, "is_admin": is_admin})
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
    is_admin = bool(s.get("is_admin", False))
    return aiohttp.web.json_response({
        "ok": True,
        "username": user_rec.get("display_username") or s.get("display_username") or s["username"],
        "is_admin": is_admin,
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
        return aiohttp.web.json_response({"ok": False, "error": "Push / Squad creation already in progress"})

    users = load_users()
    u = users.get(s["username"])

    if str(mode).lower() == "renewal":
        existing_teams = load_all_team_files()
        restarted = 0
        for team in existing_teams:
            if guild_id and str(team.get("clan_id", "")) != guild_id:
                continue
            gid = str(team.get("group_id") or team.get("clan_id") or "default")
            t_reg = str(team.get("region") or region).upper()
            t_clan = str(team.get("clan_id") or guild_id or "")
            for a in team.get("accounts", []):
                uid = str(a.get("uid", "")).strip()
                pwd = str(a.get("password", "")).strip()
                if uid and pwd:
                    if uid in bot_state.account_workers and not bot_state.account_workers[uid].done():
                        bot_state.account_workers[uid].cancel()
                    bot_state.toggle_pause(uid, False)
                    task = asyncio.create_task(_start_guest_loop_safe(
                        uid,
                        pwd,
                        t_reg,
                        t_clan or None,
                        gid,
                    ))
                    bot_state.account_workers[uid] = task
                    restarted += 1
        bot_state.log(f"♻️ Renewal triggered ({restarted} bot(s)) on {region}", "success")
        return aiohttp.web.json_response({"ok": True, "message": f"Renewal started for {restarted} bot(s) ({region})"})

    try:
        count = int(mode)
    except Exception:
        count = 4
    if count not in (4, 8, 12):
        count = 4

    if u is not None:
        u.setdefault("guilds", []).append({
            "guild_id": guild_id or "AUTO",
            "clan_id": guild_id or "AUTO",
            "count": count,
            "region": region,
            "at": time.time(),
        })
        save_users(users)

    asyncio.create_task(create_four_accounts(region, guild_id, count, "BHX", owner_username=s["username"]))
    return aiohttp.web.json_response({"ok": True, "message": f"Started {count} Bots ({region})"})


async def api_change_password(request):
    s = _current_user(request)
    if not s:
        return aiohttp.web.json_response({"ok": False, "error": "Not logged in"}, status=401)
    if not s.get("is_admin"):
        return aiohttp.web.json_response({"ok": False, "error": "Only Admin can change username or password"}, status=403)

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
    if not u or not u.get("is_admin") or u.get("password") != _hash_password(old_pw):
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
        _sessions[tok]["is_admin"] = True

    return aiohttp.web.json_response({"ok": True, "username": target_display, "is_admin": True})


_clan_info_cache: Dict[str, dict] = {}
_CLAN_CACHE_TTL = 10.0


async def _fast_refresh_clan_for_uid(uid: str):
    try:
        acc = bot_state.get_account(uid)
        cid = str(acc.get("clan_id") or "")
        reg = str(acc.get("region") or "IND").upper()
        if cid and cid.isdigit():
            await fetch_clan_info_live(cid, region=reg, force=True)
    except Exception:
        pass


bot_state.on_match_complete_cb = _fast_refresh_clan_for_uid


def _load_clan_history() -> dict:
    if os.path.exists(CLAN_HISTORY_FILE):
        try:
            with open(CLAN_HISTORY_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                return d if isinstance(d, dict) else {}
        except Exception:
            pass
    return {}


def _save_clan_history(data: dict) -> None:
    try:
        tmp = CLAN_HISTORY_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, CLAN_HISTORY_FILE)
    except Exception:
        pass


def _pick_clan_auth(region: str = "IND") -> Tuple[str, str]:
    reg = str(region or "IND").upper()
    default_url = "https://client.ind.freefiremobile.com" if reg == "IND" else (
        "https://client.us.freefiremobile.com" if reg in ("BR", "US", "NA") else "https://clientbp.ppmainecoonghj.com"
    )
    for src in (list(bot_state.account_credentials.values()), list(_load_token_cache().values())):
        for item in src:
            if not isinstance(item, dict):
                continue
            tok = item.get("token") or item.get("jwt_token")
            if tok:
                srv = item.get("server_url") or default_url
                return str(tok), str(srv).rstrip("/")
    for acc in bot_state.accounts.values():
        tok = acc.get("token")
        if tok:
            return str(tok), default_url
    return "", default_url


async def fetch_clan_info_live(clan_id: str, region: str = "IND", force: bool = False) -> dict:
    cid = str(clan_id or "").strip()
    if not cid or not cid.isdigit():
        return {"ok": False, "clan_id": cid, "clan_name": f"Guild {cid}"}

    now = time.time()
    cached = _clan_info_cache.get(cid)
    if not force and cached and (now - cached.get("ts", 0)) < _CLAN_CACHE_TTL:
        return cached["data"]

    hist = _load_clan_history()
    ch = hist.setdefault(cid, {
        "initial_total_glory": None,
        "initial_weekly_glory": None,
        "started_at": now,
        "history": [],
        "last_info": {},
    })

    info_res: Dict[str, Any] = {}
    member_glory_map: Dict[str, int] = {}
    tok, base_url = _pick_clan_auth(region)
    if tok and _INFO_CLAN_PB_OK and infoClan_pb2 is not None:
        try:
            req_msg = infoClan_pb2.GuildReq()
            req_msg.guildId = int(cid)
            req_msg.garena = 1
            payload = AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(req_msg.SerializeToString(), AES.block_size))
            hdrs = {
                "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
                "Accept": "*/*",
                "Accept-Encoding": "deflate, gzip",
                "Authorization": f"Bearer {tok}",
                "Content-Type": "application/x-www-form-urlencoded",
                "X-GA": "v1 1",
                "X-GA-SV": str(int(now)),
                "ReleaseVersion": RELEASE_VERSION,
                "X-Unity-Version": "2018.4.12f1",
                "Host": base_url.replace("https://", "").replace("http://", "").split("/")[0],
            }
            async with httpx.AsyncClient(timeout=8.0, verify=False) as hc:
                r = await hc.post(f"{base_url}/GetClanMainPageInfo", headers=hdrs, content=payload)
                if r.status_code == 200 and r.content and len(r.content) >= 10:
                    resp_pb = infoClan_pb2.GuildInfoResponse()
                    resp_pb.ParseFromString(r.content)
                    gi = resp_pb.guildInfo
                    if gi and (gi.clanName or gi.clanId):
                        info_res = {
                            "clan_id": str(gi.clanId or cid),
                            "clan_name": str(gi.clanName or f"Guild {cid}"),
                            "captain_uid": int(gi.captainUid or 0),
                            "level": int(gi.clanLevel or 1),
                            "capacity": int(gi.capacity or 55),
                            "member_count": int(gi.memberNum or 0),
                            "slogan": str(gi.slogan or gi.description or ""),
                            "region": str(gi.region or region or "IND"),
                            "honor_points": int(gi.honorPoints or 0),
                            "total_glory": int(gi.totalActivity or 0),
                            "weekly_glory": int(gi.weeklyActivity or 0),
                            "next_reward_at": int(resp_pb.nextRewardAt or 0),
                        }
                try:
                    rm = await hc.post(f"{base_url}/GetClanMembers", headers=hdrs, content=payload)
                    if rm.status_code == 200 and rm.content and len(rm.content) >= 10:
                        m_pb = infoClan_pb2.GuildInfoResponse()
                        m_pb.ParseFromString(rm.content)
                        for m in m_pb.members:
                            muid = str(getattr(m.basicInfo, "uid", 0) or 0)
                            if muid and muid != "0":
                                member_glory_map[muid] = int(getattr(m, "weeklyActivity", 0) or getattr(m, "contribution", 0) or 0)
                except Exception:
                    pass
        except Exception:
            pass

    if not info_res:
        info_res = dict(ch.get("last_info") or {})
        info_res.setdefault("clan_id", cid)
        info_res.setdefault("clan_name", f"Guild {cid}")
        info_res.setdefault("captain_uid", 0)
        info_res.setdefault("level", 1)
        info_res.setdefault("capacity", 55)
        info_res.setdefault("member_count", 0)
        info_res.setdefault("slogan", "")
        info_res.setdefault("region", str(region or "IND").upper())
        info_res.setdefault("honor_points", 0)
        info_res.setdefault("total_glory", 0)
        info_res.setdefault("weekly_glory", 0)
        info_res.setdefault("next_reward_at", 0)

    cur_t = int(info_res.get("total_glory", 0) or 0)
    cur_w = int(info_res.get("weekly_glory", 0) or 0)

    if ch.get("initial_total_glory") is None and cur_t > 0:
        ch["initial_total_glory"] = cur_t
    if ch.get("initial_weekly_glory") is None or (cur_w > 0 and cur_w < int(ch.get("initial_weekly_glory") or 0)):
        ch["initial_weekly_glory"] = cur_w

    init_t = int(ch.get("initial_total_glory") or 0)
    init_w = int(ch.get("initial_weekly_glory") or 0)
    total_gained = max(0, cur_t - init_t)
    weekly_gained = max(0, cur_w - init_w)

    pts = list(ch.get("history") or [])
    last_pt = pts[-1] if pts else None
    should_append = (
        last_pt is None
        or (now - float(last_pt.get("t", 0))) >= 45
        or last_pt.get("weekly_glory") != cur_w
        or last_pt.get("total_glory") != cur_t
    )
    if should_append:
        pts.append({
            "t": int(now),
            "time": datetime.now().strftime("%H:%M"),
            "total_glory": cur_t,
            "weekly_glory": cur_w,
            "weekly_gained": weekly_gained,
            "total_gained": total_gained,
        })
        if len(pts) > 40:
            pts = pts[-40:]
    ch["history"] = pts
    ch["last_info"] = info_res
    if member_glory_map:
        ch["member_glory"] = member_glory_map
        init_mg = ch.setdefault("initial_member_glory", {})
        for muid, mval in member_glory_map.items():
            if muid not in init_mg or (mval > 0 and init_mg.get(muid, 0) == 0):
                init_mg[muid] = int(mval)
    hist[cid] = ch
    _save_clan_history(hist)

    out = {
        "ok": True,
        **info_res,
        "initial_total_glory": init_t,
        "initial_weekly_glory": init_w,
        "total_gained": total_gained,
        "weekly_gained": weekly_gained,
        "history": pts,
        "member_glory": ch.get("member_glory", {}),
        "updated_at": int(now),
    }
    _clan_info_cache[cid] = {"ts": now, "data": out}
    return out


async def api_teams(request):
    teams = load_all_team_files()
    hist = _load_clan_history()
    now = time.time()
    enriched = []
    stale_clans = set()
    for t in teams:
        t_copy = dict(t)
        cid = str(t.get("clan_id") or "")
        reg = str(t.get("region") or "IND").upper()
        cached_c = _clan_info_cache.get(cid)
        if cid and (not cached_c or (now - cached_c.get("ts", 0)) >= _CLAN_CACHE_TTL):
            stale_clans.add((cid, reg))
        c_data = dict((cached_c or {}).get("data") or hist.get(cid, {}).get("last_info") or {})
        ch_rec = hist.get(cid, {})
        member_glory_map = ch_rec.get("member_glory", {})
        init_member_glory_map = ch_rec.get("initial_member_glory", {})

        bots_live = []
        active_list = []
        played_list = []
        total_exp_gained = 0
        group_member_glory = 0
        group_member_gained = 0
        alive = 0
        for a in t.get("accounts", []):
            auid = str(a.get("uid", ""))
            gid = str(a.get("account_id", "") or auid)
            live = bot_state.get_account(auid) or bot_state.get_account(gid)
            st = str(live.get("status") or "CONNECTING").upper()
            paused = bool(live.get("is_paused") or st == "PAUSED")
            am = int(live.get("active_matches", 0) or 0)
            mp = int(live.get("matches_played", live.get("matches", 0)) or 0)
            gx = int(live.get("gained_exp", 0) or 0)
            mg = int(member_glory_map.get(gid) or member_glory_map.get(auid) or 0)
            img = int(init_member_glory_map.get(gid) or init_member_glory_map.get(auid) or 0)
            mg_gain = max(0, mg - img) if img > 0 else mg
            group_member_glory += mg
            group_member_gained += mg_gain
            if not paused and any(k in st for k in ("ONLINE", "IN_MATCH", "SEARCHING", "IN_TEAM", "JOINING", "CONNECTING")):
                alive += 1
            active_list.append(am)
            played_list.append(mp)
            total_exp_gained += gx
            bots_live.append({
                "uid": str(live.get("uid") or gid),
                "auth_uid": auid,
                "nickname": live.get("nickname") or a.get("nickname") or f"BHX_{auid[-4:]}",
                "status": st,
                "is_paused": paused,
                "active_matches": am,
                "matches_played": mp,
                "level": int(live.get("level") or a.get("level") or 2),
                "exp": int(live.get("exp") or a.get("exp") or 48),
                "gained_exp": gx,
                "clan_glory": mg,
                "gained_glory": mg_gain,
                "last_match_time": live.get("last_match_time") or "Ready",
            })

        active_matches = max(active_list) if active_list else 0
        matches_played = max(played_list) if played_list else 0

        cur_t = int(c_data.get("total_glory", 0) or 0)
        cur_w = int(c_data.get("weekly_glory", 0) or 0)
        init_t = int(ch_rec.get("initial_total_glory", cur_t) or 0)
        init_w = int(ch_rec.get("initial_weekly_glory", cur_w) or 0)
        c_summary = {
            "clan_id": cid,
            "clan_name": c_data.get("clan_name") or f"Guild {cid}",
            "level": int(c_data.get("level", 1) or 1),
            "slogan": str(c_data.get("slogan") or ""),
            "captain_uid": int(c_data.get("captain_uid", 0) or 0),
            "member_count": int(c_data.get("member_count", 0) or 0),
            "capacity": int(c_data.get("capacity", 55) or 55),
            "region": str(c_data.get("region") or reg),
            "total_glory": cur_t,
            "weekly_glory": cur_w,
            "initial_total_glory": init_t,
            "initial_weekly_glory": init_w,
            "total_gained": max(0, cur_t - init_t),
            "weekly_gained": max(0, cur_w - init_w),
            "history": ch_rec.get("history", [])[-40:],
        }

        t_copy["clan_name"] = c_summary["clan_name"]
        t_copy["clan_info"] = c_summary
        t_copy["group_glory"] = group_member_glory if group_member_glory > 0 else (total_exp_gained + matches_played * 40)
        t_copy["group_glory_gained"] = group_member_gained
        t_copy["bots_live"] = bots_live
        t_copy["alive_bots"] = alive
        t_copy["active_matches"] = active_matches
        t_copy["matches_played"] = matches_played
        t_copy["total_gained_exp"] = total_exp_gained
        t_copy["uptime_seconds"] = max(1, int(now - max(float(t.get("created_at") or bot_state.start_time), bot_state.start_time)))
        enriched.append(t_copy)

    for cid, reg in stale_clans:
        try:
            asyncio.create_task(fetch_clan_info_live(cid, region=reg))
        except Exception:
            pass
    return aiohttp.web.json_response({"ok": True, "teams": enriched, "max_concurrent_matches": _get_max_concurrent_matches()})


# ==================== WEB APPLICATION INITIALIZATION ====================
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


async def _load_and_start_existing_bots() -> int:
    started = 0
    existing_teams = load_all_team_files()
    if existing_teams:
        print_info(f"Auto-loading {len(existing_teams)} squad team(s) from {TEAMS_DIR}...")
        for team in existing_teams:
            gid = team.get("group_id", "default")
            reg = team.get("region", "IND")
            clan = team.get("clan_id", "")
            for a in team.get("accounts", []):
                uid = str(a.get("uid", "")).strip()
                pwd = str(a.get("password", "")).strip()
                if uid and pwd and uid not in bot_state.account_workers:
                    ak_val = a.get("aes_ak")
                    if isinstance(ak_val, str) and ak_val:
                        try:
                            ak_val = bytes.fromhex(ak_val)
                        except Exception:
                            ak_val = AES_KEY
                    elif not isinstance(ak_val, (bytes, bytearray)):
                        ak_val = AES_KEY

                    iv_val = a.get("iv_i")
                    if isinstance(iv_val, str) and iv_val:
                        try:
                            iv_val = bytes.fromhex(iv_val)
                        except Exception:
                            iv_val = AES_IV
                    elif not isinstance(iv_val, (bytes, bytearray)):
                        iv_val = AES_IV

                    st_val = int(a.get("server_time") or time.time())
                    tok_val = a.get("jwt_token") or a.get("token")

                    cached_entry = {
                        "uid": uid,
                        "password": pwd,
                        "account_id": str(a.get("account_id") or uid),
                        "nickname": str(a.get("nickname") or f"BHX_{uid[-4:]}"),
                        "region": reg,
                        "level": int(a.get("level", 2) or 2),
                        "exp": int(a.get("exp", 48) or 48),
                        "likes": 0,
                        "token": tok_val,
                        "server_url": a.get("server_url") or "https://clientbp.ppmainecoonghj.com",
                        "functional_addrs": a.get("functional_addrs") or "202.81.106.94:39699",
                        "informational_addrs": a.get("informational_addrs") or "202.81.106.13:39801",
                        "access_token": a.get("access_token"),
                        "auth_type": "guest",
                        "auth_uid": uid,
                        "auth_password": pwd,
                        "release_version": RELEASE_VERSION,
                        "client_version": "1.132.21",
                        "aes_ak": ak_val,
                        "iv_i": iv_val,
                        "server_time": st_val,
                    }
                    _existing_c = _br_cache_get(uid) or cache_get(uid)
                    if not cached_entry.get("access_token") and isinstance(_existing_c, dict) and _existing_c.get("access_token"):
                        cached_entry["access_token"] = _existing_c["access_token"]
                    if tok_val and cached_entry.get("access_token"):
                        cache_set(uid, cached_entry)
                        _br_cache_set(uid, cached_entry)
                    bot_state.register_account(
                        uid=str(cached_entry["account_id"]),
                        nickname=cached_entry["nickname"],
                        region=reg,
                        level=cached_entry["level"],
                        exp=cached_entry["exp"],
                        likes=0,
                        token=tok_val,
                        auth_uid=uid,
                        group_id=gid,
                        clan_id=str(clan),
                    )
                    bot_state.update_status(str(cached_entry["account_id"]), "CONNECTING", 0)

                    task = asyncio.create_task(_start_guest_loop_safe(
                        uid,
                        pwd,
                        reg,
                        clan or None,
                        gid,
                    ))
                    bot_state.account_workers[uid] = task
                    started += 1
                    print_success(f"Loaded squad bot UID: {uid} | Group: {gid} | Clan: {clan}")
                    await asyncio.sleep(0.2)

    if started == 0 and os.path.exists(ACCOUNTS_FILE):
        try:
            with open(ACCOUNTS_FILE, "r", encoding="utf-8") as f:
                raw_accs = json.load(f) or []
            if isinstance(raw_accs, list) and raw_accs:
                print_info(f"Auto-loading {len(raw_accs)} account(s) from {ACCOUNTS_FILE}...")
                for idx, a in enumerate(raw_accs):
                    if not isinstance(a, dict):
                        continue
                    uid = str(a.get("uid", "")).strip()
                    pwd = str(a.get("password", "")).strip()
                    if not uid or not pwd or uid in bot_state.account_workers:
                        continue
                    reg = str(a.get("region") or "IND").upper()
                    clan = str(a.get("clan_id") or "").strip()
                    gid = f"squad_{(idx // 4) + 1}"
                    task = asyncio.create_task(_start_guest_loop_safe(
                        uid,
                        pwd,
                        reg,
                        clan or None,
                        gid,
                    ))
                    bot_state.account_workers[uid] = task
                    started += 1
                    print_success(f"Loaded bot UID: {uid} | Group: {gid}")
                    await asyncio.sleep(0.2)
        except Exception as e:
            print_error(f"Failed loading {ACCOUNTS_FILE}: {e}")

    return started


async def run_web_server():
    load_users()
    app = create_web_app()
    runner = aiohttp.web.AppRunner(app)
    await runner.setup()
    site = aiohttp.web.TCPSite(runner, WEB_HOST, WEB_PORT)
    await site.start()
    print_success(f"BHX BR RANK GLORY Web Server running on http://{WEB_HOST}:{WEB_PORT}")
    await _load_and_start_existing_bots()
    while True:
        await asyncio.sleep(3600)


if __name__ == "__main__":
    try:
        asyncio.run(run_web_server())
    except KeyboardInterrupt:
        print_warning("BHX BR System stopped.")
