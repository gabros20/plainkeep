"""Shared helpers: text normalisation, metrics, a timed subprocess runner (/usr/bin/time -l)."""
import hashlib, json, re, subprocess, time, unicodedata
from collections import Counter
from pathlib import Path

import jiwer

HERE = Path(__file__).resolve().parent


def norm(s: str) -> str:
    """Case, punctuation and whitespace normalised; accents are kept (a lost ő is an error we want to count)."""
    s = unicodedata.normalize("NFC", s).lower()
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"[^\w\s]|_", " ", s)          # punctuation -> space
    return re.sub(r"\s+", " ", s).strip()


def cer(ref, hyp):
    r, h = norm(ref), norm(hyp)
    return jiwer.cer(r, h) if r else None


def wer(ref, hyp):
    r, h = norm(ref), norm(hyp)
    return jiwer.wer(r, h) if r else None


def bag_f1(ref, hyp):
    """Order-insensitive word F1 (for scanned forms whose annotation order is not reading order)."""
    a, b = Counter(norm(ref).split()), Counter(norm(hyp).split())
    inter = sum((a & b).values())
    if not inter:
        return 0.0
    p, r = inter / sum(b.values()), inter / sum(a.values())
    return 2 * p * r / (p + r)


def sha256(path, bufsize=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(bufsize):
            h.update(chunk)
    return h.hexdigest()


def timed(cmd, timeout=3600, env=None):
    """Run cmd under /usr/bin/time -l. Returns dict(stdout, stderr, wall_s, rss_mb, rc)."""
    t = time.time()
    p = subprocess.run(["/usr/bin/time", "-l", *map(str, cmd)], capture_output=True, text=True, timeout=timeout, env=env)
    wall = time.time() - t
    m = re.search(r"(\d+)\s+maximum resident set size", p.stderr)
    err = "\n".join(l for l in p.stderr.splitlines() if not re.match(r"\s+[\d.]+\s+(real|user|sys)|^\s+\d+\s+[a-z]", l) and "real" not in l[:20])
    return dict(stdout=p.stdout, stderr=err[-2000:], wall_s=wall, rss_mb=round(int(m.group(1)) / 1e6, 1) if m else None, rc=p.returncode)


def probe_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return float(r.stdout.strip())
