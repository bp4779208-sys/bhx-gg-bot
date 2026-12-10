# -*- coding: utf-8 -*-
import br_engine as _base_engine
from br_engine import *  # noqa: F401,F403

_orig_add_glory = getattr(_base_engine, "add_glory", None)
_orig_run_account_worker = getattr(_base_engine, "run_account_worker", None)


async def add_glory(n: int = 1) -> int:
    try:
        amt = int(n or 0)
    except Exception:
        amt = 0
    bs = getattr(_base_engine, "bot_state", None)
    if bs is not None and callable(getattr(bs, "record_glory_gain", None)):
        bs.record_glory_gain(amt)
    if callable(_orig_add_glory):
        try:
            return await _orig_add_glory(amt)
        except Exception:
            pass
    return amt


async def run_account_worker(ad, label, group_id=None):
    bs = getattr(_base_engine, "bot_state", None)
    cid = ""
    if bs is not None:
        try:
            acc = bs.get_account(ad.get("account_id") or ad.get("auth_uid") or label)
            cid = str(acc.get("clan_id") or "")
        except Exception:
            cid = ""
    if cid and cid.isdigit() and ad.get("token") and callable(getattr(_base_engine, "join_clan", None)):
        try:
            await _base_engine.join_clan(ad["token"], cid)
        except Exception:
            pass
    if callable(_orig_run_account_worker):
        return await _orig_run_account_worker(ad, label, group_id=group_id)
