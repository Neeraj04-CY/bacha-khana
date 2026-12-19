"""Live progress log so the website can show each agent step while it runs.

The website sends a run_id with /dispatch and polls /progress/{run_id}.
Tools call log() as they work. (One dispatch at a time is enough for this demo.)
"""
import threading
import time

_lock = threading.Lock()
_runs = {}
_current = {"id": None}


def start(run_id):
    with _lock:
        _runs[run_id] = {"steps": [], "done": False}
        _current["id"] = run_id


def log(icon, text):
    run_id = _current["id"]
    if not run_id:
        return
    with _lock:
        run = _runs.setdefault(run_id, {"steps": [], "done": False})
        run["steps"].append({"icon": icon, "text": text, "t": round(time.time(), 2)})


def finish(run_id):
    with _lock:
        if run_id in _runs:
            _runs[run_id]["done"] = True
        if _current["id"] == run_id:
            _current["id"] = None


def get(run_id):
    with _lock:
        run = _runs.get(run_id, {"steps": [], "done": False})
        return {"steps": list(run["steps"]), "done": run["done"]}
