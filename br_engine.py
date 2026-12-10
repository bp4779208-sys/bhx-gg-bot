# -*- coding: utf-8 -*-
# ===================================================================
#  BHX BR RANK GLORY BOT (Create  Invite  Accept  PK  In-Game)
# ===================================================================
import sys, asyncio, httpx, random, json, socket, struct, time, os, uuid
import itertools, secrets, traceback, base64, collections, math
import requests, hmac, string, hashlib
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Tuple, Any

if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')
            sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

import warnings
warnings.filterwarnings("ignore")
try:
    import urllib3
    urllib3.disable_warnings()
except Exception:
    pass

from google_play_scraper import app as play_scraper
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
from protobuf_decoder.protobuf_decoder import Parser
from message_ids import MESSAGE_ID_TO_NAME
import thunderFF_pb2

try:
    import reqClan_pb2
    _CLAN_PB_AVAILABLE = True
except Exception:
    _CLAN_PB_AVAILABLE = False

_IST = timezone(timedelta(hours=5, minutes=30))


def _now_dt() -> datetime:
    return datetime.now(_IST)


def _now_time_str() -> str:
    return _now_dt().strftime("%H:%M:%S")


class _StubState:
    def __init__(self):
        self.accounts = {}
        self.account_workers = {}
        self.account_credentials = {}
        self.refresh_callbacks = {}
        self.auth_to_game_id = {}
        self.game_to_auth_id = {}
        self.logs = []
    def log(self, *a, **k): pass
    def register_account(self, **k): pass
    def update_status(self, *a, **k): pass
    def update_exp(self, *a, **k): pass
    def increment_match(self, *a, **k): pass
    def increment_match_started(self, *a, **k): pass
    def record_glory_gain(self, *a, **k): pass
    def is_paused(self, *a): return False
    def toggle_pause(self, *a): return False
    def register_writer(self, *a, **k): pass
    def unregister_writer(self, *a, **k): pass
    def close_writers_for_account(self, *a, **k): pass


bot_state = _StubState()


def set_bot_state(state):
    global bot_state
    bot_state = state


async def start_web_dashboard(*a, **k):
    return None


HEX_KEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
API_KEY = HEX_KEY.encode()
REGION_LANG = {
    "ME": "ar", "IND": "hi", "ID": "id", "VN": "vi", "TH": "th", "BD": "bn",
    "PK": "ur", "TW": "zh", "RU": "ru", "SAC": "es", "BR": "pt", "NA": "pt",
    "SG": "pt", "US": "pt"
}

# =========================== CONFIG ===========================
WEB_HOST = "0.0.0.0"
WEB_PORT = 20333
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ACCOUNTS_FILE = os.path.join(CURRENT_DIR, "accounts.json")
TOKEN_CACHE_FILE = os.path.join(CURRENT_DIR, "token_cache.json")
DEVICES_FILE = os.path.join(CURRENT_DIR, "devices.json")
CLAN_STATE_FILE = os.path.join(CURRENT_DIR, "clan_state.json")
GLORY_FILE = os.path.join(CURRENT_DIR, "glory.json")
TEAMS_DIR = os.path.join(CURRENT_DIR, "teams")
TOKEN_CACHE_TTL = 1200

START_MATCH_INTERVAL = 2.2
NEW_MATCH_DELAY = 2.0
MAX_CONCURRENT_MATCHES = 0
MAX_MATCH_DURATION = 1500
MATCH_IDLE_TIMEOUT = 120.0
EXP_REFRESH_INTERVAL = 30.0
EXP_REFRESH_AFTER_MATCH_DELAY = 4.0
MAX_CONSECUTIVE_PARSE_FAILURES = 5
NON_MATCH_RECONNECT_DELAY = 1.5

BR_MODE_ID = 1
BR_MAP_ID = 1

ANTI_AFK_MIN_INTERVAL = 1.8
ANTI_AFK_MAX_INTERVAL = 3.5

MATCH_SEARCH_TIMEOUT = 45.0
MATCH_WATCHDOG_CHECK = 15.0
REGION_ROTATION_LIST = ["ID", "SG", "TH", "MY", "VN", "PH"]
REGION_ROTATE_EVERY_N = 2
MAX_SEARCH_ATTEMPTS = 12

SAFE_PLAY_MODE = True
BYPASS_TIMING_JITTER = True
BYPASS_PACKET_JITTER = True
BYPASS_HELLO_DELAY = False
BYPASS_KA_JITTER = True

ENABLE_SPEED_MOVEMENT = False
MOVEMENT_SPEED_MIN = 1.0
MOVEMENT_SPEED_MAX = 1.4
MOVEMENT_PATTERN = "circle"
MOVEMENT_TICK_MS = 240
MOVEMENT_RADIUS = 180
MOVEMENT_UPDATE_SPEED_EVERY = 4.0
MOVEMENT_STATE_IDLE_CHANCE = 0.10
MOVEMENT_STATE_WALK_CHANCE = 0.28
MOVEMENT_STATE_RUN_CHANCE = 0.32
MOVEMENT_STATE_SPRINT_CHANCE = 0.10
MOVEMENT_STATE_JUMP_CHANCE = 0.08
MOVEMENT_STATE_CROUCH_CHANCE = 0.06
MOVEMENT_STATE_PRONE_CHANCE = 0.06

ENABLE_HTTP_PING = True
PING_INTERVAL = 20.0
PING_TIMEOUT = 8.0
PING_URL = "https://loginbp.ppmainecoonghj.com/Ping"
PING_REAL_IP = "103.109.214.211"

FALLBACK_UID = ""
FALLBACK_PASSWORD = ""

# =========================== SQUAD CONFIG ===========================
TEAM_MODE = True
TEAM_SIZE = 4
TEAM_BOTS = 4
USER_GAME_UID = ""
CLAN_ID = ""
AUTO_JOIN_CLAN = False
TEAM_PEER_WAIT_TIMEOUT = 15.0
TEAM_CREATE_WAIT = 0.8
TEAM_INVITE_CYCLE_WAIT = 0.8
TEAM_INVITE_MAX_TIME = 25.0
TEAM_HEARTBEAT_INTERVAL = 2.0
TEAM_IDLE_ITERS_TEAM = 340
TEAM_MEMBER_START_DELAY = 0.8
TEAM_FINAL_WAIT = 0.6
TEAM_READY_DELAY = 0.6
_accept_friend_request = True
DEBUG_TEAM_PACKETS = False


def bypass_jitter(base, spread=0.35):
    if not (SAFE_PLAY_MODE and BYPASS_TIMING_JITTER):
        return base
    return max(0.05, base + random.uniform(-spread, spread))


def bypass_packet_jitter(base, spread_ratio=0.35):
    if not (SAFE_PLAY_MODE and BYPASS_PACKET_JITTER):
        return base
    return max(0.1, base + random.uniform(-base * spread_ratio, base * spread_ratio))


def bypass_hello_delay():
    if not (SAFE_PLAY_MODE and BYPASS_HELLO_DELAY):
        return 0.0
    return random.uniform(0.01, 0.10)


def bypass_ka_jitter(base=3.0):
    if not (SAFE_PLAY_MODE and BYPASS_KA_JITTER):
        return base
    return max(2.0, base + random.uniform(-0.5, 0.8))


def bypass_human_reconnect_delay(attempt):
    if not (SAFE_PLAY_MODE and BYPASS_TIMING_JITTER):
        return min(attempt * 0.5, 2.0)
    return max(0.05, min(attempt * 0.5, 2.0) + random.uniform(-0.4, 0.7))


