# pre-post-check

Short videos get posted with a caption that promises something the video never says, a caption too long for one platform, or an AI voice with no label. This skill checks the video, cover and captions in one pass and gives a PASS or FIX line per platform.

## What it checks

1. Consistency: promises in captions and cover text against the transcript, and whether the call to action matches on every platform.
2. Platform limits: caption length, hashtag count, title length, duration and aspect ratio (ffprobe). Limits live in `references/platform-limits.json` with a source URL and a `verified` flag each.
3. Disclosure and rights: AI label rules per platform (`references/disclosure-rules.json`), music licence, real people and brand logos.

## Install

```bash
git clone https://github.com/umerdarazkha-debug/pre-post-check ~/.claude/skills/pre-post-check
```

Needs `python3` (3.9 or newer, stdlib only) and `ffprobe`.

## Use

Ask Claude: "Pre-post check this video" and give the video, the cover and the captions per platform. Or run `python3 scripts/pre_post_check.py --help`.

## Limits

- Several limits are unverified. The output says which. Check them in each platform's upload screen.
- The keyword check is a first filter. Claude's reading of the transcript is the real consistency check.
- It does not post anything.

## Tests

`bash tests/run.sh` (needs ffmpeg and jq). Fixtures are synthetic.

## License

MIT
