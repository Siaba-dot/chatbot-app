"""Projekto užraktas: vienu metu project.json keičia tik vienas veiksmas.

Kiekvienas projekto pakeitimas turi eiti taip: užrakinti → nuskaityti naujausią būseną → pakeisti → įrašyti.
Tada lėtas veiksmas (pvz. įkeliamo klipo apdorojimas) neperrašo tuo metu išsaugotų nustatymų pasenusia kopija.

Užraktas veikia ir tarp gijų (RLock), ir tarp kelių serverio procesų (fcntl.flock failui `.lock`).
Ta pati gija gali jį paimti pakartotinai (pvz. `_save` viduje `_update`).
"""
import contextlib
import os
import threading

try:
    import fcntl
except ImportError:  # Windows – tik vieno proceso užraktas
    fcntl = None

_guard = threading.Lock()
_locks = {}
_held = threading.local()


def _thread_lock(key):
    with _guard:
        return _locks.setdefault(key, threading.RLock())


@contextlib.contextmanager
def locked(pdir):
    """Užrakina vieną projektą (jo aplanką `pdir`)."""
    key = os.path.abspath(pdir)
    held = getattr(_held, "keys", None)
    if held is None:
        held = _held.keys = set()
    if key in held:  # ta pati gija jau laiko – nieko nelaukiam
        yield
        return
    with _thread_lock(key):
        fh = None
        if fcntl is not None and os.path.isdir(key):
            fh = open(os.path.join(key, ".lock"), "a")
            fcntl.flock(fh, fcntl.LOCK_EX)
        held.add(key)
        try:
            yield
        finally:
            held.discard(key)
            if fh is not None:
                fcntl.flock(fh, fcntl.LOCK_UN)
                fh.close()