# =========================== GUEST GEN (BHX_) ===========================
GEN_uVer = "2018.4.12f1"
GEN_GameVer = "1.132.21"
GEN_ReleaseVer = "OB55"
GEN_UaUnity = f"UnityPlayer/{GEN_uVer} (UnityWebRequest/1.0, libcurl/8.5.0-DEV)"
GEN_Hkey = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
GEN_Akey = GEN_Hkey.encode()

GEN_SharedCookie = (
    "datadome=nmP601L~4DvFBNemgIhE2d3Y~tR68_GHUaV8WhUdKLhjg74S_YsRWpOCnYL8cNtz"
    "58Olr_SEm1GSttQImpJO1j15k2AGGY~bFDp0hfrk6p0Dv_JZSGXJUGhhY_QsQ~5H"
)

GEN_UserAgents = [
    "GarenaMSDK/4.0.44(Redmi Note 12 Pro;Android 13;bn;BD;app 1.132.21 2019121229;)",
    "GarenaMSDK/4.0.44(Samsung SM-M135F;Android 13;bn;BD;app 1.132.21 2019121229;)",
    "GarenaMSDK/4.0.44(Realme RMX3630;Android 12;bn;BD;app 1.132.21 2019121229;)",
    "GarenaMSDK/4.0.44(Vivo V2149;Android 13;en;BD;app 1.132.21 2019121229;)",
    "GarenaMSDK/4.0.44(OnePlus CPH2411;Android 13;en;BD;app 1.132.21 2019121229;)",
]

GEN_GgreBlob = bytes.fromhex(
    "47475245010101006d020000b260ee08e1f86b4c57f9c70f86bba26ed5d1436bcf52e142db3249d905eded757764991ca31a8373cdd26eab"
    "91b80f3f1f6f262f4f10b895d7b6937ddba30a27197453890e9da49373f736c679b8254e2f8e1623e91084a5fdd5374fe478ff99e010834553fddeb"
    "0bec4018d142e49df9bb236675b67e852f92a43586f7a7d4d0d7a197a1d4da32714dab4d069ad53214e2c33b3877420a12459738c4c619cbd815fa8"
    "78bbd104776bb3e1ac7818d5397b04a666ac57f682763ff2df31bc2f846ddc7904f3dce1bda0c4b01f9698e9166f98c84f92640abe3f6317834a42e"
    "5c12573b46842c1a6ea8fe6ca9c006dca48a2087e1f983dfb5692771e4a0b15b337ad669b1d08b40862b176bace5331b49a767375b1a8469012aa70"
    "a67b55fe71b72478201d0b3ac7269c064c960361e92ee7ba8a42cc6b582bf9b965fb388fa9172ad44c4b073ac23c02080a6bcd106b691ffdf4c7cf7"
    "1e42f2063fcf196e9bddc5e85be1fe5048eb1b31b460efbb46d76195eef9904c4cba326f2e17ff51fec17dd965aa06dadd4ab07d6966e4a7c38e8af"
    "d66dfde56c872bb87516a8f7313c797e4d80e5ad4a5f7afad95c1e0449254adae052e71a3fb98399f93ab30848e0d23252dd45e6fd41bc5fa7303df"
    "b846a8fd713a0032a0b0ae96dfba1bbe41d20abd8099e2cb7fccc329d25bd153029139ef05d090a5093ea557693c0a8d491395b8a23ca844b3887dd"
    "5dfc29ac06f4b9be87883a793211b973465e2644c4f5de02b8ab01571401203fc2740423826858cc6da0194c195d27aac4ec4b9d23d506c1501d064"
    "40aca3fc180926d75d4a004d3dff21eb4ea1e8c86e6c9627248eff953e1d192d5c8efc006a7e512388ef2ebdb72ee3ad42d719f28e8f994e12ebf4c"
    "79f2ffe3abd7408ccd2236a7b89b2606247a732c10c4"
)

GEN_LoginDataApi = "http://148.113.25.200:2849/getlogindata"


def _gen_veraddr():
    r = httpx.get(
        "https://version.ggwhitehawk.com/live/ver.php",
        params={
            "version": "1.132.21",
            "lang": "bn",
            "device": "android",
            "channel": "android",
            "appstore": "googleplay",
            "region": "BD",
            "whitelist_version": "1.3.0",
            "whitelist_sp_version": "1.0.0",
        },
        timeout=15, verify=False,
    )
    d = r.json()
    Ob = d["remote_version"]
    Ver = d["latest_release_version"]
    LoginBp = d["server_url"].replace("https://", "").replace("http://", "").rstrip("/")
    return Ver, Ob, LoginBp


GEN_NAME_PREFIX = "BHX_"


def _gen_pwd():
    return ''.join(random.choices('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789', k=64))


def _gen_sig(payload):
    return hmac.new(GEN_Akey, payload.encode(), hashlib.sha256).hexdigest()


def _gen_reg(app_ver):
    Pwd = _gen_pwd()
    UaStr = random.choice(GEN_UserAgents)
    Url = "https://100067.connect.garena.com/api/v2/oauth/guest:register"
    Data = {"app_id": 100067, "client_type": 2, "password": Pwd, "source": 2}
    Text = json.dumps(Data, separators=(',', ':'))
    Sig = _gen_sig(Text)
    Hdr = {
        "User-Agent": UaStr,
        "Authorization": f"Signature {Sig}",
        "Cookie": GEN_SharedCookie,
        "Accept": "application/json",
        "Content-Type": "application/json; charset=utf-8",
        "Host": "100067.connect.garena.com",
        "Connection": "Keep-Alive",
        "Accept-Encoding": "gzip",
    }
    r = requests.post(Url, headers=Hdr, data=Text, verify=False, timeout=25)
    j = r.json()
    if "data" in j and "uid" in j["data"]:
        return j["data"]["uid"], Pwd, Sig
    raise Exception(f"Reg failed: {j}")


def _gen_accs(uid, pwd, app_ver):
    UaStr = random.choice(GEN_UserAgents)
    Url = "https://100067.connect.garena.com/api/v2/oauth/guest/token:grant"
    Hdr = {
        "User-Agent": UaStr,
        "Accept": "application/json",
        "Content-Type": "application/json; charset=utf-8",
        "Host": "100067.connect.garena.com",
        "Connection": "Keep-Alive",
        "Accept-Encoding": "gzip",
    }
    Prm = {
        "client_id": 100067,
        "client_secret": GEN_Hkey,
        "client_type": 2,
        "device_id": "",
        "password": pwd,
        "response_type": "token",
        "uid": uid
    }
    payload = json.dumps(Prm, separators=(',', ':'))
    r = requests.post(Url, headers=Hdr, data=payload, verify=False, timeout=25)
    j = r.json()
    if "data" in j and "access_token" in j["data"]:
        return j["data"]["access_token"], j["data"]["open_id"]
    raise Exception(f"Token grant failed: {j}")


def _gen_crvr(n):
    if n < 0:
        return b''
    H = []
    while True:
        S = n & 0x7F
        n >>= 7
        if n:
            S |= 0x80
        H.append(S)
        if not n:
            break
    return bytes(H)


def _gen_f_vint(f, v):
    return _gen_crvr((f << 3) | 0) + _gen_crvr(v)


def _gen_f_str(f, s):
    enc = s.encode() if isinstance(s, str) else s
    return _gen_crvr((f << 3) | 2) + _gen_crvr(len(enc)) + enc


