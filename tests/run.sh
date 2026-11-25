#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
F=tests/fixtures
T="$(mktemp -d)"
PY="python3 scripts/pre_post_check.py"
fail=0
python3 tests/build_fixtures.py "$T" || { echo "fixture build failed"; exit 1; }
expect() { if grep -qF -- "$3" <<<"$2"; then echo "ok   $1"; else echo "FAIL $1: missing '$3'"; fail=1; fi; }
refute() { if grep -qF -- "$3" <<<"$2"; then echo "FAIL $1: should not contain '$3'"; fail=1; else echo "ok   $1"; fi; }

# negative: all-good captions, vertical video, clean rights -> every platform PASS, exit 0
out=$($PY --video $T/vertical.mp4 --captions $F/captions_good.json --transcript $F/transcript.srt \
  --cover $T/cover.png --cover-text "3 ways to cut editing time" --rights $F/rights_clean.json); rc=$?
[ $rc -eq 0 ] && echo "ok   good-exit0" || { echo "FAIL good exit=$rc"; fail=1; }
expect good-video "$out" "VIDEO: 540x960, 2.0s"
refute good-no-fix "$out" " FIX "
expect good-claims "$out" "0 unmatched"
expect good-unverified "$out" "UNVERIFIED RULE"

# bad captions
out=$($PY --video $T/vertical.mp4 --captions $F/captions_bad.json --transcript $F/transcript.srt --rights $F/rights_clean.json); rc=$?
[ $rc -eq 1 ] && echo "ok   bad-exit1" || { echo "FAIL bad exit=$rc"; fail=1; }
expect ig-hashtags "$out" "31 hashtags > 30"
expect x-length "$out" "> 280"
expect tiktok-promise "$out" "promise not found in transcript: \"Free template pack inside.\""
expect threads-cta "$out" "CTA differs: ['subscribe']"
expect unmatched-count "$out" "1 unmatched"
expect yt-pass "$out" "youtube_shorts   PASS"
expect linkedin-pass "$out" "linkedin         PASS"

# 16:9 negative case
out=$($PY --video $T/wide.mp4 --captions $F/captions_good.json --transcript $F/transcript.srt)
expect wide-ig "$out" "aspect 1280x720 is not 9:16 vertical"
expect wide-yt "$out" "wider than square"
expect wide-x-pass "$out" "x                PASS"

# duration limit via custom limits
python3 - "$T" <<'PY'
import json, sys
d = json.load(open("references/platform-limits.json"))
d["platforms"]["youtube_shorts"]["duration_max_s"] = 1
json.dump(d, open(sys.argv[1] + "/limits_short.json", "w"))
PY
out=$($PY --video $T/vertical.mp4 --captions $F/captions_good.json --limits $T/limits_short.json)
expect duration "$out" "duration 2.0s > 1s"

# disclosure + rights
out=$($PY --video $T/vertical.mp4 --captions $F/captions_good.json --rights $F/rights_ai.json)
expect label-ig "$out" "AI label needed (realistic_ai_video, synthetic_voice)"
j=$($PY --json --video $T/vertical.mp4 --captions $F/captions_good.json --rights $F/rights_ai.json | jq -r '.platforms.facebook.issues[]')
refute label-fb-disclosed "$j" "AI label needed"
expect yt-own-voice "$out" "AI label needed (realistic_ai_video)"
expect brand-uncleared "$out" "not cleared: Demo Brand logo"
refute person-cleared "$out" "not cleared: Demo Person"

# cover shape
out=$($PY --video $T/vertical.mp4 --captions $F/captions_good.json --cover $T/wide.mp4 2>&1)
expect cover-note "$out" "COVER NOTE: cover 1280x720"

# bad input
$PY --video $T/vertical.mp4 --captions /nonexistent.json >/dev/null 2>&1; [ $? -eq 2 ] && echo "ok   bad-input-exit2" || { echo "FAIL bad input"; fail=1; }
echo '{"myspace":"x"}' > $T/c.json
$PY --video $T/vertical.mp4 --captions $T/c.json >/dev/null 2>&1; [ $? -eq 2 ] && echo "ok   unknown-platform" || { echo "FAIL unknown platform"; fail=1; }

[ $fail -eq 0 ] && echo "ALL PASS" || { echo "FAILED"; exit 1; }
