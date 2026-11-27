"""Fence helpers copied from proto/pk2/pk2.py (fenced_lines, blank_fences) and proto/media/pkmedia.py (section)."""
import re

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


def fenced_lines(text):
    fence = None
    for ln in text.split("\n"):
        m = FENCE.match(ln)
        if fence is None and m:
            fence = m.group(1)
            yield ln, True
        elif fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not ln.strip()[len(m.group(1)):]:
                fence = None
            yield ln, True
        else:
            yield ln, False


def blank_fences(text):
    return "\n".join("" if inside else ln for ln, inside in fenced_lines(text))


def mask_code(text):
    """Same-length mask: fenced lines and inline code spans become spaces, so regex spans map 1:1 onto the original."""
    out = []
    for ln, inside in fenced_lines(text):
        if inside:
            out.append(" " * len(ln))
        else:
            out.append(re.sub(r"(`+)(.+?)\1", lambda m: " " * len(m.group(0)), ln))
    return "\n".join(out)
