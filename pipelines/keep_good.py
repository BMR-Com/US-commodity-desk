"""Runs before every job saves its data: a file that came back empty, unreadable or much shorter does not replace the good copy.

For each changed data file, compared with the copy in the repo:
  empty, unreadable, or under 15% of its former size   the good copy is put back, however often this happens
  15-60% of its former size                            the good copy is put back for up to 3 days; if the source still sends the
                                                       shorter version after that it is accepted as a real change
New data is saved as soon as a full file arrives. What was held back is listed in data/kept.json (not shown on the site).
"""
import gzip, json, subprocess, sys
from datetime import date
from pathlib import Path

LOG = Path("data/kept.json")
BY_DESIGN = ("data/ice_staging/", "data/ice_raw/", "data/options/", "data/news/", "data/brief/", "inbox/", "data/kept.json",
             "data/status.json", "data/watchdog.json")     # these grow and shrink with contracts, uploads and headlines
MIN = 400                                                   # bytes; smaller files are notes and counters


def git(*a, text=True):
    return subprocess.run(["git", *a], capture_output=True, text=text)


def readable(path, raw):
    try:
        if path.endswith(".gz"):
            raw = gzip.decompress(raw); path = path[:-3]
        t = raw.decode("utf-8")
        if path.endswith(".json"):
            return json.loads(t) not in ({}, [], None, "")
        return len([x for x in t.splitlines()[:3] if x.strip()]) > 1    # a heading alone is empty
    except Exception:
        return False


def verdict(path, old, new):
    """'empty', 'short' or None for one file."""
    if len(old) < MIN or path.startswith(BY_DESIGN) or not path.endswith((".json", ".csv", ".gz")) or not readable(path, old):
        return None
    if not readable(path, new) or len(new) < .15 * len(old):
        return "empty"
    return "short" if len(old) >= 2000 and len(new) < .6 * len(old) else None


def main():
    today = date.today()
    try:
        log = json.loads(LOG.read_text())
    except Exception:
        log = {}
    before = json.dumps(log, sort_keys=True)
    for p in git("diff", "--name-only", "--diff-filter=M", "HEAD").stdout.splitlines():
        f = Path(p)
        if not f.exists() or not p.endswith((".json", ".csv", ".gz")):
            continue
        old, new = git("show", f"HEAD:{p}", text=False).stdout, f.read_bytes(); v = verdict(p, old, new)
        since = log.get(p, {}).get("since", today.isoformat())
        if v == "empty" or (v == "short" and (today - date.fromisoformat(since)).days < 3):
            git("checkout", "HEAD", "--", p)
            log[p] = {"since": since, "last": today.isoformat(), "why": v, "good": len(old), "received": len(new)}
            print(f"::warning::{p}: received {len(new)} bytes ({v}) against {len(old)} on file; the good copy was kept")
        else:
            log.pop(p, None)
    log = {k: x for k, x in log.items() if (today - date.fromisoformat(x["last"])).days <= 14}
    if json.dumps(log, sort_keys=True) != before:
        LOG.parent.mkdir(exist_ok=True); LOG.write_text(json.dumps(log, indent=1, sort_keys=True)); git("add", str(LOG))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:                                  # the check must never stop a job from saving
        print("::warning::keep_good failed:", repr(e)[:200])
