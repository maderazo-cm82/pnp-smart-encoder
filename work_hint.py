"""Kung may naghihintay na client sa ERP para sa PC na ito (PNP, QR, NBI, PrimeOne).

Kasama ito sa sagot ng heartbeat, kaya isang tanong lang ang ipinapadala habang walang ginagawa, sa halip na
hiwalay na tanong ng bawat pila. Ang pagkuha ng client ay sa dating claim pa rin: hindi nagbabago kung aling PC
ang makakakuha. Kapag walang sagot ang ERP (luma, o napuputol ang koneksyon), bawat pila ay nagtatanong gaya ng dati.
Hiwalay na module: iisa ito kahit ang pnp_encoder ay tumatakbo bilang __main__ at ini-import din ng NBI at PrimeOne."""
from __future__ import annotations

import threading
import time

FRESH_SECONDS = 25  # mas luma rito ang sagot ng heartbeat: huwag umasa, magtanong gaya ng dati
BACKUP_SECONDS = 60  # kahit sinabing wala: magtanong pa rin paminsan-minsan

tpl_runner_id = ""  # PrimeOne na tumatakbo sa loob ng program na ito
_lock = threading.Lock()
_work: dict | None = None
_at = 0.0
_asked: dict[str, float] = {}


def update(work) -> None:
    """Sagot ng heartbeat. Hindi dict (lumang ERP): walang alam, kaya magtatanong ang bawat pila."""
    global _work, _at
    with _lock:
        _work = dict(work) if isinstance(work, dict) else None
        _at = time.monotonic()


def age() -> float:
    with _lock:
        return time.monotonic() - _at if _at else float("inf")


def _fresh() -> bool:
    return _work is not None and time.monotonic() - _at <= FRESH_SECONDS


def should_ask(kind: str) -> bool:
    """True kapag dapat nang mag-claim sa pilang ito. Ginagamit na ang sagot: hindi uulitin hanggang sa susunod na heartbeat."""
    with _lock:
        now = time.monotonic()
        if _fresh() and not _work.get(kind) and now - _asked.get(kind, now - BACKUP_SECONDS) < BACKUP_SECONDS:
            return False
        if _work is not None:
            _work[kind] = False
        _asked[kind] = now
        return True


def sleep(kind: str, seconds: float) -> None:
    """Naghihintay, pero gumigising agad kapag sinabi ng ERP na may client na."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        with _lock:
            if _fresh() and _work.get(kind):
                return
        time.sleep(min(0.3, max(0.01, end - time.monotonic())))