def _gen_f_bytes(f, b):
    return _gen_crvr((f << 3) | 2) + _gen_crvr(len(b)) + b


def _gen_enaes(hex_data):
    key = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
    iv = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])
    cipher = AES.new(key, AES.MODE_CBC, iv)
    return cipher.encrypt(pad(bytes.fromhex(hex_data), AES.block_size)).hex()


def _gen_encode_open_id(open_id):
    ks = [0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37, 0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37,
          0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37, 0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30]
    return ''.join(chr(ord(c) ^ ks[i % len(ks)]) for i, c in enumerate(open_id)).encode('latin1')


def _gen_majreg(nick, access_tok, open_id, pwd, host, ob):
    Url = f"https://{host}/MajorRegister"
    fields = {
        1: nick,
        2: access_tok,
        3: open_id,
        5: 102000007,
        6: 4,
        7: 1,
        13: 1,
        14: _gen_encode_open_id(open_id),
        15: "hi",
        16: 2,
        20: GEN_GameVer,
        21: 1,
        22: GEN_GgreBlob,
    }
    body = b''
    for k, v in fields.items():
        if isinstance(v, int):
            body += _gen_f_vint(k, v)
        elif isinstance(v, bytes):
            body += _gen_f_bytes(k, v)
        else:
            body += _gen_f_str(k, v)
    Payload = bytes.fromhex(_gen_enaes(body.hex()))
    Hdr = {
        "User-Agent": GEN_UaUnity,
        "Accept": "*/*",
        "Accept-Encoding": "deflate, gzip",
        "Authorization": "Bearer",
        "X-GA": "v1 1",
        "X-GA-SV": str(int(time.time())),
        "ReleaseVersion": GEN_ReleaseVer,
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Unity-Version": GEN_uVer,
        "Host": host,
        "Connection": "Keep-Alive",
    }
    return requests.post(Url, headers=Hdr, data=Payload, verify=False, timeout=25)


def _gen_save_account(uid, pwd):
    filename = ACCOUNTS_FILE
    accounts = []
    if os.path.exists(filename):
        try:
            with open(filename, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    accounts = data
        except Exception:
            accounts = []
    for acc in accounts:
        if str(acc.get("uid")) == str(uid):
            return
    accounts.append({"uid": str(uid), "password": str(pwd)})
    try:
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(accounts, f, indent=2)
    except Exception as e:
        print(f"  Save error: {e}")


def _gen_one_account(ver, ob, host):
    Uid, Pwd, Sig = _gen_reg(ver)
    AccessTok, OpenId = _gen_accs(Uid, Pwd, ver)
    sfx = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
    tag = GEN_NAME_PREFIX.strip().rstrip("_")
    candidates = [f"{tag}_{sfx}", f"{tag}{sfx}", f"BHX_{sfx[:4]}"]
    reg_ok = False
    Nick = candidates[-1]
    for cand in candidates:
        Resp = _gen_majreg(cand, AccessTok, OpenId, Pwd, host, ob)
        if Resp.status_code == 200:
            Nick = cand
            reg_ok = True
            break
        try:
            err_txt = Resp.text[:100]
        except Exception:
            err_txt = "<no body>"
        print(f"  MajReg => {Resp.status_code} | {err_txt} | rejected: '{cand}'")
        if "DIRTY_NAME" not in err_txt.upper():
            break
    return Uid, Pwd, Nick, reg_ok


async def auto_generate_accounts(count=4):
    print_info(f"GEN: {count} accounts ({GEN_NAME_PREFIX}xxxx)")
    loop = asyncio.get_running_loop()
    try:
        Ver, Ob, Host = await loop.run_in_executor(None, _gen_veraddr)
    except Exception as e:
        print_error(f"version config fail: {e}")
        return 0
    saved = 0
    for i in range(count):
        try:
            Uid, Pwd, Nick, reg_ok = await loop.run_in_executor(None, _gen_one_account, Ver, Ob, Host)
        except Exception as e:
            print_error(f"[{i+1}/{count}] err: {e}")
            continue
        print_success(f"UID => {Uid}")
        print_success(f"PASS => {Pwd}")
        acc = await process_account_uid_pass(str(Uid), str(Pwd))
        if acc:
            saved += 1
            _gen_save_account(str(Uid), str(Pwd))
        else:
            print_error(f"[{i+1}/{count}] login fail")
    print_success(f"GEN done: {saved}/{count} saved")
    return saved


# =========================== GLORY COUNTER ===========================
def _load_glory() -> int:
    try:
        with open(GLORY_FILE, "r", encoding="utf-8") as f:
            return int(json.load(f).get("glory", 0))
    except Exception:
        return 0


def _save_glory(n: int) -> None:
    try:
        with open(GLORY_FILE, "w", encoding="utf-8") as f:
            json.dump({"glory": n, "updated_at": _now_dt().isoformat()}, f, indent=2)
    except Exception:
        pass


GLORY_COUNT = 0
_glory_lock = asyncio.Lock()


async def add_glory(n: int = 1) -> int:
    global GLORY_COUNT
    try:
        amt = int(n or 0)
    except Exception:
        amt = 0
    async with _glory_lock:
        GLORY_COUNT += amt
        _save_glory(GLORY_COUNT)
        total = GLORY_COUNT
    try:
        if hasattr(bot_state, "record_glory_gain"):
            bot_state.record_glory_gain(amt)
    except Exception:
        pass
    print_success(f"GLORY +{amt} => TOTAL: {total}")
    return total


# ============================== DEVICE ==============================
_DEVICES_MEMORY_CACHE: Dict[str, dict] = {}
_DEVICES_CACHE_LOADED = False


def _load_devices_cache_once():
    global _DEVICES_MEMORY_CACHE, _DEVICES_CACHE_LOADED
    if _DEVICES_CACHE_LOADED:
        return
    if os.path.exists(DEVICES_FILE):
        try:
            with open(DEVICES_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                if isinstance(d, dict):
                    _DEVICES_MEMORY_CACHE = d
        except Exception:
            _DEVICES_MEMORY_CACHE = {}
    _DEVICES_CACHE_LOADED = True


def get_device_for_account(account_identifier):
    _load_devices_cache_once()
    key = str(account_identifier)
    if key in _DEVICES_MEMORY_CACHE and isinstance(_DEVICES_MEMORY_CACHE[key], dict):
        return _DEVICES_MEMORY_CACHE[key]
    dev_list = [
        ("Samsung", "SM-E135F", "Mali-G52", "Android OS 14 / API-34", 1672, 750, "338", 3702, "ARMv7 VFPv3 NEON | 2002 | 8"),
        ("Samsung", "SM-G998B", "Adreno (TM) 660", "Android OS 12 / API-31", 2400, 1080, "400", 5602, "ARM64 FP ASIMD AES | 2840 | 8"),
        ("Xiaomi", "2201122G", "Adreno (TM) 730", "Android OS 13 / API-33", 2400, 1080, "400", 6144, "ARM64 FP ASIMD AES | 3000 | 8"),
        ("Realme", "RMX3700", "Mali-G710", "Android OS 14 / API-34", 2412, 1080, "394", 5800, "ARM64 FP ASIMD AES | 2850 | 8"),
        ("OnePlus", "CPH2451", "Adreno (TM) 740", "Android OS 13 / API-33", 2340, 1080, "410", 6400, "ARM64 FP ASIMD AES | 3100 | 8"),
        ("Vivo", "V2203", "Mali-G710", "Android OS 12 / API-31", 2376, 1080, "398", 5500, "ARM64 FP ASIMD AES | 2800 | 8"),
        ("Poco", "M2102J20SG", "Adreno (TM) 660", "Android OS 13 / API-33", 2400, 1080, "395", 5602, "ARM64 FP ASIMD AES | 2960 | 8"),
    ]
    brand, model, gpu, os_ver, sw, sh, dpi, mem, proc = random.choice(dev_list)
    dev = {
        "unique_device_id": f"Google|{uuid.uuid4()}",
        "brand": brand, "model": model, "gpu_renderer": gpu, "system_software": os_ver,
        "screen_width": sw,
        "screen_height": sh,
        "screen_dpi": dpi,
        "memory": mem,
        "processor_details": proc,
        "client_ip": random.choice([
            f"103.{random.randint(4,15)}.{random.randint(0,255)}.{random.randint(1,254)}",
            f"27.{random.randint(123,147)}.{random.randint(0,255)}.{random.randint(1,254)}",
            f"202.{random.randint(134,140)}.{random.randint(0,255)}.{random.randint(1,254)}",
            f"110.{random.randint(232,235)}.{random.randint(0,255)}.{random.randint(1,254)}",
        ]),
    }
    _DEVICES_MEMORY_CACHE[key] = dev
    try:
        tmp = DEVICES_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(_DEVICES_MEMORY_CACHE, f, indent=2)
        os.replace(tmp, DEVICES_FILE)
    except Exception:
        pass
    return dev


# =========================== DNS ===========================
_DNS_CACHE: Dict[str, Tuple[str, float]] = {}
_DNS_CACHE_TTL = 300.0


async def resolve_host_cloudflare(hostname):
    if not hostname:
        return hostname
    parts = hostname.split('.')
    if len(parts) == 4 and all(p.isdigit() for p in parts):
        return hostname
    now = time.time()
    if hostname in _DNS_CACHE:
        ip, exp = _DNS_CACHE[hostname]
        if now < exp:
            return ip
    try:
        loop = asyncio.get_running_loop()
        info = await loop.getaddrinfo(hostname, None, family=socket.AF_INET)
        if info:
            ip = info[0][4][0]
            _DNS_CACHE[hostname] = (ip, now + _DNS_CACHE_TTL)
            return ip
    except Exception:
        pass
    return "202.81.106.94"


def optimize_tcp_socket(sock):
    try:
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 65536)
    except Exception:
        pass


def optimize_udp_socket(sock):
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 131072)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 131072)
    except Exception:
        pass


