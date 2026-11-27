"""Loads the unmodified 0.6 prototype code copied into legacy06/ under distinct module names
(legacy06/cite.py would otherwise clash with this folder's cite.py)."""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, "legacy06", file))
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


fences = _load("fences", "fences.py")  # legacy06/cite.py does `from fences import fenced_lines`
cite06 = _load("cite06", "cite.py")
grants06 = _load("grants06", "grants.py")
