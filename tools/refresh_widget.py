#!/usr/bin/env python3
"""Refresh the embedded data in a figd widget HTML template.

Usage: refresh_widget.py <template.html> <new_data.json> <out.html>

The template embeds data as: <script>window.__FIGD_DATA__={...};</script>
This replaces the JSON payload with the new data.json content (compact separators,
same as previous widgets) and verifies the result parses.
"""
import json, sys


def find_json_bounds(text, start):
    """Given index of '{', return index just past its matching '}' (string-aware)."""
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    return i + 1
    raise ValueError("unbalanced braces")


def main():
    tpl_path, data_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    tpl = open(tpl_path).read()
    data = open(data_path).read()
    new_obj = json.loads(data)  # validate new data first

    marker = 'window.__FIGD_DATA__='
    mi = tpl.find(marker)
    if mi < 0:
        raise SystemExit("ERROR: __FIGD_DATA__ block not found in template")
    jstart = tpl.find('{', mi)
    jend = find_json_bounds(tpl, jstart)
    compact = json.dumps(new_obj, separators=(',', ':'))
    out = tpl[:jstart] + compact + tpl[jend:]

    # verify the embedded JSON in the output parses and matches
    mi2 = out.find(marker)
    j2 = out.find('{', mi2)
    j2end = find_json_bounds(out, j2)
    parsed = json.loads(out[j2:j2end])
    assert parsed == new_obj, "embedded JSON mismatch"
    open(out_path, 'w').write(out)
    print(f"wrote {out_path} ({len(out)} bytes), {len(new_obj.get('items', []))} items")


if __name__ == '__main__':
    main()