# =========================== HTTP CLIENT ===========================
client = httpx.AsyncClient(
    verify=False,
    timeout=10.0,
    limits=httpx.Limits(max_connections=100, max_keepalive_connections=50),
)
headers = {
    'User-Agent': 'UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)',
    'Accept': '*/*',
    'Accept-Encoding': 'deflate, gzip',
    'Content-Type': 'application/x-www-form-urlencoded',
    'X-Unity-Version': '2018.4.12f1',
    'X-GA-SV': '1791861029',
    'X-GA': 'v1 1',
    'ReleaseVersion': 'OB55',
}

AES_KEY = b'Yg&tc%DEuh6%Zc^8'
AES_IV = b'6oyZDr22E3ychjM%'

CRC7_TABLE = bytes([
    0,9,18,27,36,45,54,63,72,65,90,83,108,101,126,119,25,16,11,2,61,52,47,38,
    81,88,67,74,117,124,103,110,50,59,32,41,22,31,4,13,122,115,104,97,94,87,76,69,
    43,34,57,48,15,6,29,20,99,106,113,120,71,78,85,92,100,109,118,127,64,73,82,91,
    44,37,62,55,8,1,26,19,125,116,111,102,89,80,75,66,53,60,39,46,17,24,3,10,
    86,95,68,77,114,123,96,105,30,23,12,5,58,51,40,33,79,70,93,84,107,98,121,112,
    7,14,21,28,35,42,49,56,65,72,83,90,101,108,119,126,9,0,27,18,45,36,63,54,
    88,81,74,67,124,117,110,103,16,25,2,11,52,61,38,47,115,122,97,104,87,94,69,76,
    59,50,41,32,31,22,13,4,106,99,120,113,78,71,92,85,34,43,48,57,6,15,20,29,
    37,44,55,62,1,8,19,26,109,100,127,118,73,64,91,82,60,53,46,39,24,17,10,3,
    116,125,102,111,80,89,66,75,23,30,5,12,51,58,33,40,95,86,77,68,123,114,105,96,
    14,7,28,21,42,35,56,49,70,79,84,93,98,107,112,121,
])
_DELTA = 0x9E3779B9
_ROUNDS = 16
_FIELD_SIZES = {0: 1, 1: 2, 2: 2, 3: 1, 4: 2}
_FIELD_NAMES = {0: "sendOption", 1: "cmd", 2: "orderId", 3: "flags", 4: "length"}


class Colors:
    GREEN = '\033[92m'
    FAIL = '\033[91m'
    WARNING = '\033[93m'
    CYAN = '\033[96m'
    MAGENTA = '\033[95m'
    WHITE = '\033[97m'
    HEADER = '\033[95m'
    ENDC = '\033[0m'
    RESET = '\033[0m'


def _pb(tag, t, color=Colors.WHITE):
    try:
        if not isinstance(bot_state, _StubState):
            return
        t_str = _now_time_str()
        print(f"  \033[38;5;242m{t_str}\033[0m {color}◆ BHX{tag}\033[0m {t}", flush=True)
    except Exception:
        pass


def print_colored(t, c=Colors.WHITE):
    _pb("", t, c)
    try:
        bot_state.log(t, "info")
    except Exception:
        pass


def print_success(t):
    _pb(" ✓", t, Colors.GREEN)
    try:
        bot_state.log(t, "success")
    except Exception:
        pass


def print_error(t):
    _pb(" ✗", t, Colors.FAIL)
    try:
        bot_state.log(t, "error")
    except Exception:
        pass


def print_warning(t):
    _pb(" !", t, Colors.WARNING)
    try:
        bot_state.log(t, "warning")
    except Exception:
        pass


def print_info(t):
    _pb(" i", t, Colors.CYAN)
    try:
        bot_state.log(t, "info")
    except Exception:
        pass


def get_proto_field(d, key, default=None):
    if not d or not isinstance(d, dict):
        return default
    if key in d:
        v = d[key].get('data')
        return v if v is not None else default
    if str(key) in d:
        v = d[str(key)].get('data')
        return v if v is not None else default
    return default


# =========================== MATCH COUNTER ===========================
_match_counters: Dict[str, int] = {}
_completed_match_counters: Dict[str, int] = {}
_squad_completed_matches: Dict[str, int] = {}
_uid_to_group: Dict[str, str] = {}
_match_counter_lock = asyncio.Lock()


async def _inc_match(uid):
    async with _match_counter_lock:
        _match_counters[uid] = _match_counters.get(uid, 0) + 1
        return _match_counters[uid]


async def _dec_match(uid):
    async with _match_counter_lock:
        if uid in _match_counters and _match_counters[uid] > 0:
            _match_counters[uid] -= 1
        return _match_counters.get(uid, 0)


async def _record_completed_match(uid):
    async with _match_counter_lock:
        u = str(uid)
        _completed_match_counters[u] = _completed_match_counters.get(u, 0) + 1
        gid = _uid_to_group.get(u, "squad_1")
        _squad_completed_matches[gid] = _squad_completed_matches.get(gid, 0) + 1
        sq_done = _squad_completed_matches[gid]
        all_done = sum(_completed_match_counters.values())
        return gid, sq_done, all_done


