#!/bin/sh
# Runs each blood-srt operation on the example files.
set -eu
cd "$(dirname "$0")"
bin=../blood-srt
echo "== shift +2.5 s =="; $bin movie.srt --shift +2.5s
echo "== to WebVTT, fixing the overlap =="; $bin movie.srt --to vtt --fix-overlaps
echo "== merge the commentary track =="; $bin movie.srt --merge commentary.srt
echo "== stats =="; $bin movie.srt --stats
