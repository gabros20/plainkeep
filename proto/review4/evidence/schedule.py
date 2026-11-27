"""R23 · Scheduler slots with a timezone, daylight-saving rules and missed-run rules.

A workflow names its own timezone (IANA), never the device's.
  daily at HH:MM (wall clock)   one SLOT per local date; slot key = "<name>@<YYYY-MM-DD>T<HH:MM>[<tz>]".
     gap (the time does not exist, spring forward): the time is read with the offset BEFORE the gap
        (RFC 5545 §3.3.5), so 02:30 in Europe/Budapest on 2026-03-29 fires at 03:30 CEST (01:30Z);
     fold (the time occurs twice, fall back): the FIRST occurrence only (RFC 5545 §3.3.5).
  every N minutes (elapsed)    slots on the UTC timeline from an anchor; key = "<name>@<UTC ISO>".
     A fall-back day has 25 hourly slots and a spring-forward day 23.
Missed runs (device asleep, off, or the app closed) per workflow:
  skip  -> run nothing that is overdue by more than `grace`; record the slots as missed;
  once  -> run the most recent overdue slot, record the others as missed;
  all   -> run each overdue slot in order, at most `max_catchup`, the rest recorded as missed.
Ran and missed slots are recorded durably by key, so a clock moving backwards, a restart or a second
tick never runs a slot twice; the slot key is also the job's idempotency key (jobs.Runner).
"""
import datetime as dt
from zoneinfo import ZoneInfo

UTC = dt.timezone.utc


class Workflow:
    def __init__(self, name, tz, at=None, every_min=None, anchor=None, missed="once", grace_min=15, max_catchup=10):
        self.name, self.tz, self.at, self.every = name, ZoneInfo(tz), at, every_min
        self.tzname = tz
        self.anchor = anchor or dt.datetime(2026, 1, 1, tzinfo=UTC)
        self.missed, self.grace, self.max_catchup = missed, dt.timedelta(minutes=grace_min), max_catchup


def resolve_local(day, hhmm, tz):
    """(fire instant UTC, 'normal'|'gap'|'fold') for a wall time on a local date."""
    h, m = map(int, hhmm.split(":"))
    naive = dt.datetime(day.year, day.month, day.day, h, m)
    first = naive.replace(tzinfo=tz, fold=0)
    second = naive.replace(tzinfo=tz, fold=1)
    u0, u1 = first.astimezone(UTC), second.astimezone(UTC)
    back = u0.astimezone(tz).replace(tzinfo=None)
    if back != naive:
        # gap: Python's fold=0 for a missing time uses the offset before the transition (= RFC 5545)
        return u0, "gap"
    if u0 != u1:
        return min(u0, u1), "fold"
    return u0, "normal"


def slots(wf, start, end):
    """[(key, fire_utc, kind)] with start < fire <= end."""
    out = []
    if wf.at:
        d = start.astimezone(wf.tz).date() - dt.timedelta(days=1)
        last = end.astimezone(wf.tz).date() + dt.timedelta(days=1)
        while d <= last:
            fire, kind = resolve_local(d, wf.at, wf.tz)
            if start < fire <= end:
                out.append((f"{wf.name}@{d.isoformat()}T{wf.at}[{wf.tzname}]", fire, kind))
            d += dt.timedelta(days=1)
    else:
        step = dt.timedelta(minutes=wf.every)
        n = max(0, int((start - wf.anchor) / step))
        t = wf.anchor + n * step
        while t <= end:
            if t > start:
                out.append((f"{wf.name}@{t.strftime('%Y-%m-%dT%H:%MZ')}", t, "elapsed"))
            t += step
    return out


class Scheduler:
    def __init__(self, workflows):
        self.wfs = {w.name: w for w in workflows}
        self.done = {}            # key -> "ran" | "missed"   (durable in a real engine)
        self.checked = {}         # name -> UTC instant up to which slots were considered
        self.runs = []

    def tick(self, now):
        """Called whenever the device is awake. `now` is UTC (the device's tz is irrelevant)."""
        for wf in self.wfs.values():
            since = self.checked.get(wf.name, now - dt.timedelta(minutes=1))
            due = [s for s in slots(wf, min(since, now), now) if s[0] not in self.done]
            self.checked[wf.name] = max(since, now)
            if not due:
                continue
            on_time = [s for s in due if now - s[1] <= wf.grace]
            late = [s for s in due if now - s[1] > wf.grace]
            if wf.missed == "skip":
                run = on_time
            elif wf.missed == "once":
                run = [due[-1]]
            else:
                run = due[-wf.max_catchup:]
            for s in due:
                if s in run:
                    self.done[s[0]] = "ran"
                    self.runs.append((s[0], s[1], now))
                else:
                    self.done[s[0]] = "missed"
            del late


# ---- the naive scheduler the r7 text allows (key = workflow + local wall-clock slot, ticking local time)
def naive_local_minutes(day_start_utc, hours, tz, at):
    """A ticker that wakes every minute, reads the device's LOCAL wall clock, and runs when it reads `at`;
    idempotency key = name + local 'YYYY-MM-DD HH:MM'. Returns the keys it ran."""
    ran = set()
    t = day_start_utc
    for _ in range(hours * 60):
        local = t.astimezone(tz)
        if local.strftime("%H:%M") == at:
            ran.add(local.strftime("%Y-%m-%d %H:%M"))
        t += dt.timedelta(minutes=1)
    return ran