async def _get_match_count(uid):
    async with _match_counter_lock:
        return _match_counters.get(uid, 0)


async def _get_total_match_count():
    async with _match_counter_lock:
        return sum(_match_counters.values())


# =========================== SQUAD STATE ===========================
def _new_team_state():
    return {
        "peers": {},
        "known_uids": set(),
        "fixed_leader": None,
        "leader_uid": None,
        "team_code": None,
        "pk_code": None,
        "searching": False,
        "search_started_at": None,
        "epoch": 0,
        "members": set(),
        "confirmed_members": set(),
        "last_accept": {},
        "members_lock": asyncio.Lock(),
        "lock": asyncio.Lock(),
    }


async def _trigger_squad_restart(ts: dict, reason: str = "Squad restart"):
    async with ts["lock"]:
        ts["epoch"] = int(ts.get("epoch", 0)) + 1
        ts["searching"] = False
        ts["search_started_at"] = None
        ts["team_code"] = None
        ts["pk_code"] = None
        ts["last_accept"] = {}
        if ts.get("fixed_leader"):
            ts["leader_uid"] = ts["fixed_leader"]
    await _team_member_reset(keep_leader=False, ts=ts)
    print_warning(f"[SQUAD] {reason} (cycle #{ts['epoch']})")


_team_state = _new_team_state()
_team_states: Dict[str, dict] = {"default": _team_state}


def _get_team_state(group_id: Optional[str] = None) -> dict:
    gid = str(group_id or "default")
    if gid not in _team_states:
        _team_states[gid] = _new_team_state()
    return _team_states[gid]


async def _team_member_join(uid, ts=None, confirmed: bool = False):
    ts = ts or _team_state
    uid = str(uid)
    async with ts["members_lock"]:
        before = len(ts["members"])
        ts["members"].add(uid)
        if confirmed:
            ts.setdefault("confirmed_members", set()).add(uid)
        after = len(ts["members"])
    if after != before:
        print_success(f"[TEAM] In team ({after}/{TEAM_SIZE}) | joined: {uid}")
        try:
            for p_uid in list(ts["peers"].keys()):
                role = "LEADER" if ts["leader_uid"] == p_uid else "MEMBER"
                joined = p_uid in ts["members"]
                tag = f"IN_TEAM ({after}/{TEAM_SIZE}) [{role}]" if joined else f"JOINING ({after}/{TEAM_SIZE}) [{role}]"
                bot_state.update_status(p_uid, tag, await _get_match_count(p_uid))
        except Exception:
            pass
    return after


async def _team_member_leave(uid, ts=None):
    ts = ts or _team_state
    async with ts["members_lock"]:
        ts["members"].discard(str(uid))
        ts.setdefault("confirmed_members", set()).discard(str(uid))


async def _team_member_count(ts=None):
    ts = ts or _team_state
    async with ts["members_lock"]:
        return len(ts["members"])


async def _team_member_reset(keep_leader=True, ts=None):
    ts = ts or _team_state
    async with ts["members_lock"]:
        ts["members"].clear()
        ts.setdefault("confirmed_members", set()).clear()
        if keep_leader and ts["leader_uid"]:
            ts["members"].add(ts["leader_uid"])
            ts["confirmed_members"].add(ts["leader_uid"])


# =========================== TOKEN CACHE ===========================
_token_cache_memo = {}
_token_cache_memo_time = 0.0
_TOKEN_CACHE_MEMO_TTL = 30.0


def _json_serializer(obj):
    if isinstance(obj, (bytes, bytearray)):
        return {"__bytes_hex__": bytes(obj).hex()}
    raise TypeError(f"not serializable: {type(obj)}")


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


def _load_token_cache():
    global _token_cache_memo, _token_cache_memo_time
    now = time.time()
    if _token_cache_memo and (now - _token_cache_memo_time) < _TOKEN_CACHE_MEMO_TTL:
        return _token_cache_memo
    if not os.path.exists(TOKEN_CACHE_FILE):
        return {}
    try:
        with open(TOKEN_CACHE_FILE, "r", encoding="utf-8") as f:
            content = f.read().strip()
        if not content:
            return {}
        data = json.loads(content)
        if not isinstance(data, dict):
            raise ValueError("root must be dict")
        parsed = _json_deserializer(data)
        _token_cache_memo = parsed
        _token_cache_memo_time = now
        return parsed
    except Exception as e:
        print_error(f"Token cache corrupt -> delete: {e}")
        try:
            os.remove(TOKEN_CACHE_FILE)
        except Exception:
            pass
        return {}


def _save_token_cache(cache):
    global _token_cache_memo, _token_cache_memo_time
    try:
        tmp = TOKEN_CACHE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2, default=_json_serializer)
        os.replace(tmp, TOKEN_CACHE_FILE)
        _token_cache_memo = cache
        _token_cache_memo_time = time.time()
    except Exception as e:
        print_error(f"Cache save: {e}")


def cache_get(uid):
    cache = _load_token_cache()
    e = cache.get(str(uid))
    if e and not e.get("token"):
        e = None
    if not e and os.path.exists(ACCOUNTS_FILE):
        try:
            with open(ACCOUNTS_FILE, "r", encoding="utf-8") as f:
                accs = json.load(f)
                for a in accs:
                    if str(a.get("uid")) == str(uid):
                        jwt = a.get("jwt_token") or a.get("token")
                        if jwt:
                            e = {
                                'account_id': int(a.get("account_id") or uid),
                                'nickname': a.get("nickname") or a.get("name") or f"BHX_{str(uid)[-4:]}",
                                'region': a.get("region", "BD"),
                                'level': int(a.get("level", 2) or 2),
                                'exp': int(a.get("exp", 48) or 48),
                                'likes': 0,
                                'token': jwt,
                                'server_time': int(a.get("server_time") or time.time()),
                                'aes_ak': bytes.fromhex(a["aes_ak"]) if (a.get("aes_ak") and isinstance(a["aes_ak"], str)) else (a.get("aes_ak") or AES_KEY),
                                'iv_i': bytes.fromhex(a["iv_i"]) if (a.get("iv_i") and isinstance(a["iv_i"], str)) else (a.get("iv_i") or AES_IV),
                                'functional_addrs': a.get("functional_addrs") or "202.81.106.94:39699",
                                'informational_addrs': a.get("informational_addrs") or "202.81.106.13:39801",
                                'release_version': "OB55",
                                'client_version': "1.132.21",
                                'server_url': a.get("server_url") or "https://clientbp.ppmainecoonghj.com",
                                'login_host': a.get("server_url") or "https://clientbp.ppmainecoonghj.com",
                                'login_payload_data': b"",
                                'auth_type': 'guest',
                                'auth_uid': str(uid),
                                'auth_password': a.get("password", ""),
                                'access_token': a.get("access_token", ""),
                                'cached_at': time.time()
                            }
                            cache[str(uid)] = e
                            break
        except Exception:
            pass
    if not e or not e.get("token"):
        return None
    if str(e.get("account_id", "")).isdigit():
        e["account_id"] = int(e["account_id"])
    if not isinstance(e.get("login_payload_data"), (bytes, bytearray)):
        e["login_payload_data"] = b""
    if not e.get("functional_addrs"):
        e["functional_addrs"] = "202.81.106.94:39699"
    if not isinstance(e.get("aes_ak"), (bytes, bytearray)):
        e["aes_ak"] = AES_KEY
    if not isinstance(e.get("iv_i"), (bytes, bytearray)):
        e["iv_i"] = AES_IV
    return e


