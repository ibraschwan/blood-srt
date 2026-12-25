#!/usr/bin/env python3
"""Black-box tests for blood-srt, independent of the Blood code.

* A separate Python parser/writer models every operation (shift, convert, fix overlaps, merge,
  stats). Random SRT and WebVTT files (CRLF, BOM, Unicode, markup, ids, settings, NOTE/STYLE
  blocks, missing final newline, extra blank lines) go through blood-srt and the model; the cue
  lists must be equal.
* Large files (several 1 MiB chunks) check the streaming reader.
* Round trips: SRT -> VTT -> SRT, and shift +x then -x.
* ffmpeg (if installed) converts the same files; its cues must match blood-srt's.
* Exit codes and error messages.

Usage: python3 tests/test_cli.py [./blood-srt]
"""
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile

BIN = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "blood-srt"))
TIME = re.compile(r"^\s*(?:(\d+):)?(\d+):(\d+)(?:[,.](\d+))?")
failures = 0
checks = 0


def check(cond, what):
    global failures, checks
    checks += 1
    if not cond:
        failures += 1
        print("FAIL:", what)


# ---------------------------------------------------------------- model

def parse_time(s):
    m = TIME.match(s)
    if not m:
        return None, s
    h, mi, se, fr = m.groups()
    if int(mi) > 59 or int(se) > 59:
        return None, s
    ms = 0
    if fr is not None:
        f = fr[:3]
        ms = int(f) * (100 if len(f) == 1 else 10 if len(f) == 2 else 1)
    t = ((int(h or 0) * 60 + int(mi)) * 60 + int(se)) * 1000 + ms
    return t, s[m.end():]


def parse(data: bytes):
    """Answers (cues, is_vtt). A cue is a dict: start, end, id, settings, text (bytes)."""
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    vtt = data.startswith(b"WEBVTT")
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    blocks, cur = [], []
    for ln in lines:
        if ln.rstrip(b"\r") == b"":
            if cur:
                blocks.append(cur)
                cur = []
        else:
            cur.append(ln)
    if cur:
        blocks.append(cur)
    cues = []
    for b in blocks:
        first = b[0].rstrip(b"\r \t")
        if first.startswith(b"WEBVTT") or first[:4] in (b"NOTE", b"STYL", b"REGI"):
            continue
        ident = b""
        for i, ln in enumerate(b):
            ln2 = ln.rstrip(b"\r \t")
            if b"-->" in ln2:
                left, right = ln2.split(b"-->", 1)
                st, _ = parse_time(left.decode("latin-1"))
                en, rest = parse_time(right.decode("latin-1"))
                if st is None or en is None:
                    break
                text = b"\n".join(x[:-1] if x.endswith(b"\r") else x for x in b[i + 1:])
                cues.append(dict(start=st, end=en, id=ident.decode("utf-8", "replace"),
                                 settings=rest.strip(" \t").encode("latin-1").decode("utf-8", "replace"), text=text))
                break
            if i == 0:
                ident = ln2
        # blocks without a timing line are skipped
    return cues, vtt


def fmt_time(ms, sep):
    ms = max(ms, 0)
    return "%02d:%02d:%02d%s%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, sep, ms % 1000)


def write(cues, vtt, keep_ids):
    out = [b"WEBVTT\n\n"] if vtt else []
    for n, c in enumerate(cues, 1):
        if vtt:
            if c["id"] and (keep_ids or not c["id"].isdigit()):
                out.append(c["id"].encode() + b"\n")
            line = fmt_time(c["start"], ".") + " --> " + fmt_time(c["end"], ".")
            if c["settings"] and not c["settings"].startswith("X1:"):
                line += " " + c["settings"]
            out.append(line.encode() + b"\n")
        else:
            out.append(b"%d\n" % n + (fmt_time(c["start"], ",") + " --> " + fmt_time(c["end"], ",")).encode() + b"\n")
        out.append(c["text"] + b"\n\n")
    return b"".join(out)


def model(data, other=None, shift=0, to=None, fix=False):
    cues, vtt = parse(data)
    if other is not None:
        b, _ = parse(other)
        merged, i, j = [], 0, 0
        while i < len(cues) or j < len(b):
            if j >= len(b) or (i < len(cues) and cues[i]["start"] <= b[j]["start"]):
                merged.append(cues[i]); i += 1
            else:
                merged.append(b[j]); j += 1
        cues = merged
    res = []
    for c in cues:
        if c["end"] + shift < 0:
            continue
        res.append(dict(c, start=max(c["start"] + shift, 0), end=c["end"] + shift))
    if fix:
        for k in range(len(res) - 1):
            if res[k]["end"] > res[k + 1]["start"]:
                res[k]["end"] = max(res[k + 1]["start"], res[k]["start"])
    out_vtt = (to == "vtt") or (to is None and vtt)
    return write(res, out_vtt, vtt and out_vtt)


