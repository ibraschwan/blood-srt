# blood-srt

A streaming subtitle tool for SRT and WebVTT, written in [Blood](https://github.com/anomalyco/blood).
It shifts timings, converts between the two formats, fixes overlapping cues, merges two tracks
and reports reading-speed statistics. It reads in 1 MiB pieces, so memory stays flat however long
the file is.

```console
$ blood-srt movie.srt --shift +2.5s
1
00:00:03,700 --> 00:00:06,500
<i>Previously, on the night shift...</i>
...
$ blood-srt movie.srt --to vtt --fix-overlaps -o movie.vtt
$ blood-srt movie.srt --stats
cues:              4
overlapping cues:  1
reading speed:     10.3 chars/s average, 13.1 max (cue 2)
...
```

Status: **MVP, pre-alpha** (like Blood itself). Built and tested with Blood 0.0.22 on macOS arm64.

## Build

```sh
blood test                                 # unit tests (Blood)
blood build bsrt.main -o blood-srt         # release binary
python3 tests/test_cli.py ./blood-srt      # black-box tests (uses ffmpeg if installed)
```

## Usage

```text
blood-srt INPUT [--shift T] [--to srt|vtt] [--fix-overlaps] [--merge OTHER] [--stats] [-o OUT]
```

| Option | Effect |
|---|---|
| `--shift T` | moves every cue by `T`: `+1.5s`, `-500ms`, `2.25` (seconds) or `-00:00:01,250` |
| `--to srt\|vtt` | output format (default: the input's format) |
| `--fix-overlaps` | a cue that runs into the next one now ends where the next starts |
| `--merge OTHER` | interleaves the cues of a second file by start time |
| `--stats` | prints counts instead of subtitles (see below) |
| `-o OUT` | writes to a file instead of standard output |

The operations combine and run in this order: merge, shift, fix overlaps, then write or count.
Exit status: `0` ok, `2` bad arguments or an unreadable file.

Details:

* Input: SRT or WebVTT (detected by the `WEBVTT` header), UTF-8 with or without a byte order
  mark, LF or CRLF. Timestamps may be `HH:MM:SS,mmm`, `HH:MM:SS.mmm` or `MM:SS.mmm`, with more
  than two hour digits allowed. Blocks without a timing line are skipped, and so are WebVTT
  `NOTE`, `STYLE` and `REGION` blocks. Cue text is copied byte for byte, markup included.
* SRT output is renumbered from 1. WebVTT output keeps cue identifiers and cue settings, but drops
  SRT sequence numbers when converting from SRT. It also drops SRT `X1: X2: Y1: Y2:` coordinates,
  which have no WebVTT meaning.
* After `--shift`, a cue that would end before 0:00 is dropped, and one that would start before
  0:00 starts at 0:00.
* `--merge` assumes each input is already in time order, as players expect. It streams both files
  and doesn't sort.
* `--stats` reports: cue count, time span, total cue time, shortest and longest cue, overlapping
  pairs, empty cues, reading speed (visible characters per second, without markup and line
  breaks; average and maximum), cues over 17 and 21 characters per second (common subtitling
  guideline limits), cues shorter than 0.83 s and cues longer than 7 s.

`examples/run-examples.sh` runs every operation on `examples/movie.srt`. Its output is in
`examples/output.txt`.

## Tests

* `src/srt_tests.blood` (10 tests): timestamp forms, shift amounts, argument parsing, SRT/WebVTT
  block parsing (ids, settings, CRLF, NOTE and header blocks), visible-character counting, the
  reader with chunk sizes of 7–64 bytes (blocks split across reads), and shift, convert, fix,
  merge and stats run end to end on an in-memory file system.
* `tests/test_cli.py` (617 checks) is independent of the Blood code. A separate Python parser
  and writer models every operation. 300 random SRT and WebVTT files (CRLF, BOM, Unicode, markup,
  ids, settings, NOTE/STYLE blocks, extra blank lines, no final newline, unsorted cues) go
  through both, and the outputs must be byte-identical. Other cases cover merge, stats, two
  4–4.6 MB files that span several read chunks, and SRT→VTT→SRT and shift+/shift− round trips.
  **ffmpeg** converts the same files as a second implementation, and its cues must match. Exit
  codes are checked too.
* To confirm the test can fail, the model was altered to skip `--fix-overlaps`: 113 of 617
  checks then failed.

## Benchmark

`benchmarks/generate-data` writes seeded SRT files with 10k, 100k and 1M cues (0.7, 7.1 and
73.9 MB). The cues have one or two lines with some markup and Unicode, and about 10% overlap.
`benchmarks/run` times three jobs (shift by +1.5 s, convert SRT to WebVTT, stats), each run 10
times (5 for 1M cues), interleaved, after a warm-up. Every tool writes to a file. Every output was
parsed by the test suite's independent parser and had exactly the expected cues, or the expected
stats counts.

Competitors:

* **python stdlib**: `competitors/py_srt.py`, the usual whole-file, regex-based script. pysubs2,
  the obvious library, **isn't installed** on the test machine and wasn't measured.
* **ffmpeg 9.0.2**: shift with `-itsoffset`, conversion by output extension. It has no stats mode.

Results from 2026-12-25 on an Apple M5 (10 cores, 32 GB), macOS 27, warm page cache. **The
machine was shared with other jobs (load average ≈ 10–17 during the run)**, so absolute times are
noisy. Full tables are in [`benchmarks/results/latest.md`](benchmarks/results/latest.md).

| job, 1M cues (73.9 MB) | blood-srt | python stdlib | ffmpeg |
|---|---:|---:|---:|
| shift +1.5 s | **253 ms**, 3.9 MB RSS | 3.59 s, 702 MB | 9.29 s, 324 MB |
| SRT → WebVTT | **242 ms**, 3.9 MB | 3.48 s, 685 MB | 9.69 s, 324 MB |
| stats | **232 ms**, 2.9 MB | 3.17 s, 620 MB | – |

What this shows and doesn't show:

* blood-srt was the fastest in all 8 cases. Against the Python script it was 7.9–8.9× faster at
  10k cues (much of that is Python start-up) and 12–16× faster at 100k and 1M. Against ffmpeg it
  was 15–40× faster. ffmpeg is a general media tool that decodes subtitles into its internal
  format, so this isn't a fault in ffmpeg's subtitle code.
* Memory stayed flat: peak RSS was 2.6–3.9 MB at every size. The Python script and ffmpeg grow
  with the input (620–702 MB and 324 MB at 1M cues).
* A dedicated library like pysubs2 or srt, or a Rust tool, could be much closer. None of them was
  available to measure.
* The stats labels were renamed after the run ("total cue time", "shorter than 0.83s"). That
  changes only the label text, not the work.

## Limits

* No SSA/ASS, TTML or SBV, and no sorting of unsorted input.
* WebVTT `STYLE`/`REGION` blocks and `NOTE`s are not carried over to the output.
* Non-UTF-8 legacy encodings (Windows-1254 and others) pass through unchanged, but the
  reading-speed count assumes UTF-8.

## License

MIT. See [LICENSE](LICENSE).