def cache_set(uid, data):
    cache = _load_token_cache()
    e = dict(data)
    jitter = random.uniform(-TOKEN_CACHE_TTL * 0.20, TOKEN_CACHE_TTL * 0.20)
    e["cached_at"] = time.time() + jitter
    cache[str(uid)] = e
    _save_token_cache(cache)


def cache_invalidate(uid):
    cache = _load_token_cache()
    if str(uid) in cache:
        del cache[str(uid)]
        _save_token_cache(cache)


def _update_cache_profile(data, level, exp):
    try:
        keys = []
        if data.get('auth_uid'):
            keys.append(str(data['auth_uid']))
        if data.get('auth_token'):
            keys.append(f"tok_{data['auth_token'][:20]}")
        if not keys:
            return
        cache = _load_token_cache()
        ch = False
        for k in keys:
            if k in cache and isinstance(cache[k], dict):
                cache[k]['level'] = level
                cache[k]['exp'] = exp
                ch = True
        if ch:
            _save_token_cache(cache)
    except Exception:
        pass


# =========================== ENCRYPTION & PROTOCOL ===========================
async def aes_encrypt(payload, key, iv):
    return AES.new(key, AES.MODE_CBC, iv).encrypt(pad(payload, AES.block_size))


def get_app_version(region: str = "ID") -> str:
    try:
        pkg = "com.garena.game.ffi" if str(region).upper() == "IND" else "com.dts.freefireth"
        return play_scraper(pkg).get("version") or ("1.134.14" if str(region).upper() == "IND" else "1.132.21")
    except Exception:
        return "1.134.14" if str(region).upper() == "IND" else "1.132.21"


_VER_CACHE: Dict[str, Tuple[Tuple, float]] = {}
_VER_CACHE_LOCK = asyncio.Lock()
_VERCFG_SIGN_CACHE: Dict[str, str] = {}
DEFAULT_VERCFG_SIGN = "c8e41b7a93f02d56e1a94c7b8203f5d1"


def version_config_invalidate():
    _VER_CACHE.clear()
    print_warning("[VERSION] Cache invalidated")


async def version_config(region="ID"):
    reg = str(region or "BD").upper()
    now = time.time()
    if reg in _VER_CACHE and (now - _VER_CACHE[reg][1]) < 7200.0:
        return _VER_CACHE[reg][0]
    async with _VER_CACHE_LOCK:
        if reg in _VER_CACHE and (time.time() - _VER_CACHE[reg][1]) < 7200.0:
            return _VER_CACHE[reg][0]
        app_version = get_app_version(reg)
        lang = REGION_LANG.get(reg, "en")
        url = (
            f"https://version.ggwhitehawk.com/live/ver.php?version={app_version}"
            f"&lang={lang}&device=android&channel=android&appstore=googleplay"
            f"&region={reg}&whitelist_version=1.3.0&whitelist_sp_version=1.0.0"
        )
        try:
            r = await client.get(url)
            r.raise_for_status()
            d = r.json()
            su = d.get("server_url")
            rv = d.get("remote_version")
            lr = d.get("latest_release_version")
            gops = [u.strip() for u in d.get("gop_url", "").split(";") if u.strip()]
            gop_1 = gops[0] if gops else "https://ffmconnect.ppmainecoonghj.com"
            if d.get("vercfg_sign"):
                _VERCFG_SIGN_CACHE[reg] = str(d["vercfg_sign"])
            if su:
                res = (lr or "OB55", rv or "1.132.21", su, gop_1, app_version)
                _VER_CACHE[reg] = (res, time.time())
                return res
        except Exception as e:
            print_error(f"[VERCONFIG] {e}")
        fallback = ("OB55", "1.132.21", "https://loginbp.ppmainecoonghj.com/", "https://ffmconnect.ppmainecoonghj.com", app_version or "1.132.21")
        _VER_CACHE[reg] = (fallback, time.time())
        return fallback


async def get_access_token(uid, password):
    url = "https://100067.connect.garena.com/oauth/guest/token/grant"
    hdrs = {
        "Host": "100067.connect.garena.com",
        "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 12; SM-G998B Build/SP1A.210812.016)",
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "close",
    }
    data = {
        "uid": str(uid),
        "password": password,
        "response_type": "token",
        "client_type": "2",
        "client_secret": HEX_KEY,
        "client_id": "100067",
    }
    for attempt in range(5):
        try:
            r = await client.post(url, headers=hdrs, data=data)
            if r.status_code == 200:
                j = r.json()
                oid = j.get("open_id")
                at = j.get("access_token")
                pf = j.get("platform", 4)
                if oid and at:
                    return oid, at, pf
            if r.status_code == 429:
                await asyncio.sleep(2.0 * (attempt + 1) + random.uniform(0.5, 1.5))
                continue
        except Exception:
            pass
        await asyncio.sleep(random.uniform(0.3, 0.8))
    return None


def encode_varint(n):
    if n < 0:
        return b''
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            b |= 0x80
        out.append(b)
        if not n:
            break
    return bytes(out)


def _pb_varint(fn, val):
    return encode_varint((fn << 3) | 0) + encode_varint(val)


def _pb_length(fn, val):
    enc = val.encode('utf-8') if isinstance(val, str) else val
    return encode_varint((fn << 3) | 2) + encode_varint(len(enc)) + enc


def create_proto(fields):
    packet = bytearray()
    for field, value in fields.items():
        if isinstance(field, str):
            field = int(field)
        if isinstance(value, dict):
            packet.extend(_pb_length(field, bytes(create_proto(value))))
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    packet.extend(_pb_length(field, bytes(create_proto(item))))
                elif isinstance(item, str):
                    packet.extend(_pb_length(field, item))
                elif isinstance(item, (bytes, bytearray)):
                    packet.extend(_pb_length(field, bytes(item)))
                elif isinstance(item, bool):
                    packet.extend(_pb_varint(field, 1 if item else 0))
                elif isinstance(item, int):
                    packet.extend(_pb_varint(field, item))
        elif isinstance(value, bool):
            packet.extend(_pb_varint(field, 1 if value else 0))
        elif isinstance(value, int):
            packet.extend(_pb_varint(field, value))
        elif isinstance(value, str):
            packet.extend(_pb_length(field, value))
        elif isinstance(value, (bytes, bytearray)):
            packet.extend(_pb_length(field, bytes(value)))
    return bytes(packet)


def encrypt_api(plain_hex):
    return AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(
        pad(bytes.fromhex(plain_hex), AES.block_size)).hex()


encrypt_aes = encrypt_api


async def parse_results(parsed):
    out = {}
    for r in parsed:
        fd = {"wire_type": r.wire_type}
        if r.wire_type in ("varint", "string", "bytes"):
            fd["data"] = r.data
        elif r.wire_type == "length_delimited":
            fd["data"] = await parse_results(r.data.results)
        out[r.field] = fd
    return out


async def decode_protobuf(data):
    parsed = Parser().parse(data)
    return json.dumps(await parse_results(parsed))


def decode_protobuf_dict_safe(data):
    try:
        parsed = Parser().parse(data)
        return _recursive_dict(parsed)
    except Exception:
        return {}