def visible(text: bytes):
    n, ang, br = 0, False, False
    for ch in text.decode("utf-8", "replace"):
        if ch == "<":
            ang = True
        elif ch == ">" and ang:
            ang = False
        elif ch == "{":
            br = True
        elif ch == "}" and br:
            br = False
        elif not ang and not br and ch != "\n":
            n += 1
    return n


# ---------------------------------------------------------------- generators

WORDS = ["hello", "world", "çağrı", "日本語", "naïve", "<i>yes</i>", "{\\an8}top", "-->", "a,b", "12:00", "—"]


def gen(rng, n, vtt=None, sorted_=True):
    vtt = rng.random() < 0.4 if vtt is None else vtt
    nl = b"\r\n" if rng.random() < 0.3 else b"\n"
    parts = []
    if rng.random() < 0.2:
        parts.append(b"\xef\xbb\xbf")
    if vtt:
        parts.append(b"WEBVTT" + (b" - test" if rng.random() < 0.5 else b"") + nl + nl)
        if rng.random() < 0.5:
            parts.append(b"STYLE" + nl + b"::cue { color: red }" + nl + nl)
    t = rng.randrange(0, 5000)
    for i in range(n):
        if not sorted_:
            t = rng.randrange(0, 100000)
        start = t
        end = start + rng.choice([0, 100, 800, 1500, 3000, 9000])
        t += rng.choice([0, 200, 1000, 2500, 4000])
        if vtt and rng.random() < 0.1:
            parts.append(b"NOTE a comment" + nl + b"more" + nl + nl)
        if vtt:
            if rng.random() < 0.5:
                parts.append(rng.choice([b"%d" % (i + 1), b"cue-%d" % i, b"intro"]) + nl)
            ts = lambda ms: (fmt_time(ms, ".")[3:] if ms < 3600000 and rng.random() < 0.5 else fmt_time(ms, ".")).encode()
            line = ts(start) + b" --> " + ts(end)
            if rng.random() < 0.3:
                line += b" align:start line:0%"
        else:
            parts.append(b"%d" % (i + 1) + nl)
            line = fmt_time(start, ",").encode() + b" --> " + fmt_time(end, ",").encode()
            if rng.random() < 0.05:
                line += b" X1:10 X2:20 Y1:30 Y2:40"
        parts.append(line + nl)
        for _ in range(rng.choice([0, 1, 1, 2, 3]) if rng.random() < 0.97 else 0):
            parts.append(" ".join(rng.choice(WORDS) for _ in range(rng.randrange(1, 6))).encode() + nl)
        parts.append(nl * rng.choice([1, 1, 1, 2, 3]))
    data = b"".join(parts)
    if rng.random() < 0.2:
        data = data.rstrip(b"\r\n")
    return data


# ---------------------------------------------------------------- runner

def run(args, input_path):
    p = subprocess.run([BIN, input_path] + args, capture_output=True)
    return p.returncode, p.stdout, p.stderr


