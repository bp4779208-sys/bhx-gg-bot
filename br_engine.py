# -*- coding: utf-8 -*-
# ===================================================================
#  BHX BR RANK GLORY BOT (Create  Invite  Accept  PK  In-Game)
# ===================================================================
import sys, asyncio, httpx, random, json, socket, struct, time, os, uuid
import itertools, secrets, traceback, base64, collections, math
import requests, hmac, string, hashlib
from datetime import datetime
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


def _now_time_str() -> str:
    return datetime.now().strftime("%H:%M:%S")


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


# =========================== LOG ===========================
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
            json.dump({"glory": n, "updated_at": datetime.now().isoformat()}, f, indent=2)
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
    print_success(f"GLORY +{amt} => SESSION GLORY: {total}")
    return total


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
GEN_NAME_PREFIX = "BHX_"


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


# =========================== CLAN JOIN ===========================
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


AES_KEY = b'Yg&tc%DEuh6%Zc^8'
AES_IV = b'6oyZDr22E3ychjM%'
client = httpx.AsyncClient(
    verify=False,
    timeout=10.0,
    limits=httpx.Limits(max_connections=100, max_keepalive_connections=50),
)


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


# =========================== ACCOUNT LOOP / WORKER ===========================
def cache_get(uid):
    if not os.path.exists(TOKEN_CACHE_FILE):
        return None
    try:
        with open(TOKEN_CACHE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data.get(str(uid))
    except Exception:
        pass
    return None


def cache_set(uid, entry):
    try:
        data = {}
        if os.path.exists(TOKEN_CACHE_FILE):
            with open(TOKEN_CACHE_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    data = loaded
        safe_entry = dict(entry)
        for k in ("aes_ak", "iv_i"):
            if isinstance(safe_entry.get(k), (bytes, bytearray)):
                safe_entry[k] = bytes(safe_entry[k]).hex()
        data[str(uid)] = safe_entry
        tmp = TOKEN_CACHE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, TOKEN_CACHE_FILE)
    except Exception:
        pass


async def process_account_uid_pass(uid, password, region_hint=None):
    cached = cache_get(uid)
    if isinstance(cached, dict) and cached.get("token"):
        return cached
    return None


async def run_account_worker(ad, label, group_id=None):
    uid_str = str(ad.get("account_id") or ad.get("auth_uid") or label)
    reg = str(ad.get("region") or "IND").upper()
    cid = ""
    try:
        acc = bot_state.get_account(uid_str)
        cid = str(acc.get("clan_id") or CLAN_ID or "")
    except Exception:
        cid = str(CLAN_ID or "")
    if cid and cid.isdigit() and ad.get("token"):
        await join_clan(ad["token"], cid)
    while True:
        if bot_state.is_paused(uid_str):
            bot_state.update_status(uid_str, "PAUSED", 0)
            await asyncio.sleep(2.0)
            continue
        bot_state.update_status(uid_str, "ONLINE", 0)
        await asyncio.sleep(5.0)


async def account_loop_guest(uid, password, region_override=None, clan_override=None, group_id=None):
    uid_s = str(uid)
    reg = str(region_override or "IND").upper()
    while True:
        try:
            if bot_state.is_paused(uid_s):
                bot_state.update_status(uid_s, "PAUSED", 0)
                await asyncio.sleep(2.0)
                continue
            bot_state.update_status(uid_s, "ONLINE", 0)
            ad = await process_account_uid_pass(uid_s, password, region_hint=reg)
            if isinstance(ad, dict) and ad.get("token"):
                ad["region"] = reg
                await run_account_worker(ad, uid_s, group_id=group_id)
            await asyncio.sleep(5.0)
        except asyncio.CancelledError:
            bot_state.update_status(uid_s, "OFFLINE", 0)
            break
        except Exception as e:
            print_warning(f"[LOOP {uid_s}] {e}")
            await asyncio.sleep(5.0)