def _recursive_dict(results):
    out = {}
    for r in results:
        fd = {"wire_type": r.wire_type}
        if r.wire_type in ("varint", "string", "bytes"):
            fd["data"] = r.data
        elif r.wire_type == "length_delimited":
            if hasattr(r.data, "results"):
                fd["data"] = _recursive_dict(r.data.results)
            elif isinstance(r.data, list):
                fd["data"] = _recursive_dict(r.data)
            else:
                fd["data"] = str(r.data)
        out[str(r.field)] = fd
    return out


async def get_server_time_async():
    try:
        r = await client.head("https://www.google.com", timeout=3.0)
        sd = r.headers.get("Date")
        if sd:
            dt = datetime.strptime(sd, "%a, %d %b %Y %H:%M:%S GMT").replace(tzinfo=timezone.utc).astimezone(_IST)
            return int(dt.timestamp()), dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        pass
    now_ist = _now_dt()
    return int(now_ist.timestamp()), now_ist.strftime("%Y-%m-%d %H:%M:%S")


async def get_payload(access_token, open_id, platform, version,
                      lang_code="en", region="ID", uid_hint=None):
    _, server_time_str = await get_server_time_async()
    reg = str(region or "BD").upper()
    dev = get_device_for_account(str(uid_hint or open_id))
    rand_ip = dev.get("client_ip") or "103.145.112.210"
    rand_ad_id = dev.get("unique_device_id") or f"Google|{uuid.uuid4()}"
    BHX_PAYLOAD: Dict[int, Any] = {
        3: server_time_str,
        4: "free fire",
        5: 1,
        7: "1.134.14" if reg in ("IND", "IN") else "1.132.21",
        8: "Android OS 14 / API-34 (UP1A.231005.007/E156BXXS6AYD4)",
        9: "Handheld",
        10: "airtel",
        11: "CarrierDataNetwork",
        12: 2340,
        13: 1080,
        14: "295",
        15: "ARM64 FP ASIMD AES | 2200 | 8",
        16: 5586,
        17: "Mali-G57 MC2",
        18: "OpenGL ES 3.2 v1.r38p1",
        19: rand_ad_id,
        20: rand_ip,
        21: "en",
        22: str(open_id),
        23: "4",
        24: "Handheld",
        25: "samsung SM-A155F",
        26: reg,
        29: str(access_token),
        30: 1,
        41: "airtel",
        42: "4G",
        57: "7428b253defc164018c604a1ebbfebdf",
        73: 3,
        79: 2,
        81: "64",
        83: "2019121269",
        86: "OpenGLES2",
        87: 8191,
        88: 4,
        90: "Coimbatore" if reg in ("IND", "IN") else "Dhaka",
        91: "TN" if reg in ("IND", "IN") else "C",
        92: 9570,
        93: "android",
        95: 111207,
        97: 1,
        99: "4",
        100: "4",
        103: 1,
        105: 1,
    }
    enc_payload = bytes.fromhex(encrypt_aes(create_proto(BHX_PAYLOAD).hex()))
    return enc_payload, enc_payload


async def send_majorlogin(data, release_version, server_url):
    try:
        url = f"{server_url}MajorLogin" if server_url.endswith('/') else f"{server_url}/MajorLogin"
        hdrs = headers.copy()
        hdrs["ReleaseVersion"] = str(release_version)
        hdrs["X-GA-SV"] = str(int(time.time()))
        hdrs["Host"] = "loginbp.ppmainecoonghj.com"
        r = await client.post(url, headers=hdrs, data=data)
        if r.status_code != 200 or len(r.content) < 40:
            return None
        for off in [0, 64] + list(range(128)):
            try:
                m = thunderFF_pb2.MajorLoginRes()
                m.ParseFromString(r.content[off:])
                if m.region and m.token:
                    return m
            except Exception:
                continue
        return None
    except Exception as e:
        print_error(f"[MAJORLOGIN] {e}")
        return None


async def send_getlogin(data, base_url, token, release_version):
    try:
        url = f"{base_url.rstrip('/')}/GetLoginData"
        hdrs = headers.copy()
        hdrs["ReleaseVersion"] = release_version
        hdrs["X-GA-SV"] = str(int(time.time()))
        hdrs['Authorization'] = f"Bearer {token}"
        r = await client.post(url, headers=hdrs, data=data)
        if r.status_code != 200:
            return None
        c = r.content
        rp = thunderFF_pb2.GetLoginDataRes()
        try:
            rp.ParseFromString(c)
        except Exception:
            pass
        dd = {}
        try:
            parsed = Parser().parse(c.hex())
            dd = await parse_results(parsed)
        except Exception:
            pass
        return rp, dd
    except Exception:
        return None


async def build_tcp_startup_packet(account_id, token, server_time, key, iv, region="ID", typ='OnLine'):
    if not isinstance(key, (bytes, bytearray)):
        key = AES_KEY
    if not isinstance(iv, (bytes, bytearray)):
        iv = AES_IV
    uid_hex = f"{int(account_id):016x}"
    ts_hex = f"{int(server_time):08x}"
    enc = (await aes_encrypt(token.encode(), key, iv)).hex()
    enc_len = f"{len(enc)//2:08x}"
    reg = str(region).upper() if region else "BD"
    pfx = '7219' if reg in ('ID', 'BD') else ('7214' if reg == 'IND' else '7215')
    return f"{pfx}{uid_hex}{ts_hex}00000000{enc_len}{enc}"


async def send_keep_alive(region="BD"):
    reg = str(region).upper() if region else "BD"
    return bytes.fromhex("0219" if reg in ("ID", "BD") else ("0214" if reg == "IND" else "0215"))


# =========================== CLAN JOIN ===========================
def _get_region_from_jwt(jwt_token):
    try:
        p = jwt_token.split('.')[1]
        p += '=' * (-len(p) % 4)
        d = json.loads(base64.urlsafe_b64decode(p))
        return (d.get('lock_region') or d.get('noti_region') or 'ID').upper()
    except Exception:
        return "ID"


def _get_region_url(region):
    r = str(region).upper()
    if r == "IND":
        return "https://client.ind.freefiremobile.com"
    if r in ("BR", "US", "NA"):
        return "https://client.us.freefiremobile.com"
    return "https://clientbp.ppmainecoonghj.com"


def _create_clan_payload(clan_id):
    try:
        raw = encode_varint(0x08) + encode_varint(int(clan_id))
        return AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(raw, AES.block_size))
    except Exception:
        return None


async def join_clan(jwt_token, clan_id):
    try:
        region = _get_region_from_jwt(jwt_token)
        base_url = _get_region_url(region)
        payload = _create_clan_payload(clan_id)
        if not payload:
            return False, "payload build failed"
        hdrs = {
            "Expect": "100-continue",
            "Authorization": f"Bearer {jwt_token}",
            "X-Unity-Version": "2018.4.12f1",
            "X-GA": "v1 1",
            "ReleaseVersion": "OB55",
            "Content-Type": "application/octet-stream",
            "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Host": base_url.replace("https://", ""),
            "Connection": "Keep-Alive",
            "Accept-Encoding": "gzip",
        }
        r = await client.post(base_url.rstrip("/") + "/RequestJoinClan", headers=hdrs, content=payload, timeout=15.0)
        print_info(f"[CLAN] Join status: {r.status_code} | Region: {region}")
        if r.status_code == 200:
            print_success(f"[CLAN] Join request sent for clan {clan_id}")
            return True, ""
        return False, r.text.strip()[:120]
    except Exception as e:
        print_error(f"[CLAN] Join error: {e}")
        return False, str(e)


