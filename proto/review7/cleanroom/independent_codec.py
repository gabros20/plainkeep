#!/usr/bin/env python3
"""Small clean-room PKF §6–7 / Appendix A C codec oracle.

This file intentionally uses only Python's standard library.  It was written
from the PKF 0.12 normative text, before opening the shared W4 vectors.  The
YAML reader implements the PKF Properties value model needed by the probes and
reports cases it cannot read instead of guessing.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re
import unicodedata
from typing import Any, Iterable


class HeaderError(Exception):
    def __init__(self, diagnostic: str, detail: str | None = None, prior_diagnostics: list[tuple[str, str | None]] | None = None):
        super().__init__(diagnostic)
        self.diagnostic = diagnostic
        self.detail = detail
        self.prior_diagnostics = list(prior_diagnostics or [])


@dataclass(frozen=True)
class Number:
    canonical: str
    significant_digits: int
    integer_part: int
    magnitude: int | None


@dataclass(frozen=True)
class Unsupported:
    source: str


@dataclass
class ReadResult:
    diagnostic: str
    diagnostics: list[tuple[str, str | None]]
    has_header: bool
    readable: bool
    values: dict[str, Any] | None
    canonical_json: bytes | None
    normalized_body: bytes | None
    canonical_bytes: bytes | None
    content_hash: str
    byte_hash: str
    file_error: str | None = None


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _add_diagnostic(diagnostics: list[tuple[str, str | None]], code: str, detail: str | None = None) -> None:
    item = (code, detail)
    if item not in diagnostics:
        diagnostics.append(item)


def _split_lines_keepends(text: str) -> list[str]:
    lines: list[str] = []
    start = 0
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\r" or ch == "\n":
            i += 1
            if ch == "\r" and i < len(text) and text[i] == "\n":
                i += 1
            lines.append(text[start:i])
            start = i
        else:
            i += 1
    if start < len(text):
        lines.append(text[start:])
    return lines


def _without_eol(line: str) -> str:
    if line.endswith("\r\n"):
        return line[:-2]
    if line.endswith("\n") or line.endswith("\r"):
        return line[:-1]
    return line


def _strip_comment(value: str) -> str:
    quote: str | None = None
    escaped = False
    escaped_single_quote = False
    depth = 0
    for i, ch in enumerate(value):
        if quote == '"':
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quote = None
            continue
        if quote == "'":
            if escaped_single_quote:
                escaped_single_quote = False
                continue
            if ch == "'":
                if i + 1 < len(value) and value[i + 1] == "'":
                    escaped_single_quote = True
                    continue
                quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth = max(0, depth - 1)
        elif ch == "#" and depth == 0 and (i == 0 or value[i - 1] in " \t"):
            return value[:i].rstrip(" \t")
    return value.rstrip(" \t")


def _split_key_value(line: str) -> tuple[str, str]:
    quote: str | None = None
    escaped = False
    escaped_single_quote = False
    for i, ch in enumerate(line):
        if quote == '"':
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quote = None
            continue
        if quote == "'":
            if escaped_single_quote:
                escaped_single_quote = False
                continue
            if ch == "'":
                if i + 1 < len(line) and line[i + 1] == "'":
                    escaped_single_quote = True
                    continue
                quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch == ":" and (i + 1 == len(line) or line[i + 1] in " \t"):
            return line[:i], line[i + 1 :].lstrip(" \t")
    raise HeaderError("invalid-header", "not-a-key-line")


def _parse_double_quoted(source: str) -> str:
    if not source.startswith('"'):
        raise HeaderError("invalid-header")
    out: list[str] = []
    i = 1
    escapes = {
        "0": "\x00", "a": "\x07", "b": "\b", "t": "\t", "n": "\n",
        "v": "\x0b", "f": "\x0c", "r": "\r", "e": "\x1b", " ": " ",
        '"': '"', "/": "/", "\\": "\\", "N": "\u0085", "_": "\u00a0",
        "L": "\u2028", "P": "\u2029",
    }
    while i < len(source):
        ch = source[i]
        if ch == '"':
            if source[i + 1 :].strip(" \t"):
                raise HeaderError("invalid-header")
            value = "".join(out)
            if any(0xD800 <= ord(c) <= 0xDFFF for c in value):
                raise HeaderError("invalid-header", "invalid-unicode-scalar")
            return value
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        i += 1
        if i >= len(source):
            raise HeaderError("invalid-header")
        esc = source[i]
        if esc in escapes:
            out.append(escapes[esc])
            i += 1
            continue
        width = {"x": 2, "u": 4, "U": 8}.get(esc)
        if width is None or i + width >= len(source):
            raise HeaderError("invalid-header")
        digits = source[i + 1 : i + 1 + width]
        if not re.fullmatch(r"[0-9A-Fa-f]+", digits):
            raise HeaderError("invalid-header")
        codepoint = int(digits, 16)
        if codepoint > 0x10FFFF or 0xD800 <= codepoint <= 0xDFFF:
            raise HeaderError("invalid-header", "invalid-unicode-scalar")
        out.append(chr(codepoint))
        i += width + 1
    raise HeaderError("invalid-header")


def _parse_single_quoted(source: str) -> str:
    if not source.startswith("'"):
        raise HeaderError("invalid-header")
    out: list[str] = []
    i = 1
    while i < len(source):
        if source[i] != "'":
            out.append(source[i])
            i += 1
            continue
        if i + 1 < len(source) and source[i + 1] == "'":
            out.append("'")
            i += 2
            continue
        if source[i + 1 :].strip(" \t"):
            raise HeaderError("invalid-header")
        value = "".join(out)
        if any(0xD800 <= ord(c) <= 0xDFFF for c in value):
            raise HeaderError("invalid-header", "invalid-unicode-scalar")
        return value
    raise HeaderError("invalid-header")


_DECIMAL_RE = re.compile(
    r"^(?P<sign>[+-]?)(?:(?P<int>[0-9]+)(?:\.(?P<frac>[0-9]*))?|\.(?P<onlyfrac>[0-9]+))(?:[eE](?P<exp>[+-]?[0-9]+))?$"
)


def _number_parts(source: str) -> tuple[str, int, bool] | None:
    """Return normalized digits, base-10 exponent, negative; never uses float/Decimal."""
    if re.fullmatch(r"0x[0-9A-Fa-f]+", source):
        n = int(source[2:], 16)
        digits = str(n)
        return ("0", 0, False) if n == 0 else (digits, 0, False)
    if re.fullmatch(r"0o[0-7]+", source):
        n = int(source[2:], 8)
        digits = str(n)
        return ("0", 0, False) if n == 0 else (digits, 0, False)
    match = _DECIMAL_RE.fullmatch(source)
    if not match:
        return None
    sign = match.group("sign")
    whole = match.group("int") or ""
    frac = match.group("frac") if match.group("int") is not None else match.group("onlyfrac")
    frac = frac or ""
    digits = (whole + frac).lstrip("0")
    exp = int(match.group("exp") or "0") - len(frac)
    if not digits:
        return "0", 0, False
    while digits.endswith("0"):
        digits = digits[:-1]
        exp += 1
    return digits, exp, sign == "-"


def _canonical_number(parts: tuple[str, int, bool]) -> str:
    digits, exponent, negative = parts
    if digits == "0":
        return "0"
    magnitude = len(digits) + exponent - 1
    prefix = "-" if negative else ""
    if -6 <= magnitude < 21:
        point = len(digits) + exponent
        if point <= 0:
            body = "0." + "0" * (-point) + digits
        elif point >= len(digits):
            body = digits + "0" * (point - len(digits))
        else:
            body = digits[:point] + "." + digits[point:]
        return prefix + body
    mantissa = digits[0] + ("." + digits[1:] if len(digits) > 1 else "")
    exp_text = f"+{magnitude}" if magnitude >= 0 else str(magnitude)
    return prefix + mantissa + "e" + exp_text


def _number(source: str) -> Number | None:
    parts = _number_parts(source)
    if parts is None:
        return None
    digits, exponent, negative = parts
    canonical = _canonical_number(parts)
    if digits == "0":
        integer_part = 0
        significant_digits = 1
        magnitude = None
    else:
        point = len(digits) + exponent
        if point > 16:
            integer_part = 2**53
        else:
            integer_digits = digits[:point] if point > 0 else ""
            if point > len(digits):
                integer_digits += "0" * (point - len(digits))
            integer_part = int(integer_digits or "0")
        significant_digits = len(digits)
        magnitude = len(digits) + exponent - 1
    return Number(canonical, significant_digits, integer_part, magnitude)


def _portable(number: Number) -> bool:
    lower_bound_ok = number.magnitude is None or number.magnitude >= -300
    return number.significant_digits <= 15 and number.integer_part <= (2**53 - 1) and lower_bound_ok


def _split_flow_items(inner: str) -> list[str]:
    items: list[str] = []
    start = 0
    quote: str | None = None
    escaped = False
    escaped_single_quote = False
    depth = 0
    for i, ch in enumerate(inner):
        if quote == '"':
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quote = None
            continue
        if quote == "'":
            if escaped_single_quote:
                escaped_single_quote = False
                continue
            if ch == "'":
                if i + 1 < len(inner) and inner[i + 1] == "'":
                    escaped_single_quote = True
                    continue
                quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
            if depth < 0:
                raise HeaderError("invalid-header")
        elif ch == "," and depth == 0:
            items.append(inner[start:i].strip(" \t"))
            start = i + 1
    if quote is not None or depth != 0:
        raise HeaderError("invalid-header")
    tail = inner[start:].strip(" \t")
    if tail or items:
        items.append(tail)
    if any(not item for item in items):
        raise HeaderError("invalid-header")
    return items


def _scan_flow(source: str) -> tuple[int | None, int, bool]:
    """Find the end of one flow collection, skipping YAML comments and quotes."""
    stack: list[str] = []
    max_depth = 0
    quote: str | None = None
    escaped = False
    i = 0
    while i < len(source):
        ch = source[i]
        if quote == '"':
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quote = None
            i += 1
            continue
        if quote == "'":
            if ch == "'":
                if i + 1 < len(source) and source[i + 1] == "'":
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch == "#" and stack and (i == 0 or source[i - 1] in " \t"):
            newline = source.find("\n", i)
            if newline < 0:
                return None, max_depth, True
            i = newline + 1
            continue
        elif ch in "[{":
            stack.append("]" if ch == "[" else "}")
            max_depth = max(max_depth, len(stack))
        elif ch in "]}":
            if not stack or stack[-1] != ch:
                return None, max_depth, False
            stack.pop()
            if not stack:
                return i + 1, max_depth, True
        i += 1
    return None, max_depth, True


def _flow_semantic_text(source: str) -> str:
    """Remove flow comments, then fold physical lines to YAML flow whitespace."""
    out: list[str] = []
    stack: list[str] = []
    quote: str | None = None
    escaped = False
    in_comment = False
    i = 0
    while i < len(source):
        ch = source[i]
        if in_comment:
            if ch == "\n":
                out.append(" ")
                in_comment = False
            i += 1
            continue
        if quote == '"':
            out.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quote = None
            i += 1
            continue
        if quote == "'":
            out.append(ch)
            if ch == "'":
                if i + 1 < len(source) and source[i + 1] == "'":
                    out.append(source[i + 1])
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
            out.append(ch)
        elif ch == "#" and stack and (i == 0 or source[i - 1] in " \t"):
            in_comment = True
        elif ch == "\n":
            out.append(" ")
        else:
            out.append(ch)
            if ch in "[{":
                stack.append("]" if ch == "[" else "}")
            elif ch in "]}" and stack:
                stack.pop()
        i += 1
    return "".join(out)


def _collect_multiline_flow(rest: str, lines: list[str], line_index: int) -> tuple[str, str, int, int]:
    parts = [rest.strip(" \t")]
    consumed = line_index
    token_end, depth, valid = _scan_flow(parts[0])
    while token_end is None and valid and consumed + 1 < len(lines):
        consumed += 1
        parts.append(_without_eol(lines[consumed]))
        combined = "\n".join(parts)
        token_end, depth, valid = _scan_flow(combined)
    combined = "\n".join(parts)
    if not valid or token_end is None:
        raise HeaderError("invalid-header", "invalid-flow")
    token = combined[:token_end]
    trailing = combined[token_end:]
    if _strip_comment(trailing).strip(" \t"):
        raise HeaderError("invalid-header", "trailing-content")
    source = "\n".join(line.rstrip(" \t") for line in token.split("\n"))
    return source, _flow_semantic_text(token), consumed, depth


def _plain_scalar(source: str, diagnostics: list[tuple[str, str | None]], context: str | None = None) -> Any:
    source = source.strip(" \t")
    if source == "" or source in ("~", "null", "Null", "NULL"):
        return None
    if source in ("true", "True", "TRUE"):
        return True
    if source in ("false", "False", "FALSE"):
        return False
    if re.fullmatch(r"[+-]?\.(?:inf|nan)", source, re.IGNORECASE):
        return Unsupported(source)
    number = _number(source)
    if number is not None:
        if not _portable(number):
            _add_diagnostic(diagnostics, "number-not-portable", context)
        return number
    if source.startswith("!!") or source.startswith("!") or source.startswith("&") or source.startswith("*"):
        return Unsupported(source)
    if source.startswith("[") and source.endswith("]"):
        inner = source[1:-1].strip(" \t")
        if not inner:
            return []
        items = _split_flow_items(inner)
        parsed = [_inline_value(item, diagnostics, context) for item in items]
        if any(isinstance(item, Unsupported) or isinstance(item, (list, dict)) for item in parsed):
            return Unsupported(source)
        return parsed
    if source.startswith("{") and source.endswith("}"):
        return Unsupported(source)
    if source.startswith("[") or source.startswith("{"):
        raise HeaderError("invalid-header")
    if ": " in source or source.endswith(":"):
        raise HeaderError("invalid-header")
    if source.startswith(("- ", "? ", ": ", "%", "@", "`", "|", ">")):
        raise HeaderError("invalid-header")
    if any(0xD800 <= ord(c) <= 0xDFFF for c in source):
        raise HeaderError("invalid-header")
    return source


def _inline_value(source: str, diagnostics: list[tuple[str, str | None]], context: str | None = None) -> Any:
    source = _strip_comment(source).strip(" \t")
    if source == "":
        return None
    if source.startswith('"'):
        return _parse_double_quoted(source)
    if source.startswith("'"):
        return _parse_single_quoted(source)
    return _plain_scalar(source, diagnostics, context)


def _source_from_lines(lines: list[str]) -> str:
    lines = list(lines)
    if lines:
        first = lines[0]
        ending = "\r\n" if first.endswith("\r\n") else "\r" if first.endswith("\r") else "\n" if first.endswith("\n") else ""
        lines[0] = _without_eol(first).lstrip(" \t") + ending
    while lines and _is_blank_or_comment(_without_eol(lines[-1])):
        lines.pop()
    if lines:
        last = lines[-1]
        ending = "\r\n" if last.endswith("\r\n") else "\r" if last.endswith("\r") else "\n" if last.endswith("\n") else ""
        lines[-1] = _strip_comment(_without_eol(last)) + ending
    source = "\n".join(_without_eol(line).rstrip(" \t") for line in lines)
    return source.replace("\r\n", "\n").replace("\r", "\n")


def _is_blank_or_comment(line: str) -> bool:
    stripped = line.strip(" \t")
    return not stripped or stripped.startswith("#")


def _indent(line: str) -> int:
    if line.startswith("\t"):
        raise HeaderError("invalid-header")
    return len(line) - len(line.lstrip(" "))


def _block_end(lines: list[str], start: int) -> int:
    i = start
    while i < len(lines):
        raw = _without_eol(lines[i])
        if _is_blank_or_comment(raw):
            i += 1
            continue
        if _indent(raw) == 0:
            break
        i += 1
    return i


def _parse_block_sequence(lines: list[str], start: int, end: int, diagnostics: list[tuple[str, str | None]], context: str) -> list[Any] | Unsupported:
    values: list[Any] = []
    for i in range(start, end):
        raw = _without_eol(lines[i])
        if _is_blank_or_comment(raw):
            continue
        ind = _indent(raw)
        content = raw[ind:]
        if ind == 0 or not content.startswith("-") or (len(content) > 1 and content[1] not in " \t"):
            return Unsupported(_source_from_lines(lines[start:end]).rstrip("\n"))
        item = content[1:].lstrip(" \t")
        if item == "":
            nested_start = i + 1
            while nested_start < end and _is_blank_or_comment(_without_eol(lines[nested_start])):
                nested_start += 1
            if nested_start < end and _indent(_without_eol(lines[nested_start])) > ind:
                nested_end = nested_start + 1
                while nested_end < end and (_is_blank_or_comment(_without_eol(lines[nested_end])) or _indent(_without_eol(lines[nested_end])) > ind):
                    nested_end += 1
                values.append(Unsupported(_source_from_lines(lines[nested_start:nested_end]).rstrip("\n")))
                continue
            values.append(None)
            continue
        try:
            _split_key_value(item)
            is_map_entry = True
        except HeaderError:
            is_map_entry = False
        if is_map_entry:
            values.append(Unsupported(_strip_comment(item)))
            continue
        value = _inline_value(item, diagnostics, context)
        if isinstance(value, (list, dict)) and not isinstance(value, Unsupported):
            # A flow collection nested in a block sequence is not a supported item.
            value = Unsupported(item)
        values.append(value)
    return values


def _block_scalar(lines: list[str], start: int, end: int, indicator: str) -> str:
    nonblank: list[tuple[int, str]] = []
    for i in range(start, end):
        raw = _without_eol(lines[i])
        if raw.strip(" \t"):
            nonblank.append((_indent(raw), raw))
    if not nonblank:
        return ""
    suffix = indicator[1:]
    explicit = next((int(ch) for ch in suffix if ch.isdigit()), None)
    content_indent = explicit if explicit is not None else min(indent for indent, _ in nonblank)
    content_lines: list[str] = []
    for i in range(start, end):
        raw = _without_eol(lines[i])
        if raw.strip(" \t"):
            content_lines.append(raw[content_indent:] if len(raw) >= content_indent else "")
        else:
            content_lines.append("")
    style = indicator[0]
    if style == ">":
        folded: list[str] = []
        for i, line in enumerate(content_lines):
            if i and line and content_lines[i - 1]:
                folded.append(" ")
            elif i:
                folded.append("\n")
            folded.append(line)
        value = "".join(folded)
    else:
        value = "\n".join(content_lines)
    has_final_break = end > start and lines[end - 1].endswith(("\n", "\r"))
    if has_final_break:
        value += "\n"
    chomp = next((ch for ch in suffix if ch in "+-"), "")
    if chomp == "-":
        return value.rstrip("\n")
    if chomp == "+":
        return value
    return value.rstrip("\n") + ("\n" if has_final_break else "")


def _parse_header(content: str) -> tuple[dict[str, Any], list[tuple[str, str | None]]]:
    lines = _split_lines_keepends(content)
    values: dict[str, Any] = {}
    diagnostics: list[tuple[str, str | None]] = []
    i = 0
    while i < len(lines):
        raw = _without_eol(lines[i])
        if _is_blank_or_comment(raw):
            i += 1
            continue
        if raw.startswith("\t"):
            raise HeaderError("invalid-header")
        if _indent(raw) != 0:
            raise HeaderError("invalid-header")
        key_source, rest = _split_key_value(raw)
        key_source = key_source.strip(" \t")
        if not key_source:
            raise HeaderError("invalid-header")
        if key_source.startswith('"'):
            key = _parse_double_quoted(key_source)
        elif key_source.startswith("'"):
            key = _parse_single_quoted(key_source)
        else:
            parsed_key = _plain_scalar(key_source, [])
            if isinstance(parsed_key, str):
                key = parsed_key
            elif parsed_key is None:
                key = ""
                _add_diagnostic(diagnostics, "key-not-text", key_source)
            elif isinstance(parsed_key, bool):
                key = "true" if parsed_key else "false"
                _add_diagnostic(diagnostics, "key-not-text", key_source)
            elif isinstance(parsed_key, Number):
                key = parsed_key.canonical
                _add_diagnostic(diagnostics, "key-not-text", key_source)
            else:
                raise HeaderError("invalid-header")
        if key in values:
            raise HeaderError("duplicate-key", key, diagnostics)

        flow_candidate = rest.strip(" \t")
        if flow_candidate.startswith(("[", "{")):
            _, _, flow_valid = _scan_flow(flow_candidate)
            if not flow_valid:
                raise HeaderError("invalid-header", "invalid-flow", diagnostics)
            if _scan_flow(flow_candidate)[0] is None:
                source, semantic_source, consumed, nesting_depth = _collect_multiline_flow(rest, lines, i)
                if nesting_depth > 1:
                    values[key] = Unsupported(source)
                else:
                    parsed = _inline_value(semantic_source, diagnostics, key)
                    values[key] = Unsupported(source) if isinstance(parsed, Unsupported) else parsed
                i = consumed + 1
                continue

        value_source = _strip_comment(rest).strip(" \t")
        if re.fullmatch(r"[|>](?:(?:[1-9][+-]?)|(?:[+-][1-9]?))?", value_source):
            end = _block_end(lines, i + 1)
            values[key] = _block_scalar(lines, i + 1, end, value_source)
            i = end
            continue

        if value_source == "":
            next_content = i + 1
            while next_content < len(lines) and _is_blank_or_comment(_without_eol(lines[next_content])):
                next_content += 1
            if next_content < len(lines) and _indent(_without_eol(lines[next_content])) > 0:
                end = _block_end(lines, next_content)
                first_content = _without_eol(lines[next_content]).lstrip(" ")
                if first_content.startswith("-") and (len(first_content) == 1 or first_content[1] in " \t"):
                    values[key] = _parse_block_sequence(lines, next_content, end, diagnostics, key)
                else:
                    values[key] = Unsupported(_source_from_lines(lines[next_content:end]).rstrip("\n"))
                i = end
                continue
            values[key] = None
            i += 1
            continue

        values[key] = _inline_value(rest, diagnostics, key)
        i += 1
    for key, value in values.items():
        if _has_unsupported(value):
            _add_diagnostic(diagnostics, "unsupported-value", key)
    return values, diagnostics


def _project_key_for_write(source: str) -> str:
    source = source.strip(" \t")
    if source.startswith('"'):
        return _parse_double_quoted(source)
    if source.startswith("'"):
        return _parse_single_quoted(source)
    value = _plain_scalar(source, [])
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Number):
        return value.canonical
    if isinstance(value, str):
        return value
    raise HeaderError("invalid-header")


def _yaml_write_text(value: str) -> str:
    courtesy_words = {"yes", "no", "on", "off", "y", "n"}
    parsed = None
    if value and not value.startswith(("- ", "? ", ": ", "[", "{", "#", "&", "*", "!", "|", ">", "'", '"', "%", "@", "`")) and ": " not in value and not value.endswith(":"):
        parsed = _plain_scalar(value, [])
    if isinstance(parsed, str) and parsed == value and value.lower() not in courtesy_words:
        return value
    return _quote_json_string(value)


def _yaml_write_value(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, Number):
        return value.canonical
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return _yaml_write_text(value)
    raise ValueError("the independent writer probe supports scalar replacements only")


def write_scalar_properties(raw: bytes, changes: dict[str, Any]) -> bytes:
    """Rewrite existing scalar values while preserving every other source byte."""
    result = read_file(raw)
    if not result.readable or not result.has_header:
        raise ValueError("cannot write an unreadable or headerless file")
    if any(code in {"header-after-bom", "header-lone-cr", "fence-not-exact"} for code, _ in result.diagnostics):
        raise ValueError("cannot write a header with a host-reported unsafe fence")
    text = raw.decode("utf-8", "strict")
    lines = _split_lines_keepends(text)
    if not lines or _without_eol(lines[0]) != "---":
        raise ValueError("header opener is not exact")
    close_index: int | None = None
    for i in range(1, len(lines)):
        candidate = _without_eol(lines[i])
        if candidate.startswith("---") or candidate == "...":
            close_index = i
            break
    if close_index is None or _without_eol(lines[close_index]) != "---":
        raise ValueError("header closer is not exact")

    pending = set(changes)
    for i in range(1, close_index):
        content = _without_eol(lines[i])
        if _is_blank_or_comment(content):
            continue
        if _indent(content) != 0:
            continue
        key_source, _ = _split_key_value(content)
        key = _project_key_for_write(key_source)
        if key not in changes:
            continue
        _, rest = _split_key_value(content)
        colon = len(key_source)
        original_rest = content[colon + 1 :]
        leading = len(original_rest) - len(original_rest.lstrip(" \t"))
        old_value = _strip_comment(original_rest).strip(" \t")
        suffix_start = leading + len(old_value)
        new_content = content[: colon + 1] + original_rest[:leading] + _yaml_write_value(changes[key]) + original_rest[suffix_start:]
        ending = lines[i][len(content) :]
        lines[i] = new_content + ending
        pending.discard(key)
    if pending:
        raise ValueError("write probe could not locate existing scalar key(s): " + ", ".join(sorted(pending)))
    return "".join(lines).encode("utf-8")


def _has_unsupported(value: Any) -> bool:
    if isinstance(value, Unsupported):
        return True
    if isinstance(value, list):
        return any(_has_unsupported(item) for item in value)
    if isinstance(value, dict):
        return any(_has_unsupported(item) for item in value.values())
    return False


def _quote_json_string(value: str) -> str:
    if any(0xD800 <= ord(ch) <= 0xDFFF for ch in value):
        raise HeaderError("invalid-header")
    out = ['"']
    short = {"\b": "\\b", "\t": "\\t", "\n": "\\n", "\f": "\\f", "\r": "\\r"}
    for ch in value:
        code = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch in short:
            out.append(short[ch])
        elif code <= 0x1F:
            out.append(f"\\u{code:04x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _canonical_json(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return _quote_json_string(value)
    if isinstance(value, Number):
        return value.canonical
    if isinstance(value, Unsupported):
        return "{\"$unsupported\":" + _quote_json_string(value.source) + "}"
    if isinstance(value, list):
        return "[" + ",".join(_canonical_json(item) for item in value) + "]"
    if isinstance(value, dict):
        keys = sorted(value, key=lambda key: key.encode("utf-16-be", "surrogatepass"))
        return "{" + ",".join(_quote_json_string(key) + ":" + _canonical_json(value[key]) for key in keys) + "}"
    raise TypeError(f"unsupported internal value type: {type(value).__name__}")


def _normalize_body(body: str) -> bytes:
    body = body.replace("\r\n", "\n").replace("\r", "\n")
    lines = body.split("\n")
    while lines and re.fullmatch(r"[ \t]*", lines[0]):
        lines.pop(0)
    while lines and re.fullmatch(r"[ \t]*", lines[-1]):
        lines.pop()
    if not lines:
        return b""
    normalized = "\n".join(lines) + "\n"
    return normalized.encode("utf-8")


def read_file(raw: bytes) -> ReadResult:
    byte_hash = sha256(raw)
    try:
        text = raw.decode("utf-8", "strict")
    except UnicodeDecodeError:
        return ReadResult("", [], False, False, None, None, None, None, byte_hash, byte_hash, "invalid-utf8")

    lines = _split_lines_keepends(text)
    has_header = False
    open_line = ""
    header_after_bom = False
    if lines:
        open_line = _without_eol(lines[0])
        if open_line.startswith("\ufeff"):
            header_after_bom = True
            open_line = open_line[1:]
    if open_line != "---":
        values: dict[str, Any] = {}
        diagnostics: list[tuple[str, str | None]] = []
        body = text
    else:
        has_header = True
        close_index: int | None = None
        bad_fence = False
        for i in range(1, len(lines)):
            candidate = _without_eol(lines[i])
            if candidate.startswith("---"):
                close_index = i
                bad_fence = candidate != "---"
                break
            if candidate == "...":
                close_index = i
                bad_fence = True
                break
        if close_index is None:
            # An opening marker without a closing line is ordinary body text.
            has_header = False
            values = {}
            diagnostics = []
            body = text
        else:
            header_text = "".join(lines[: close_index + 1])
            header_case_diagnostics: list[tuple[str, str | None]] = []
            if header_after_bom:
                header_case_diagnostics.append(("header-after-bom", None))
            if any(ch == "\r" and (i + 1 == len(header_text) or header_text[i + 1] != "\n") for i, ch in enumerate(header_text)):
                header_case_diagnostics.append(("header-lone-cr", None))
            if bad_fence:
                header_case_diagnostics.append(("fence-not-exact", None))
            try:
                values, diagnostics = _parse_header("".join(lines[1:close_index]))
            except HeaderError as exc:
                all_diagnostics = header_case_diagnostics + exc.prior_diagnostics + [(exc.diagnostic, exc.detail)]
                return ReadResult(exc.diagnostic, all_diagnostics, True, False, None, None, None, None, byte_hash, byte_hash)
            diagnostics = header_case_diagnostics + diagnostics
            body = "".join(lines[close_index + 1 :])

    try:
        canonical_json = _canonical_json(values).encode("utf-8")
        normalized_body = _normalize_body(body)
    except (HeaderError, UnicodeEncodeError):
        return ReadResult("invalid-header", ["invalid-header"], has_header, False, None, None, None, None, byte_hash, byte_hash)
    canonical_bytes = canonical_json + b"\n" + normalized_body
    return ReadResult(
        diagnostics[0][0] if diagnostics else "ok",
        diagnostics,
        has_header,
        True,
        values,
        canonical_json,
        normalized_body,
        canonical_bytes,
        sha256(canonical_bytes),
        byte_hash,
    )


def semantic_revision(path: str, content_hash: str) -> str:
    normalized = unicodedata.normalize("NFC", path).encode("utf-8")
    return sha256(normalized + b"\n" + content_hash.encode("ascii"))


def _expect(label: str, condition: bool, detail: str = "") -> dict[str, Any]:
    return {"case": label, "pass": bool(condition), "detail": detail}


def _has_diagnostic(result: ReadResult, code: str) -> bool:
    return any(item[0] == code for item in result.diagnostics)


def hand_probes() -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []

    simple = read_file(b"---\nz: 12.50\na: [true, 1e-6, 'yes']\nn: -0.00\n---\n  \r\nBody  \r\n\t\r\n")
    expected_json = b'{"a":[true,0.000001,"yes"],"n":0,"z":12.5}'
    expected_body = b"Body  \n"
    results.append(_expect("canonical-scalars-and-body", simple.readable and simple.canonical_json == expected_json and simple.normalized_body == expected_body, repr(simple.canonical_bytes)))

    bases = read_file(b"---\nhex: 0x1F\noct: 0o17\nleading: 017\nneg: -12\nplus: +1\ntext: 1_000\n---\n")
    results.append(_expect("base-integers-sign-and-yaml12-text", bases.readable and bases.canonical_json == b'{"hex":31,"leading":17,"neg":-12,"oct":15,"plus":1,"text":"1_000"}', repr(bases.canonical_json)))

    big = read_file(b"---\nlarge: 12345678901234567890\nwide: 1e400\n---\n")
    results.append(_expect("oversized-exact-numbers", big.readable and big.canonical_json == b'{"large":12345678901234567890,"wide":1e+400}' and _has_diagnostic(big, "number-not-portable"), repr((big.canonical_json, big.diagnostics))))

    wide_exponents = read_file(b"---\npositivewide: 1e100000000000000000000\nnegativewide: 1e-100000000000000000000\nat: 1e-300\nbelow: 1e-301\n---\n")
    expected_wide = b'{"at":1e-300,"below":1e-301,"negativewide":1e-100000000000000000000,"positivewide":1e+100000000000000000000}'
    results.append(_expect("wide-exponents-and-portability-boundary", wide_exponents.readable and wide_exponents.canonical_json == expected_wide and [detail for code, detail in wide_exponents.diagnostics if code == "number-not-portable"] == ["positivewide", "negativewide", "below"], repr((wide_exponents.canonical_json, wide_exponents.diagnostics))))

    unsupported = read_file(b"---\ntagged: !!str yes\ntext: '!!str yes'\nlink: [[Kitchen]]\n---\n")
    expected_unsupported = b'{"link":{"$unsupported":"[[Kitchen]]"},"tagged":{"$unsupported":"!!str yes"},"text":"!!str yes"}'
    results.append(_expect("unsupported-tag-is-distinct-from-text", unsupported.readable and unsupported.canonical_json == expected_unsupported, repr(unsupported.canonical_json)))
    quoted_escape = read_file(b'---\nvalue: "line\\nnext"\n---\n')
    results.append(_expect("yaml-double-quote-newline-escape", quoted_escape.readable and quoted_escape.canonical_json == b'{"value":"line\\nnext"}', repr(quoted_escape.canonical_json)))
    single_quote_escapes = read_file(b"---\nvalue: 'O''Reilly'\nitems: ['a, b', 'c''d']\n---\n")
    results.append(_expect("yaml-single-quote-doubling-and-flow-commas", single_quote_escapes.readable and single_quote_escapes.canonical_json == b"{\"items\":[\"a, b\",\"c'd\"],\"value\":\"O'Reilly\"}", repr(single_quote_escapes.canonical_json)))

    dup_raw = b"---\nid: a\nid: b\n---\nbody\n"
    dup = read_file(dup_raw)
    results.append(_expect("duplicate-header-raw-fallback", not dup.readable and dup.content_hash == sha256(dup_raw) and dup.diagnostic == "duplicate-key", repr((dup.diagnostic, dup.content_hash))))

    invalid_raw = b"---\na: \"unfinished\n---\nbody\n"
    invalid = read_file(invalid_raw)
    results.append(_expect("invalid-yaml-raw-fallback", not invalid.readable and invalid.content_hash == sha256(invalid_raw), repr((invalid.diagnostic, invalid.content_hash))))

    invalid_utf8 = read_file(b"---\nx: y\n---\n\xff")
    results.append(_expect("invalid-utf8-raw-fallback-without-header-diagnostic", not invalid_utf8.readable and invalid_utf8.file_error == "invalid-utf8" and not invalid_utf8.diagnostics and invalid_utf8.content_hash == invalid_utf8.byte_hash, repr((invalid_utf8.file_error, invalid_utf8.diagnostics))))

    unicode_keys = read_file('---\n"\ue000": bmp\n"😀": astral\n---\n'.encode("utf-8"))
    results.append(_expect("unsigned-utf16-key-order", unicode_keys.readable and unicode_keys.canonical_json == '{"😀":"astral","\ue000":"bmp"}'.encode("utf-8"), repr(unicode_keys.canonical_json)))

    cr = read_file(b"---\nx: hi\r\n---\r\n\r\n  \r\nfirst\rsecond  \r\n\t\r")
    results.append(_expect("crlf-lone-cr-and-boundary-blank-lines", cr.readable and cr.normalized_body == b"first\nsecond  \n", repr(cr.normalized_body)))

    styled_a = read_file(b"---\nx: hello\n---\nbody\n")
    styled_b = read_file(b"---\nx: \"hello\" # courtesy\n---\nbody\n")
    results.append(_expect("byte-only-style-edit", styled_a.content_hash == styled_b.content_hash and styled_a.byte_hash != styled_b.byte_hash, repr((styled_a.content_hash, styled_b.content_hash, styled_a.byte_hash == styled_b.byte_hash))))

    results.append(_expect("byte-precondition-covers-exact-file", styled_a.byte_hash == sha256(b"---\nx: hello\n---\nbody\n") and styled_a.byte_hash != sha256(b"---\nx: hello\r\n---\r\nbody\r\n"), styled_a.byte_hash))

    rev1 = semantic_revision("e\u0301.md", styled_a.content_hash)
    rev2 = semantic_revision("é.md", styled_a.content_hash)
    results.append(_expect("revision-normalizes-path-to-nfc", rev1 == rev2, repr((rev1, rev2))))

    body_only = read_file(b"---\nx: hello\n---\nbody\n")
    body_changed = read_file(b"---\nx: hello\n---\nbody!\n")
    results.append(_expect("body-edit-changes-semantic-and-byte-hash", body_only.content_hash != body_changed.content_hash and body_only.byte_hash != body_changed.byte_hash, ""))

    bom = read_file(b"\xef\xbb\xbf---\nx: y\n---\n")
    results.append(_expect("bom-header-is-readable-and-diagnosed", bom.readable and _has_diagnostic(bom, "header-after-bom") and bom.canonical_json == b'{"x":"y"}', repr(bom.diagnostics)))

    lone_cr = read_file(b"---\rx: y\r---\rbody\r")
    results.append(_expect("lone-cr-header-is-readable-and-diagnosed", lone_cr.readable and _has_diagnostic(lone_cr, "header-lone-cr") and lone_cr.normalized_body == b"body\n", repr((lone_cr.diagnostics, lone_cr.normalized_body))))

    unsupported_diag = read_file(b"---\nx: !!str value\n---\n")
    results.append(_expect("unsupported-diagnostic", unsupported_diag.readable and _has_diagnostic(unsupported_diag, "unsupported-value"), repr(unsupported_diag.diagnostics)))

    open_only = read_file(b"---\nx: y\n")
    results.append(_expect("unclosed-opener-is-body-not-header", open_only.readable and not open_only.has_header and open_only.canonical_json == b"{}" and open_only.normalized_body == b"---\nx: y\n", repr((open_only.has_header, open_only.normalized_body))))

    loose_fence = read_file(b"---\nx: y\n--- \nbody\n")
    results.append(_expect("nonexact-closing-prefix-is-readable-but-diagnosed", loose_fence.readable and loose_fence.canonical_json == b'{"x":"y"}' and _has_diagnostic(loose_fence, "fence-not-exact"), repr((loose_fence.diagnostics, loose_fence.canonical_json))))

    explicit_end = read_file(b"---\nx: y\n...\nbody\n")
    results.append(_expect("exact-yaml-document-end-closes-and-is-diagnosed", explicit_end.readable and explicit_end.normalized_body == b"body\n" and _has_diagnostic(explicit_end, "fence-not-exact"), repr((explicit_end.diagnostics, explicit_end.normalized_body))))

    scalar_keys = read_file(b"---\nnull: n\ntrue: t\n0x1F: h\n---\n")
    results.append(_expect("plain-scalar-key-projection", scalar_keys.readable and scalar_keys.canonical_json == b'{"":"n","31":"h","true":"t"}' and sum(code == "key-not-text" for code, _ in scalar_keys.diagnostics) == 3, repr((scalar_keys.canonical_json, scalar_keys.diagnostics))))

    projected_dup_raw = b'---\ntrue: a\n"true": b\n---\n'
    projected_dup = read_file(projected_dup_raw)
    results.append(_expect("duplicate-after-scalar-key-projection", not projected_dup.readable and projected_dup.diagnostic == "duplicate-key" and projected_dup.content_hash == sha256(projected_dup_raw), repr(projected_dup.diagnostic)))

    multiline = read_file(b"---\nlit: |\n  alpha\n  beta\nfold: >-\n  one\n  two\nkeep: |+\n  tail\n\n---\n")
    expected_multiline = b'{"fold":"one two","keep":"tail\\n\\n","lit":"alpha\\nbeta\\n"}'
    results.append(_expect("literal-folded-and-keep-chomp", multiline.readable and multiline.canonical_json == expected_multiline, repr(multiline.canonical_json)))

    block_items = read_file(b"---\nitems:\n  - yes\n  - !!str foo # c\n  - answer: 42\n---\n")
    expected_block_items = b'{"items":["yes",{"$unsupported":"!!str foo"},{"$unsupported":"answer: 42"}]}'
    results.append(_expect("block-sequence-unsupported-items-and-final-comments", block_items.readable and block_items.canonical_json == expected_block_items and _has_diagnostic(block_items, "unsupported-value"), repr((block_items.canonical_json, block_items.diagnostics))))

    block_map = read_file(b"---\nvalue:\n  first: one\n  # internal note\n  last: two # final note\n---\n")
    expected_block_map = b'{"value":{"$unsupported":"first: one\\n  # internal note\\n  last: two"}}'
    results.append(_expect("block-map-source-spans-and-comments", block_map.readable and block_map.canonical_json == expected_block_map, repr(block_map.canonical_json)))

    return results


if __name__ == "__main__":
    import json
    import os

    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    probe_results = hand_probes()
    print(json.dumps({"total": len(probe_results), "passed": sum(row["pass"] for row in probe_results), "failed": [row for row in probe_results if not row["pass"]], "cases": probe_results}, ensure_ascii=False, indent=2))
    raise SystemExit(0 if all(row["pass"] for row in probe_results) else 1)

