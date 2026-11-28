#!/usr/bin/env python3
"""Build figd-widget-<date>.html from the template + a merged data.json.

Usage: build_widget.py --template figd-widget-2026-10-16.html --data public/data.json --out figd-widget-2026-10-23.html
"""
import argparse, json, re

p = argparse.ArgumentParser()
p.add_argument("--template", required=True)
p.add_argument("--data", required=True)
p.add_argument("--out", required=True)
a = p.parse_args()

tpl = open(a.template, encoding="utf-8").read()
data = json.load(open(a.data, encoding="utf-8"))
payload = json.dumps(data, ensure_ascii=True, separators=(",", ":"))

new, n = re.subn(r"window\.__FIGD_DATA__=\{.*?\};</script>",
                 lambda m: "window.__FIGD_DATA__=" + payload + ";</script>",
                 tpl, count=1, flags=re.S)
assert n == 1, "template payload anchor not found"
open(a.out, "w", encoding="utf-8").write(new)
print("wrote", a.out, len(new), "bytes,", len(data["items"]), "items, label:", data["sale_label"])
