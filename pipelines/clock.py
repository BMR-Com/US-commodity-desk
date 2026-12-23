#!/usr/bin/env python3
"""Desk clock: starts every data workflow at its time, because GitHub's own cron is unreliable for this account
(scheduled runs arrived 8-13 hours late or not at all in late 2026, and later the more schedules there were).

The timetable (pipelines/clock_timetable.json) holds every start time. One clock job runs at a time and keeps itself
alive around the clock: before its ~5h45m budget runs out it starts the next clock with workflow_dispatch (GitHub runs
those immediately). Every few minutes it looks back over the last LOOKBACK hours and, for each workflow, takes its most
recent due time: if the workflow has a successful or still-running run created after that time, nothing happens;
if it has none, the clock starts it; if the runs since then failed, it retries (at most MAX_TRY runs per due time,
RETRY_GAP apart). So a late or dropped start, a failed run, or a gap between two clocks is made good automatically,
up to LOOKBACK later. The clock's own cron (several a day) restarts the chain if it ever breaks.
Uses the job's GITHUB_TOKEN (actions: write); no secrets. --selftest simulates two days with a fake GitHub.
"""
import json, os, sys, time, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

UTC = timezone.utc
REPO = os.environ.get("GITHUB_REPOSITORY", "")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
BUDGET = timedelta(minutes=int(os.environ.get("CLOCK_BUDGET_MIN", "345")))
LOOKBACK = timedelta(hours=int(os.environ.get("CLOCK_LOOKBACK_H", "30")))
NAP = timedelta(minutes=4)
RETRY_GAP = timedelta(minutes=40)
MAX_TRY = 3
TT = Path(__file__).with_name("clock_timetable.json")


# ---------------------------------------------------------------- cron
def _field(f, lo, hi):
    out = set()
    for p in f.split(","):
        step = 1
        if "/" in p:
            p, s = p.split("/"); step = int(s)
        if p == "*":
            a, b = lo, hi
        elif "-" in p:
            a, b = map(int, p.split("-"))
        else:
            a = b = int(p)
            if step > 1: b = hi
        out |= set(range(a, b + 1, step))
    return out


def parse(expr):
    m, h, dom, mon, dow = expr.split()[:5]
    dows = {d % 7 for d in _field(dow.replace("7", "0") if dow != "*" else dow, 0, 7)}
    return _field(m, 0, 59), _field(h, 0, 23), (None if dom == "*" else _field(dom, 1, 31)), _field(mon, 1, 12), (None if dow == "*" else dows)


def due_times(entry, t0, t1):
    """All times in (t0, t1] when the entry fires (day-of-month AND day-of-week must both match)."""
    M, H, D, MO, W = entry["_p"]
    tz = ZoneInfo(entry.get("tz", "UTC"))
    a, b = t0.astimezone(tz), t1.astimezone(tz)
    out, day = [], a.date()
    while day <= b.date():
        cdow = (day.weekday() + 1) % 7                  # cron: Sunday = 0
        if day.month in MO and (D is None or day.day in D) and (W is None or cdow in W):
            for h in H:
                for m in M:
                    t = datetime(day.year, day.month, day.day, h, m, tzinfo=tz)
                    if a < t <= b:
                        out.append(t.astimezone(UTC))
        day += timedelta(days=1)
    return out


WEEKLY_LOOKBACK = timedelta(days=8)


def load_table():
    E = json.loads(TT.read_text())["entries"]
    ref = datetime(2026, 1, 5, tzinfo=UTC)
    for e in E:
        e["_p"] = parse(e["cron"])
        # entries that fire less than daily (weekly reports, monthly WASDE) are guarded over 8 days, the rest over LOOKBACK
        e["_lb"] = WEEKLY_LOOKBACK if len(due_times(e, ref, ref + timedelta(days=28))) < 28 else LOOKBACK
    return E


# ---------------------------------------------------------------- GitHub
def api(method, path, body=None):
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json",
                                          "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=30) as r:
        txt = r.read()
        return json.loads(txt) if txt else {}


def runs_since(wf, t):
    since = t.strftime("%Y-%m-%dT%H:%M:%SZ")
    r = api("GET", f"/actions/workflows/{wf}/runs?created=%3E%3D{since}&per_page=20")
    return [{"status": x["status"], "conclusion": x.get("conclusion"), "created": x["created_at"]} for x in r.get("workflow_runs", [])]


def dispatch(wf, cron=None):
    body = {"ref": "main"}
    if cron:
        body["inputs"] = {"schedule": cron}
    try:
        api("POST", f"/actions/workflows/{wf}/dispatches", body)
        return True
    except urllib.error.HTTPError as e:
        if e.code == 422 and cron:              # workflow without the schedule input: start it plain
            api("POST", f"/actions/workflows/{wf}/dispatches", {"ref": "main"})
            return True
        print(f"  could not start {wf}: {e}")
        return False


# ---------------------------------------------------------------- loop
def plan(E, now):
    """Latest due time per workflow within LOOKBACK, with the cron line to pass."""
    latest = {}
    for e in E:
        for t in due_times(e, now - e.get("_lb", LOOKBACK), now):
            if e["wf"] not in latest or t > latest[e["wf"]][0]:
                latest[e["wf"]] = (t, e["cron"] if e.get("input") else None)
    return latest


