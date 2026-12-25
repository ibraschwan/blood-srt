#!/usr/bin/env python3
"""A plain Python 3 (stdlib only) SRT tool, written the usual way: read the whole file, split
into blocks, parse with a regex, transform, write. Stands in for pysubs2, which isn't installed.

Usage: py_srt.py IN (--shift MS | --to-vtt | --stats) [-o OUT]
"""
import re
import sys

TIME = re.compile(r"(\d+):(\d\d):(\d\d)[,.](\d{1,3})\s*-->\s*(\d+):(\d\d):(\d\d)[,.](\d{1,3})")


def ms(h, m, s, f):
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(f.ljust(3, "0"))


def fmt(t, sep):
    t = max(t, 0)
    return "%02d:%02d:%02d%s%03d" % (t // 3600000, t // 60000 % 60, t // 1000 % 60, sep, t % 1000)


def parse(text):
    cues = []
    for block in re.split(r"\r?\n(?:\r?\n)+", text.lstrip("\ufeff")):
        lines = block.splitlines()
        for i, ln in enumerate(lines):
            m = TIME.search(ln)
            if m:
                g = m.groups()
                cues.append((ms(*g[:4]), ms(*g[4:]), "\n".join(lines[i + 1:])))
                break
    return cues


def main():
    a = sys.argv[1:]
    src = a[0]
    out_path = a[a.index("-o") + 1] if "-o" in a else None
    with open(src, encoding="utf-8", errors="surrogateescape") as f:
        cues = parse(f.read())
    parts = []
    if "--shift" in a:
        d = int(a[a.index("--shift") + 1])
        n = 0
        for st, en, tx in cues:
            if en + d < 0:
                continue
            n += 1
            parts.append(f"{n}\n{fmt(st + d, ',')} --> {fmt(en + d, ',')}\n{tx}\n\n")
    elif "--to-vtt" in a:
        parts.append("WEBVTT\n\n")
        for st, en, tx in cues:
            parts.append(f"{fmt(st, '.')} --> {fmt(en, '.')}\n{tx}\n\n")
    elif "--stats" in a:
        over21 = sum(1 for st, en, tx in cues if en > st and len(re.sub(r"<[^>]*>|\{[^}]*\}|\n", "", tx)) * 1000 / (en - st) > 21)
        overl = sum(1 for x, y in zip(cues, cues[1:]) if x[1] > y[0])
        parts.append(f"cues: {len(cues)}\noverlapping cues: {overl}\nover 21 chars/s: {over21}\n")
    data = "".join(parts)
    if out_path:
        with open(out_path, "w", encoding="utf-8", errors="surrogateescape", newline="\n") as f:
            f.write(data)
    else:
        sys.stdout.write(data)


if __name__ == "__main__":
    main()