def main():
    tmp = tempfile.mkdtemp(prefix="blood-srt-test-")
    a_path, b_path, o_path = (os.path.join(tmp, x) for x in ("a.sub", "b.sub", "o.sub"))
    rng = random.Random(20261225)
    ops = [
        ([], {}),
        (["--to", "vtt"], dict(to="vtt")),
        (["--to", "srt"], dict(to="srt")),
        (["--shift", "+1.25s"], dict(shift=1250)),
        (["--shift", "-3s"], dict(shift=-3000)),
        (["--shift", "-00:00:00,750", "--fix-overlaps"], dict(shift=-750, fix=True)),
        (["--fix-overlaps", "--to", "vtt"], dict(fix=True, to="vtt")),
    ]
    for case in range(300):
        data = gen(rng, rng.randrange(0, 40), sorted_=rng.random() < 0.8)
        open(a_path, "wb").write(data)
        args, kw = ops[case % len(ops)]
        code, out, err = run(args, a_path)
        want = model(data, **kw)
        check(code == 0 and out == want, f"random case {case} {args}: code={code} err={err[:200]!r}")
        if out != want and failures < 4:
            print("--- input", data[:600]); print("--- got", out[:600]); print("--- want", want[:600])
    # merge
    for case in range(60):
        da, db = gen(rng, rng.randrange(0, 30)), gen(rng, rng.randrange(0, 30))
        open(a_path, "wb").write(da); open(b_path, "wb").write(db)
        fix = case % 2 == 0
        code, out, _ = run(["--merge", b_path] + (["--fix-overlaps"] if fix else []), a_path)
        check(code == 0 and out == model(da, other=db, fix=fix), f"merge case {case}")
    # stats against the model
    for case in range(40):
        data = gen(rng, rng.randrange(1, 60))
        open(a_path, "wb").write(data)
        code, out, _ = run(["--stats"], a_path)
        cues, _ = parse(data)
        text = out.decode()
        check(f"cues:              {len(cues)}\n" in text, f"stats count {case}")
        ov = sum(1 for x, y in zip(cues, cues[1:]) if x["end"] > y["start"])
        check(f"overlapping cues:  {ov}\n" in text, f"stats overlaps {case}")
        over21 = sum(1 for c in cues if c["end"] > c["start"] and visible(c["text"]) * 1000 / (c["end"] - c["start"]) > 21)
        check(f"over 21 chars/s:   {over21}\n" in text, f"stats over21 {case}: want {over21}\n{text}")
        empty = sum(1 for c in cues if visible(c["text"]) == 0)
        check(f"empty cues:        {empty}\n" in text, f"stats empty {case}")
    # large files across many 1 MiB chunks, written with -o
    for vtt in (False, True):
        data = gen(random.Random(7 + vtt), 60000, vtt=vtt)
        open(a_path, "wb").write(data)
        code, out, _ = run(["--shift", "+0.5s", "--fix-overlaps", "-o", o_path], a_path)
        got = open(o_path, "rb").read()
        check(code == 0 and out == b"" and got == model(data, shift=500, fix=True), f"large file vtt={vtt} ({len(data)} bytes)")
    # round trips
    for case in range(30):
        data = gen(rng, rng.randrange(1, 40), vtt=False)
        open(a_path, "wb").write(data)
        _, srt, _ = run([], a_path)
        open(b_path, "wb").write(srt)
        _, vtt, _ = run(["--to", "vtt"], b_path)
        open(o_path, "wb").write(vtt)
        _, back, _ = run(["--to", "srt"], o_path)
        # SRT X1: coordinates are dropped by the VTT step
        check(back == model(srt, to="srt").replace(b" X1:10 X2:20 Y1:30 Y2:40", b""), f"srt-vtt-srt round trip {case}")
        _, up, _ = run(["--shift", "+7.5s"], b_path)
        open(o_path, "wb").write(up)
        _, down, _ = run(["--shift", "-7.5s"], o_path)
        check(down == srt, f"shift round trip {case}")
    # ffmpeg as a second, unrelated implementation (plain text: ffmpeg rewrites markup)
    ff = shutil.which("ffmpeg")
    if ff:
        for case in range(15):
            r = random.Random(500 + case)
            parts = []
            for i in range(r.randrange(1, 50)):
                st = i * 3000 + r.randrange(0, 1000)
                parts.append(f"{i + 1}\n{fmt_time(st, ',')} --> {fmt_time(st + r.randrange(100, 2500), ',')}\n"
                             f"line {i} çağrı\nsecond {r.randrange(1000)}\n\n")
            data = "".join(parts).encode()
            src = os.path.join(tmp, "ff.srt")
            open(src, "wb").write(data)
            fv = os.path.join(tmp, "ff.vtt")
            subprocess.run([ff, "-loglevel", "error", "-y", "-i", src, fv], check=True)
            _, ours, _ = run(["--to", "vtt"], src)
            theirs = [(c["start"], c["end"], c["text"]) for c in parse(open(fv, "rb").read())[0]]
            mine = [(c["start"], c["end"], c["text"]) for c in parse(ours)[0]]
            check(mine == theirs and len(mine) > 0, f"ffmpeg srt->vtt case {case}")
            _, ours_back, _ = run(["--to", "srt"], fv)
            fs = os.path.join(tmp, "ff2.srt")
            subprocess.run([ff, "-loglevel", "error", "-y", "-i", fv, fs], check=True)
            check(parse(ours_back)[0] == parse(open(fs, "rb").read())[0] or
                  [(c["start"], c["end"], c["text"]) for c in parse(ours_back)[0]] ==
                  [(c["start"], c["end"], c["text"]) for c in parse(open(fs, "rb").read())[0]],
                  f"ffmpeg vtt->srt case {case}")
    else:
        print("note: ffmpeg not found, skipped the ffmpeg comparison")
    # errors
    code, _, err = run([], os.path.join(tmp, "missing.srt"))
    check(code == 2 and b"missing.srt" in err, "missing file -> 2")
    code, _, _ = run(["--to", "ass"], a_path)
    check(code == 2, "bad --to -> 2")
    code, _, _ = run(["--shift", "soon"], a_path)
    check(code == 2, "bad --shift -> 2")
    code, out, _ = run(["--help"], a_path)
    check(code == 0 and b"usage" in out, "--help -> 0")
    open(a_path, "wb").write(b"")
    code, out, _ = run([], a_path)
    check(code == 0 and out == b"", "empty input")
    shutil.rmtree(tmp)
    print(f"{checks - failures}/{checks} checks passed")
    if failures:
        sys.exit(1)
    print("ok: all black-box checks passed")


if __name__ == "__main__":
    main()