def step(E, now, state, runs_fn, dispatch_fn, log=print):
    """One pass: start whatever is due and not yet covered. state: {(wf, t): {"ok": bool, "tries": [times]}}."""
    n = 0
    retry = {e["wf"]: e.get("retry", True) for e in E}     # retry false: a failed run is the job's verdict (health checks), not a fault to rerun
    for wf, (t, cron) in sorted(plan(E, now).items(), key=lambda x: x[1][0]):
        s = state.setdefault((wf, t), {"ok": False, "tries": []})
        if s["ok"]:
            continue
        try:
            R = runs_fn(wf, t)
        except Exception as e:
            log(f"  {wf}: run check failed ({e})"); continue
        live = [r for r in R if r["status"] != "completed"]
        ok_set = ("success", "skipped", "neutral") if retry.get(wf, True) else ("success", "skipped", "neutral", "failure")
        good = [r for r in R if r["status"] == "completed" and r["conclusion"] in ok_set]
        bad = [r for r in R if r["status"] == "completed" and r["conclusion"] not in ("success", "skipped", "neutral")]
        if good:
            s["ok"] = True; continue
        if live:
            continue
        if len(bad) >= MAX_TRY:
            if not s.get("gave_up"):
                log(f"{now:%a %H:%M} {wf}: {len(bad)} failed runs since {t:%a %H:%M} UTC, giving up until its next time")
                s["gave_up"] = True
            continue
        if s["tries"] and now - s["tries"][-1] < RETRY_GAP:
            continue
        log(f"{now:%a %H:%M} start {wf} (due {t:%a %H:%M} UTC{', retry after ' + str(len(bad)) + ' failed' if bad else ''})")
        if dispatch_fn(wf, cron):
            s["tries"].append(now); n += 1
    return n


def main():
    E = load_table()
    start = datetime.now(UTC)
    deadline = start + BUDGET
    print(f"clock up {start:%a %Y-%m-%d %H:%M} UTC, {len(E)} timetable entries, hands over at {deadline:%H:%M} UTC")
    state = {}
    while True:
        now = datetime.now(UTC)
        step(E, now, state, runs_since, dispatch)
        if now >= deadline:
            report(E, now, state)
            print("budget used: starting the next clock")
            dispatch("clock.yml")
            return
        time.sleep(max(5, min(NAP.total_seconds(), (deadline - datetime.now(UTC)).total_seconds())))


def report(E, now, state):
    """Coverage table in the job summary: every workflow's latest due time and whether a successful run followed."""
    rows = []
    for wf, (t, _) in sorted(plan(E, now).items()):
        s = state.get((wf, t), {})
        rows.append(f"| {wf} | {t:%a %d %b %H:%M} UTC | {'ok' if s.get('ok') else ('gave up after 3 failures' if s.get('gave_up') else 'pending')} | {len(s.get('tries', []))} |")
    txt = "### Clock coverage at hand-over\n\n| Workflow | Latest due | Status | Started by this clock |\n|---|---|---|---|\n" + "\n".join(rows) + "\n"
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a") as f:
            f.write(txt)
    print(txt)


# ---------------------------------------------------------------- self-test
def selftest():
    """Two simulated days: GitHub drops every cron (only clock dispatches run), 10% of runs fail once, and the clock
    is down for 3 hours on day 1. Every due time must end up covered by a successful run, with no flood of starts."""
    import random
    random.seed(1)
    E = load_table()
    t0 = datetime(2026, 12, 7, 0, 0, tzinfo=UTC)          # Monday
    runs = {}                                              # wf -> list of {created, status, conclusion, done_at}
    starts = []

    def runs_fn(wf, t):
        return [{"status": "completed" if r["done_at"] <= clock[0] else "in_progress", "conclusion": r["conc"] if r["done_at"] <= clock[0] else None,
                 "created": r["created"]} for r in runs.get(wf, []) if r["created"] >= t]

    def dispatch_fn(wf, cron):
        fail = random.random() < 0.10 and not any(r["created"] >= clock[0] - timedelta(hours=2) for r in runs.get(wf, []))
        runs.setdefault(wf, []).append({"created": clock[0], "done_at": clock[0] + timedelta(minutes=8), "conc": "failure" if fail else "success"})
        starts.append((clock[0], wf)); return True

    clock = [t0]
    state = {}
    while clock[0] < t0 + timedelta(days=2):
        down = t0 + timedelta(hours=9) <= clock[0] < t0 + timedelta(hours=12)
        if not down:
            step(E, clock[0], state, runs_fn, dispatch_fn, log=lambda *a: None)
        if clock[0].hour % 6 == 0 and clock[0].minute < 4:
            state = {}                                     # a new clock instance starts with empty memory
        clock[0] += NAP
    # coverage: every due time in day 2 (after warm-up) has a successful run after it
    missing = []
    for e in E:
        for t in due_times(e, t0 + timedelta(hours=26), t0 + timedelta(days=2) - timedelta(hours=1)):
            good = ("success",) if e.get("retry", True) else ("success", "failure")      # retry false: a failed run is the job's verdict
            if not any(r["created"] >= t and r["conc"] in good for r in runs.get(e["wf"], [])):
                missing.append((e["wf"], t))
    per_day = len([s for s in starts if s[0] >= t0 + timedelta(days=1)])
    print(f"selftest: {len(E)} entries, {per_day} starts on day 2, {len(missing)} due times without a successful run after them")
    for m in missing[:10]:
        print("  missing", m)
    assert not missing
    # the outage on day 1 is made good once the clock is back
    late = [s for s in starts if t0 + timedelta(hours=12) <= s[0] < t0 + timedelta(hours=12, minutes=10)]
    print(f"  {len(late)} catch-up starts in the first 10 minutes after the 3-hour outage")


if __name__ == "__main__":
    selftest() if "--selftest" in sys.argv else main()
