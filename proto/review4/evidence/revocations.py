"""R23 · Monotonic local memory of revocations, so a restore cannot roll one back.

Replica23 extends the copied 0.7 egress model (egress07.Replica) with a MEMORY: a small SQLite file that
is NOT part of the vault, the device state that backups capture, or anything a restore writes. (On a
real device: the OS application-support folder, keyed by vault id and context.) It holds, insert-only:
  revocations(id, op)          every revocation this device has ever applied or made
  frontier(member, seq, hash)  the highest contiguous segment applied per member (only ever raised)
Rules:
  1. epoch and effectiveness count the union of revocations in the log AND in memory;
  2. a restore (of the log, grants.sqlite, or both) never writes memory; restore() unions, never replaces;
  3. if the held log of some member is shorter than the remembered frontier, the log was REWOUND:
     remote dispatch fails closed (refused:rewound) until the log catches up again;
  4. compaction folds revocations into a compacted base that keeps them (compact()).
Residual (stated, tested): if memory is ALSO restored or lost, the device falls back to the log; a
revocation then returns on the next sync from any member that holds it.
"""
import json
import sqlite3

import egress07


class Replica23(egress07.Replica):
    def __init__(self, name, providers, db_path=":memory:", memory_path=":memory:", lease=None):
        super().__init__(name, providers, db_path, lease)
        self.mem = sqlite3.connect(memory_path)
        self.mem.execute("CREATE TABLE IF NOT EXISTS revocations (id TEXT PRIMARY KEY, op TEXT)")
        self.mem.execute("CREATE TABLE IF NOT EXISTS frontier (member TEXT PRIMARY KEY, seq INTEGER, hash TEXT)")
        self.mem.commit()
        self.compacted = {}   # revocations folded out of compacted segments

    # remember on every path a revocation or segment enters
    def _remember(self):
        for i, rv in super().revocations().items():
            self.mem.execute("INSERT OR IGNORE INTO revocations VALUES (?,?)", (i, json.dumps(rv, sort_keys=True)))
        for m, segs in self.segments.items():
            if segs:
                self.mem.execute("INSERT INTO frontier VALUES (?,?,?) ON CONFLICT(member) DO UPDATE SET "
                                 "seq=excluded.seq, hash=excluded.hash WHERE excluded.seq > frontier.seq",
                                 (m, len(segs) - 1, segs[-1].hash))
        self.mem.commit()

    def append(self, *ops):
        seg = super().append(*ops)
        self._remember()
        return seg

    def receive(self, seg):
        super().receive(seg)
        self._remember()

    def revocations(self):
        out = dict(self.compacted)
        out.update(super().revocations())
        for i, op in self.mem.execute("SELECT id, op FROM revocations"):
            out.setdefault(i, json.loads(op))
        return out

    def rewound(self):
        out = []
        for m, seq, h in self.mem.execute("SELECT member, seq, hash FROM frontier"):
            held = self.segments.get(m, [])
            if len(held) - 1 < seq or (len(held) - 1 >= seq and held[seq].hash != h):
                out.append(m)
        return sorted(out)

    def dispatch(self, cid, is_private=lambda inputs: False):
        row = self.db.execute("SELECT call FROM queue WHERE cid=?", (cid,)).fetchone()
        c = json.loads(row[0])
        if self.providers[c["provider"]]["remote"] and self.rewound():
            self.db.execute("DELETE FROM queue WHERE cid=?", (cid,))
            self.db.commit()
            return "refused:rewound"
        return super().dispatch(cid, is_private)

    def compact(self, member, upto):
        """Fold member's first `upto` segments into a base; revocations in them are kept."""
        for s in self.segments[member][:upto]:
            for o in s.ops:
                if o["op"] == "revoke":
                    self.compacted[o["id"]] = o
        # (the segments stay for the chain check in this model; their ops would be dropped in storage)
