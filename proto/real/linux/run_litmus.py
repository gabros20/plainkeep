"""Part 5: run every litmus test on every block file system, replay crash states, tabulate.
Writes out/litmus.json and prints a table. Usage: run_litmus.py [fs ...]"""
import itertools
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crashlib as C  # noqa: E402
import litmus  # noqa: E402

FSS = sys.argv[1:] or ["ext4", "xfs", "btrfs", "vfat", "exfat"]
OUT = "/root/pk/out"
REC = "/root/rec/litmus"


def after_ack_states(entries, cap=48, seed=7):
    """Every crash state at the ack instant: all subsets of the writes not yet covered by a flush
    (exhaustive up to 2^6, else `cap` random subsets plus none/all)."""
    m = C.marks_of(entries)
    cut = m["ack"] + 1
    last_f = max([i for i in range(cut) if entries[i][0] == "F"] or [0])
    cand = [i for i in range(last_f, cut) if entries[i][0] == "W" and not entries[i][1]]
    if len(cand) <= 6:
        drops = [frozenset(s) for r in range(len(cand) + 1) for s in itertools.combinations(cand, r)]
    else:
        rng = random.Random(seed)
        drops = {frozenset(), frozenset(cand)} | {frozenset(i for i in cand if rng.random() < 0.5)
                                                   for _ in range(cap)}
        drops = list(drops)
    return cut, cand, drops


def main():
    res = {}
    for fs in FSS:
        for t in litmus.TESTS:
            work = os.path.join(REC, f"{fs}-{t}")
            C.rmtree(work)
            r = C.record(fs, work, ["python3", "-B", os.path.join(C.HERE, "litmus.py"), t])
            if r["rc"]:
                res[f"{fs}/{t}"] = {"error": r["err"][-500:]}
                print(fs, t, "WORKLOAD FAILED", r["err"][-300:], flush=True)
                continue
            e = C.parse(os.path.join(work, "blocks.log"))
            m = C.marks_of(e)
            seg = e[m["start"]:m["ack"]]
            flushes = sum(1 for x in seg if x[0] == "F")
            fua = sum(1 for x in seg if x[0] == "W" and x[1])
            writes = sum(1 for x in seg if x[0] == "W")
            cut, cand, drops = after_ack_states(e)
            obs, durable_all, torn_any = {}, True, False
            img, mnt = os.path.join(work, "crash.img"), os.path.join(work, "rmnt")
            for d in drops:
                C.materialize(os.path.join(work, "base.img"), e, cut, d, img)
                with C.Replay(fs, img, mnt) as rp:
                    if rp.mount_err:
                        o, dur, torn = f"MOUNT FAILED {rp.mount_err[:80]}", False, True
                    else:
                        o, dur, torn = litmus.check(t, mnt)
                obs[o] = obs.get(o, 0) + 1
                durable_all &= dur
                torn_any |= torn
            # before ack: in-order prefixes, torn check only
            pre_torn, pre_obs = 0, {}
            for i in range(m["start"] + 1, m["ack"]):
                if e[i - 1][0] != "W":
                    continue
                C.materialize(os.path.join(work, "base.img"), e, i, frozenset(), img)
                with C.Replay(fs, img, mnt) as rp:
                    o, dur, torn = ("MOUNT FAILED", False, True) if rp.mount_err else litmus.check(t, mnt)
                pre_obs[o] = pre_obs.get(o, 0) + 1
                pre_torn += torn
            os.unlink(img)
            res[f"{fs}/{t}"] = {"fs": fs, "test": t, "desc": litmus.TESTS[t], "writes": writes, "flushes": flushes,
                                "fua": fua, "unflushed_at_ack": len(cand), "states_after_ack": len(drops),
                                "after_ack": obs, "guaranteed": durable_all, "torn_after_ack": torn_any,
                                "before_ack": pre_obs, "torn_before_ack": pre_torn}
            print(f"{fs:6s} {t:20s} w={writes:3d} F={flushes} FUA={fua} unflushed={len(cand)} "
                  f"states={len(drops):3d} guaranteed={durable_all!s:5s} after={obs} before={pre_obs}", flush=True)
            for n in ("base.img", "live.img", "blocks.log"):
                os.unlink(os.path.join(work, n))
        C.save_json(os.path.join(OUT, "litmus.json"), res)
    C.save_json(os.path.join(OUT, "litmus.json"), res)


if __name__ == "__main__":
    main()