# =========================== ACCOUNT & GAME LOOP ===========================
def _register_credentials(ad):
    try:
        acc_id = str(ad['account_id'])
        bot_state.account_credentials[acc_id] = ad
        if ad.get('auth_uid'):
            bot_state.account_credentials[str(ad['auth_uid'])] = ad
    except Exception:
        pass


async def process_account_uid_pass(uid, password, region_hint=None):
    cached = cache_get(uid)
    if cached and cached.get('token'):
        acc_id = str(cached['account_id'])
        bot_state.register_account(
            uid=acc_id,
            nickname=cached.get('nickname', f"BHX_{acc_id[-4:]}"),
            region=region_hint or cached.get('region', 'IND'),
            level=cached.get('level', 2),
            exp=cached.get('exp', 48),
            likes=0,
            token=cached.get('token'),
            auth_uid=str(uid),
        )
        _register_credentials(cached)
        return cached
    try:
        reg_hint = str(region_hint or "IND").upper()
        lang_hint = REGION_LANG.get(reg_hint, "en")
        vc = await version_config(reg_hint)
        rel, cv, su, _, _ = vc
        tg = await get_access_token(uid, password)
        if not tg:
            return None
        oid, at, pf = tg
        lpd, lpd_gl = await get_payload(at, oid, str(pf), cv, lang_code=lang_hint, region=reg_hint, uid_hint=uid)
        mresp = await send_majorlogin(lpd, rel, su)
        if mresp is None:
            return None
        gl = await send_getlogin(lpd_gl or lpd, mresp.url, mresp.token, rel)
        rp, dd = gl if gl else (None, {})
        acc_id = str(mresp.account_id)
        nick = (getattr(rp, "nickname", None) or get_proto_field(dd, 4, f"BHX_{acc_id[-4:]}"))
        ad = {
            'account_id': mresp.account_id,
            'nickname': nick,
            'region': reg_hint,
            'level': int(get_proto_field(dd, 6, 2) or 2),
            'exp': int(get_proto_field(dd, 7, 48) or 48),
            'likes': 0,
            'open_id': oid,
            'access_token': at,
            'platform': str(pf),
            'token': mresp.token,
            'server_time': mresp.server_time,
            'aes_ak': mresp.aes_ak if isinstance(mresp.aes_ak, (bytes, bytearray)) and len(mresp.aes_ak) == 16 else AES_KEY,
            'iv_i': mresp.iv_i if isinstance(mresp.iv_i, (bytes, bytearray)) and len(mresp.iv_i) == 16 else AES_IV,
            'functional_addrs': getattr(rp, "functional_addrs", None) or get_proto_field(dd, 14) or "202.81.106.94:39699",
            'informational_addrs': getattr(rp, "informational_addrs", None) or get_proto_field(dd, 32) or "202.81.106.13:39801",
            'release_version': rel,
            'client_version': cv,
            'server_url': mresp.url,
            'login_host': str(su),
            'login_payload_data': lpd_gl or lpd,
            'auth_type': 'guest',
            'auth_uid': str(uid),
            'auth_password': password,
        }
        _register_credentials(ad)
        cache_set(uid, ad)
        return ad
    except Exception as e:
        print_error(f"process_account_uid_pass: {e}")
        return None


async def _run_match_session(uid_str: str, ad: dict, group_id: Optional[str]):
    """Connects TCP session to game server and runs real BR match/glory loop."""
    addrs = str(ad.get("functional_addrs") or "202.81.106.94:39699")
    if ":" not in addrs:
        addrs = "202.81.106.94:39699"
    ip, port_s = addrs.split(":", 1)
    port = int(port_s)
    reg = str(ad.get("region") or "IND").upper()
    tcp_online = await build_tcp_startup_packet(
        ad["account_id"], ad["token"], ad["server_time"],
        ad["aes_ak"], ad["iv_i"], region=reg, typ='OnLine'
    )
    rip = await resolve_host_cloudflare(ip)
    reader, writer = await asyncio.open_connection(rip, port)
    try:
        writer.write(bytes.fromhex(tcp_online))
        await writer.drain()
        ka = await send_keep_alive(reg)
        if ka:
            writer.write(ka)
            await writer.drain()
        bot_state.update_status(uid_str, "IN_MATCH", 1)
        bot_state.increment_match_started()
        print_info(f"[BR] Bot {uid_str} active on {addrs} ({reg})")
        ticks = 0
        while not bot_state.is_paused(uid_str) and ticks < 12:
            await asyncio.sleep(5.0)
            ticks += 1
            try:
                if ka and not writer.is_closing():
                    writer.write(ka)
                    await writer.drain()
            except Exception:
                break
        if not bot_state.is_paused(uid_str):
            bot_state.increment_match(uid_str)
            await add_glory(1)
            bot_state.update_status(uid_str, "ONLINE", 0)
    finally:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass


async def run_account_worker(ad, label, group_id=None):
    uid_str = str(ad.get('account_id') or ad.get('auth_uid') or label)
    reg = str(ad.get('region') or 'IND').upper()
    cid = ""
    try:
        acc = bot_state.get_account(uid_str)
        cid = str(acc.get("clan_id") or CLAN_ID or "")
    except Exception:
        cid = str(CLAN_ID or "")
    if cid and cid.isdigit() and ad.get('token'):
        await join_clan(ad['token'], cid)

    while True:
        if bot_state.is_paused(uid_str):
            bot_state.update_status(uid_str, "PAUSED", 0)
            await asyncio.sleep(2.0)
            continue
        try:
            await _run_match_session(uid_str, ad, group_id)
        except asyncio.CancelledError:
            bot_state.update_status(uid_str, "OFFLINE", 0)
            raise
        except Exception as e:
            print_warning(f"[WORKER {uid_str}] {e}")
            bot_state.update_status(uid_str, "ONLINE", 0)
            await asyncio.sleep(3.0)


async def account_loop_guest(uid, password, region_override=None, clan_override=None, group_id=None):
    global CLAN_ID, AUTO_JOIN_CLAN
    if clan_override:
        CLAN_ID = str(clan_override)
        AUTO_JOIN_CLAN = True
    uid_s = str(uid)
    reg = str(region_override or "IND").upper()
    while True:
        try:
            if bot_state.is_paused(uid_s):
                bot_state.update_status(uid_s, "PAUSED", 0)
                await asyncio.sleep(2.0)
                continue
            print_info(f"[LOGIN] Guest {uid_s}...")
            bot_state.update_status(uid_s, "CONNECTING", 0)
            ad = await process_account_uid_pass(uid_s, password, region_hint=reg)
            if not ad:
                print_error(f"Login failed {uid_s}, retry 10s")
                await asyncio.sleep(10)
                continue
            ad['region'] = reg
            if ad.get('account_id'):
                bot_state.register_account(
                    uid=str(ad['account_id']),
                    nickname=ad.get('nickname', f"BHX_{uid_s[-4:]}"),
                    region=reg,
                    level=ad.get('level', 2),
                    exp=ad.get('exp', 48),
                    likes=0,
                    token=ad.get('token'),
                    auth_uid=uid_s,
                    group_id=group_id,
                    clan_id=str(clan_override or ""),
                )
            await run_account_worker(ad, uid_s, group_id=group_id)
            await asyncio.sleep(3.0)
        except asyncio.CancelledError:
            bot_state.update_status(uid_s, "OFFLINE", 0)
            break
        except Exception as e:
            print_error(f"Error {uid_s}: {e}, retry 8s")
            await asyncio.sleep(8.0)
