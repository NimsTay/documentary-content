#!/usr/bin/env python3
"""Render a side-by-side, annotated before/after HTML page. Usage: render_diff.py spec.json out.html"""
import difflib, html, json, subprocess, sys, os

CTX = 3

def read_before(f):
    if "before_text" in f: return f["before_text"]
    if f.get("before"): return open(f["before"], errors="replace").read()
    try:
        return subprocess.run(["git", "show", "HEAD:./" + f["path"]], capture_output=True,
                              text=True, check=True).stdout
    except Exception:
        return ""  # new file or no git history

def esc(s): return html.escape(s.rstrip("\n"))

def render_file(f):
    old = read_before(f).splitlines(True)
    new = open(f["path"], errors="replace").read().splitlines(True) if os.path.exists(f["path"]) else []
    ops = difflib.SequenceMatcher(None, old, new).get_opcodes()
    notes = list(f.get("notes", []))
    used = set()
    out = []
    for idx, (tag, i1, i2, j1, j2) in enumerate(ops):
        if tag == "equal":
            n = i2 - i1
            first, last = idx == 0, idx == len(ops) - 1
            lines = list(range(n))
            if n > 2 * CTX and not (first and last):
                keep = lines[:CTX] if not last else []
                tail = lines[-CTX:] if not first else []
                if first: keep = []
                skipped = n - len(keep) - len(tail)
            else:
                keep, tail, skipped = lines, [], 0
            for k in keep: out.append(row(i1 + k + 1, old[i1 + k], j1 + k + 1, new[j1 + k], ""))
            if skipped > 0: out.append(f'<tr class="skip"><td colspan="4">… {skipped} unchanged lines …</td></tr>')
            for k in tail: out.append(row(i2 - len(tail) + tail.index(k) + 1, old[i2 - len(tail) + tail.index(k)],
                                          j2 - len(tail) + tail.index(k) + 1, new[j2 - len(tail) + tail.index(k)], ""))
            continue
        # changed block: attach matching notes
        mine = []
        for ni, nt in enumerate(notes):
            if ni in used: continue
            ln = nt.get("line", 0)
            lo, hi = (i1 + 1, max(i2, i1 + 1)) if nt.get("side") == "old" else (j1 + 1, max(j2, j1 + 1))
            if lo <= ln <= hi: mine.append(ni); used.add(ni)
        if mine:
            card = "".join(f'<div class="note"><b>{esc(notes[n]["what"])}</b><span>Why: {esc(notes[n]["why"])}</span></div>' for n in mine)
            out.append(f'<tr class="notes"><td colspan="4">{card}</td></tr>')
        for k in range(max(i2 - i1, j2 - j1)):
            a = old[i1 + k] if i1 + k < i2 else None
            b = new[j1 + k] if j1 + k < j2 else None
            out.append(row(i1 + k + 1 if a is not None else "", a, j1 + k + 1 if b is not None else "", b, tag))
    loose = [n for i, n in enumerate(notes) if i not in used]
    extra = "".join(f'<div class="note"><b>{esc(n["what"])}</b><span>Why: {esc(n["why"])}</span></div>' for n in loose)
    changed = any(o[0] != "equal" for o in ops)
    body = "".join(out) if changed else '<tr><td colspan="4" class="skip">No changes detected.</td></tr>'
    return (f'<section><h2>{esc(f["path"])}</h2><p class="sum">{esc(f.get("summary",""))}</p>{extra}'
            f'<table><tr class="hd"><th colspan="2">Before</th><th colspan="2">After</th></tr>{body}</table></section>')

def row(ln, a, rn, b, tag):
    ca = "del" if tag in ("delete", "replace") and a is not None else ""
    cb = "add" if tag in ("insert", "replace") and b is not None else ""
    return (f'<tr><td class="n">{ln}</td><td class="c {ca}">{esc(a) if a is not None else ""}</td>'
            f'<td class="n">{rn}</td><td class="c {cb}">{esc(b) if b is not None else ""}</td></tr>')

CSS = """:root{--bg:#fff;--fg:#1f2328;--mut:#6b7280;--del:#fde8e8;--add:#e3f6e8;--card:#f3f4f6;--acc:#2563eb;--bd:#d9dce1}
@media(prefers-color-scheme:dark){:root{--bg:#14161a;--fg:#e6e8eb;--mut:#9aa1ab;--del:#4a1f24;--add:#17381f;--card:#1f2329;--acc:#6ea0ff;--bd:#33383f}}
body{background:var(--bg);color:var(--fg);font:15px system-ui,sans-serif;margin:0 auto;max-width:1200px;padding:24px 16px}
h1{font-size:22px}h2{font:600 15px ui-monospace,monospace;margin:28px 0 4px}.sum{color:var(--mut);margin:0 0 10px}
table{width:100%;border-collapse:collapse;table-layout:fixed;border:1px solid var(--bd);font:12.5px ui-monospace,monospace}
td.n{width:42px;text-align:right;color:var(--mut);padding:0 6px;user-select:none}td.c{width:calc(50% - 42px);white-space:pre-wrap;word-break:break-word;padding:0 6px;vertical-align:top}
td.del{background:var(--del)}td.add{background:var(--add)}.hd th{background:var(--card);text-align:left;padding:4px 8px}
.skip{text-align:center;color:var(--mut);background:var(--card);font-style:italic}
.notes td{padding:8px;background:var(--card)}.note{border-left:3px solid var(--acc);padding:4px 10px;margin:4px 0;font:14px system-ui,sans-serif;background:var(--card)}
.note b{display:block}.note span{color:var(--mut)}
@media(max-width:700px){td.n{display:none}td.c{width:50%}}"""

def main():
    spec = json.load(open(sys.argv[1]))
    body = "".join(render_file(f) for f in spec["files"])
    t = esc(spec.get("title", "Changes"))
    open(sys.argv[2], "w").write(f'<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{t}</title><style>{CSS}</style></head><body><h1>{t}</h1>{body}</body></html>')
    print("wrote", sys.argv[2])
main()
