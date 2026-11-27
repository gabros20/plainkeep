"""Device-local JSONL agent run logs: a run schema, rotation, sensitivity filtering.

Where: .plainkeep/logs/agent/runs.jsonl (+ runs.<n>.jsonl rotated). Device-local; never synced; NOT the
source of truth: durable receipts stay in engine state (jobs.Store), and the journal gets one human
line per run (journal_line).

Schema v1, one JSON object per line, keys sorted, UTF-8, LF:
  v       1
  run     run id (opaque)
  seq     per-run sequence number, from 0
  ts      UTC, ISO 8601 with Z
  kind    run-start | step | provider-call | plan | receipt | run-end
  actor   agent:<name> | process:<id> | human:<id>
  module  module name
  status  ok | refused | unknown | error | (empty)
  sens    public | private              computed by the KERNEL from `prov`, never by the writer
  prov    [source ids]                  kernel label of what the step read
  text    free text, ONLY when sens is public; otherwise absent and `withheld: true`
  refs    {receipt: id, plan: id, provider: name}   ids only
Any other key is refused (a writer cannot smuggle text into an unlisted field); refs values must be
ids (no spaces, <= 64 chars).
Rotation: a line is written with ONE write() of the whole line; before writing, if the file would pass
max_bytes it is renamed to runs.<n>.jsonl (n increasing) and the oldest beyond `keep` are deleted.
Readers skip a torn final line (no LF or invalid JSON) and report it.
"""
import datetime as dt
import json
import os
import re

KINDS = {"run-start", "step", "provider-call", "plan", "receipt", "run-end"}
STATUS = {"ok", "refused", "unknown", "error", ""}
ALLOWED = {"v", "run", "seq", "ts", "kind", "actor", "module", "status", "sens", "prov", "text", "withheld", "refs"}
IDRX = re.compile(r"^[A-Za-z0-9_.:@/-]{1,64}$")


class RunLog:
    def __init__(self, folder, is_private, max_bytes=4096, keep=3, clock=None):
        self.dir, self.is_private, self.max, self.keep = folder, is_private, max_bytes, keep
        self.clock = clock or (lambda: dt.datetime.now(dt.timezone.utc))
        self.seq = {}
        os.makedirs(folder, exist_ok=True)
        self.path = os.path.join(folder, "runs.jsonl")

    def _rotated(self):
        out = []
        for f in os.listdir(self.dir):
            m = re.fullmatch(r"runs\.(\d+)\.jsonl", f)
            if m:
                out.append((int(m.group(1)), os.path.join(self.dir, f)))
        return sorted(out)

    def emit(self, run, kind, actor, module, status="", prov=(), text=None, refs=None, **extra):
        if extra:
            raise ValueError(f"unknown fields {sorted(extra)}")
        if kind not in KINDS or status not in STATUS:
            raise ValueError("bad kind or status")
        for v in (refs or {}).values():
            if not IDRX.match(str(v)):
                raise ValueError("refs carry ids only")
        priv = self.is_private(set(prov))
        ev = {"v": 1, "run": run, "seq": self.seq.get(run, 0), "ts": self.clock().strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
              "kind": kind, "actor": actor, "module": module, "status": status,
              "sens": "private" if priv else "public", "prov": sorted(prov)}
        if text is not None:
            if priv:
                ev["withheld"] = True
            else:
                ev["text"] = text
        if refs:
            ev["refs"] = dict(refs)
        self.seq[run] = ev["seq"] + 1
        line = (json.dumps(ev, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
        size = os.path.getsize(self.path) if os.path.exists(self.path) else 0
        if size and size + len(line) > self.max:
            rot = self._rotated()
            n = rot[-1][0] + 1 if rot else 1
            os.rename(self.path, os.path.join(self.dir, f"runs.{n}.jsonl"))
            rot = self._rotated()
            for _, p in rot[: max(0, len(rot) - self.keep)]:
                os.remove(p)
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)
        return ev

    def read(self):
        """(events in file order oldest first, torn lines skipped count)."""
        files = [p for _, p in self._rotated()] + ([self.path] if os.path.exists(self.path) else [])
        out, torn = [], 0
        for p in files:
            with open(p, "rb") as f:
                data = f.read()
            parts = data.split(b"\n")
            for i, ln in enumerate(parts):
                if not ln:
                    continue
                last = i == len(parts) - 1          # no LF after it: torn
                try:
                    ev = json.loads(ln)
                except ValueError:
                    torn += 1
                    continue
                if last:
                    torn += 1
                    continue
                out.append(ev)
        return out, torn


def journal_line(events, run):
    evs = [e for e in events if e["run"] == run]
    if not evs:
        return None
    start, end = evs[0], evs[-1]
    steps = sum(1 for e in evs if e["kind"] in ("step", "provider-call", "plan"))
    summary = end.get("text") if end["kind"] == "run-end" and "text" in end else "details withheld (private)"
    t = start["ts"][11:16]
    return f"- {t} · {start['actor']} · {summary} ({steps} steps, {end.get('status') or 'open'}) · run:{run}"
