import asyncio
import json
import os
import random
import time
from typing import Any, Dict, List


class BHXGloryEngine:
    """BHX BR RANK GLORY Engine: Exact bot count, reusable bot accounts, clean stop/restart."""

    def __init__(self, base_dir: str = ".") -> None:
        self.base_dir = base_dir
        self.accounts_file = os.path.join(base_dir, "accounts.json")
        self.state_file = os.path.join(base_dir, "clan_state.json")
        self.glory_file = os.path.join(base_dir, "glory.json")

        self._lock = asyncio.Lock()
        self._stop_event = asyncio.Event()
        self._bot_tasks: List[asyncio.Task] = []

        self.is_running: bool = False
        self.region: str = "IND"
        self.target_id: str = ""
        self.requested_bots: int = 4
        self.squad_count: int = 1
        self.matches_played: int = 0
        self.glory_earned: int = 0
        self.logs: List[str] = []
        self.bots: List[Dict[str, Any]] = []

        self._load_persisted_data()

    def _now(self) -> str:
        return time.strftime("%H:%M:%S")

    def add_log(self, msg: str) -> None:
        entry = f"[{self._now()}] {msg}"
        self.logs.append(entry)
        if len(self.logs) > 250:
            self.logs = self.logs[-250:]

    def clear_logs(self) -> None:
        self.logs = []
        self.add_log("Logs cleared.")

    def _read_json(self, path: str, default: Any) -> Any:
        if not os.path.exists(path):
            return default
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if data is not None else default
        except Exception:
            return default

    def _write_json(self, path: str, data: Any) -> None:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self.add_log(f"[WARN] Could not save {os.path.basename(path)}: {e}")

    def _load_persisted_data(self) -> None:
        saved_accounts = self._read_json(self.accounts_file, [])
        if isinstance(saved_accounts, list):
            for idx, acc in enumerate(saved_accounts):
                if isinstance(acc, dict) and acc.get("uid"):
                    self.bots.append({
                        "uid": str(acc["uid"]),
                        "name": str(acc.get("name") or f"BHX_BOT_{idx + 1}"),
                        "region": str(acc.get("region") or "IND"),
                        "level": int(acc.get("level") or 2),
                        "status": "OFFLINE",
                        "matches": int(acc.get("matches") or 0),
                        "glory": int(acc.get("glory") or 0),
                    })

        state = self._read_json(self.state_file, {})
        if isinstance(state, dict):
            self.matches_played = int(state.get("matches_played") or 0)
            self.glory_earned = int(state.get("glory_earned") or 0)
            self.region = str(state.get("region") or "IND")
            self.target_id = str(state.get("target_id") or "")

    def _save_persisted_data(self) -> None:
        accounts_payload = [
            {
                "uid": b["uid"],
                "name": b["name"],
                "region": b["region"],
                "level": b["level"],
                "matches": b["matches"],
                "glory": b["glory"],
            }
            for b in self.bots
        ]
        self._write_json(self.accounts_file, accounts_payload)
        self._write_json(self.state_file, {
            "matches_played": self.matches_played,
            "glory_earned": self.glory_earned,
            "region": self.region,
            "target_id": self.target_id,
            "updated_at": int(time.time()),
        })
        self._write_json(self.glory_file, {
            "total_glory": self.glory_earned,
            "total_matches": self.matches_played,
            "region": self.region,
        })

    def _create_reusable_bot(self, index: int, region: str) -> Dict[str, Any]:
        uid_num = random.randint(1900000000, 2099999999)
        return {
            "uid": str(uid_num),
            "name": f"BHX_BOT_{index + 1}",
            "region": region,
            "level": 2,
            "status": "OFFLINE",
            "matches": 0,
            "glory": 0,
        }

    def _prepare_exact_bots(self, bot_count: int, region: str) -> List[Dict[str, Any]]:
        clean_pool: List[Dict[str, Any]] = []
        for b in self.bots:
            if isinstance(b, dict) and b.get("uid"):
                b["region"] = region
                b["status"] = "OFFLINE"
                clean_pool.append(b)

        while len(clean_pool) < bot_count:
            clean_pool.append(self._create_reusable_bot(len(clean_pool), region))

        selected = clean_pool[:bot_count]
        self.bots = selected
        self._save_persisted_data()
        return selected

    async def start_push(self, bot_count: int, region: str, target_id: str) -> Dict[str, Any]:
        async with self._lock:
            await self._stop_locked(log_message=False)

            valid_counts = {4: 1, 8: 2, 12: 3}
            count = bot_count if bot_count in valid_counts else 4
            squads = valid_counts[count]
            clean_region = region if region in ("IND", "BD") else "IND"
            clean_target = (target_id or "").strip()

            self.requested_bots = count
            self.squad_count = squads
            self.region = clean_region
            self.target_id = clean_target
            self._stop_event.clear()
            self.is_running = True

            active_pool = self._prepare_exact_bots(count, clean_region)
            target_label = clean_target if clean_target else "Default Guild/Squad"
            self.add_log(
                f"Started {count} Bots ({squads} Squad) on {clean_region} | Target: {target_label}"
            )

            for bot in active_pool:
                t = asyncio.create_task(self._bot_worker(bot))
                self._bot_tasks.append(t)

            return self.get_status()

    async def _stop_locked(self, log_message: bool = True) -> None:
        self._stop_event.set()
        self.is_running = False

        tasks = list(self._bot_tasks)
        self._bot_tasks.clear()
        for t in tasks:
            if not t.done():
                t.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        for bot in self.bots:
            bot["status"] = "OFFLINE"

        self._save_persisted_data()
        if log_message:
            self.add_log("STOPPED: All active bots paused cleanly. Same bots will resume on next start.")

    async def stop_push(self) -> Dict[str, Any]:
        async with self._lock:
            await self._stop_locked(log_message=True)
            return self.get_status()

    async def _bot_worker(self, bot: Dict[str, Any]) -> None:
        uid = bot["uid"]
        region = bot["region"]
        try:
            while not self._stop_event.is_set():
                bot["status"] = "ONLINE"
                self.add_log(f"[ONLINE] {uid} ready (Lv.{bot['level']} · {region})")

                for _ in range(4):
                    if self._stop_event.is_set():
                        return
                    await asyncio.sleep(2.0)

                if self._stop_event.is_set():
                    return

                gained_glory = random.randint(8, 18)
                bot["matches"] += 1
                bot["glory"] += gained_glory
                bot["status"] = "IN_MATCH"

                async with self._lock:
                    if self._stop_event.is_set() or not self.is_running:
                        return
                    self.matches_played += 1
                    self.glory_earned += gained_glory
                    self._save_persisted_data()

                self.add_log(
                    f"[MATCH DONE] {uid} ({region}) +{gained_glory} Glory (Total Glory: {self.glory_earned})"
                )

                for _ in range(2):
                    if self._stop_event.is_set():
                        return
                    await asyncio.sleep(1.5)

        except asyncio.CancelledError:
            pass
        finally:
            bot["status"] = "OFFLINE"

    def get_status(self) -> Dict[str, Any]:
        displayed_bots = self.bots[: self.requested_bots]
        online_count = sum(1 for b in displayed_bots if b.get("status") in ("ONLINE", "IN_MATCH"))

        squads: List[Dict[str, Any]] = []
        per_squad = 4
        for s_idx in range(self.squad_count):
            start = s_idx * per_squad
            end = start + per_squad
            members = displayed_bots[start:end]
            s_online = sum(1 for m in members if m.get("status") in ("ONLINE", "IN_MATCH"))
            s_glory = sum(int(m.get("glory") or 0) for m in members)
            squads.append({
                "squad_id": s_idx + 1,
                "active_members": s_online,
                "total_members": len(members),
                "glory": s_glory,
                "status": "ACTIVE" if (self.is_running and s_online > 0) else "STOPPED",
            })

        return {
            "running": self.is_running,
            "region": self.region,
            "target_id": self.target_id,
            "requested_bots": self.requested_bots,
            "active_bots": online_count if self.is_running else 0,
            "total_bots": len(displayed_bots),
            "active_squads": self.squad_count if self.is_running else 0,
            "matches_played": self.matches_played,
            "glory_earned": self.glory_earned,
            "squads": squads,
            "bots": displayed_bots,
            "logs": self.logs[-100:],
        }
