"""Shared strict JSON file/bytes loader for SDK and CLI."""
import json
import math
import re
from pathlib import Path

MAX_INPUT_BYTES = 32 * 1024 * 1024
MAX_INTEGER_DIGITS = 4300
MAX_JSON_DEPTH = 128


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError('duplicate JSON key: ' + key[:80])
        result[key] = value
    return result


def _invalid(value):
    raise ValueError('invalid number: ' + value)


def _finite(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError('nonfinite number')
    return result


def _integer(value):
    if len(value.lstrip('-')) > MAX_INTEGER_DIGITS:
        raise ValueError('integer exceeds digit limit')
    return int(value)


def _check_depth(text):
    """Reject excessive container nesting before invoking CPython's parser."""
    depth = 0
    quoted = False
    escaped_at = -1
    for match in re.finditer(r'["\\{}\[\]]', text):
        char = match.group()
        if quoted:
            if match.start() == escaped_at:
                continue
            if char == '\\':
                escaped_at = match.start() + 1
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in '[{':
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise ValueError('JSON nesting exceeds depth limit')
        elif char in ']}':
            depth -= 1


def loads(data):
    """Parse bounded UTF-8 JSON; reject duplicate keys and nonfinite numbers.

    A single leading UTF-8 BOM is accepted. Escaped lone Unicode surrogates
    are rejected so every successfully loaded value can be UTF-8 serialized.
    Already-parsed Python dicts cannot recover duplicate JSON keys; use this
    loader at the external input boundary.
    """
    if isinstance(data, str):
        data = data.encode('utf-8')
    if not isinstance(data, bytes):
        raise TypeError('expected str or bytes JSON input')
    if len(data) > MAX_INPUT_BYTES:
        raise ValueError('input exceeds 32 MiB')
    try:
        text = data.decode('utf-8-sig')
        _check_depth(text)
        result = json.loads(text, object_pairs_hook=_pairs,
                            parse_constant=_invalid, parse_float=_finite,
                            parse_int=_integer)
        # Validate even unreferenced keys/strings, not only fields used by audit.
        json.dumps(result, ensure_ascii=False, allow_nan=False,
                   separators=(',', ':')).encode('utf-8')
    except RecursionError as exc:
        raise ValueError('JSON nesting exceeds parser limit') from exc
    return result


def load(path):
    """Read at most the input byte budget plus one sentinel byte."""
    with Path(path).open('rb') as stream:
        return loads(stream.read(MAX_INPUT_BYTES + 1))
