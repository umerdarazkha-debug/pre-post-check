#!/usr/bin/env python3
"""Pre-post check for a short video: consistency, platform limits, disclosure and rights.

Usage:
  python3 scripts/pre_post_check.py --video clip.mp4 --captions captions.json \
      [--transcript clip.srt] [--cover cover.png] [--cover-text "TEXT"] \
      [--rights rights.json] [--limits references/platform-limits.json] \
      [--x-premium] [--json]
Exit code: 0 all PASS, 1 at least one FIX, 2 bad input.
Stdlib only. Needs ffprobe on PATH.
"""
from __future__ import annotations
import argparse, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "..", "references")
PLATFORMS = ["instagram", "tiktok", "youtube_shorts", "facebook", "threads", "x", "linkedin"]

STOP = set("""a an the and or but if then so to of in on at for with from by as is are was were be been it its this that
these those i you we they he she my your our their me us them do does did not no yes can will just have has had
about into out up down over more most very than too also all any each some here there what when who how why which
let lets get got one two ok""".split())
NUMWORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
            "eight": "8", "nine": "9", "ten": "10", "twelve": "12"}
CTA_FAMILIES = {
    "follow": r"\bfollow\b", "subscribe": r"\bsubscribe\b", "save": r"\bsave (this|it|for)\b|\bsave\b",
    "comment": r"\bcomment\b", "share": r"\bshare\b", "link": r"link in (my )?bio|\bclick (the )?link\b|\blink below\b",
    "dm": r"\bdm me\b|\bdm\b", "signup": r"\bsign ?up\b|\bjoin\b", "like": r"\blike (this|and)\b",
}
PROMISE = re.compile(r"\d|\bfree\b|\bhow to\b|\bsecret\b|\bsteps?\b|\bways?\b|\btips?\b|\blearn\b|\bshow\b|\bwhy\b|"
                     r"\bnever\b|\bbest\b|\bfastest\b|\bwithout\b|\bin \d+ ?(sec|min)", re.I)


def die(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(2)


def load_json(path, what):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        die("cannot read %s %s: %s" % (what, path, e))


def ffprobe(path):
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
                             capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        die("ffprobe failed on %s: %s" % (path, e))
    d = json.loads(out)
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    if not v:
        die("no video stream in " + path)
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    rot = int(v.get("tags", {}).get("rotate", rot))
    if abs(rot) % 180 == 90:
        w, h = h, w
    dur = v.get("duration") or d.get("format", {}).get("duration")
    return {"width": w, "height": h, "duration": float(dur) if dur else 0.0}


def read_transcript(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    lines = []
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.isdigit() or "-->" in ln or ln.upper().startswith("WEBVTT"):
            continue
        lines.append(ln)
    return " ".join(lines)


def tokens(text):
    out = []
    for w in re.findall(r"[a-z0-9']+", text.lower()):
        w = w.strip("'")
        w = NUMWORDS.get(w, w)
        if w in STOP or len(w) < 2 and not w.isdigit():
            continue
        if len(w) > 5 and w.endswith("ing"):
            w = w[:-3]
        elif len(w) > 4 and w.endswith("ed"):
            w = w[:-2]
        elif len(w) > 3 and w.endswith("s"):
            w = w[:-1]
        out.append(w)
    return out


def split_caption(val):
    """Return (title, body) from a string or {title, description}."""
    if isinstance(val, dict):
        return val.get("title", "") or "", val.get("description", val.get("caption", "")) or ""
    return "", val or ""


def hashtags(text):
    return re.findall(r"(?<!\w)#\w+", text, re.U)


def ctas(text):
    t = text.lower()
    return sorted(k for k, rx in CTA_FAMILIES.items() if re.search(rx, t))


def strip_noise(sentence):
    s = re.sub(r"https?://\S+|#\w+|@\w+", " ", sentence)
    for rx in CTA_FAMILIES.values():
        s = re.sub(rx, " ", s, flags=re.I)
    return s


def claims_from(captions, cover_text):
    """Return list of dicts: {text, tokens, sources}. Cover lines count as source 'cover'."""
    found = {}

    def add(text, src):
        toks = tokens(strip_noise(text))
        if len(toks) < 2:
            return
        key = tuple(sorted(set(toks)))
        c = found.setdefault(key, {"text": text.strip(), "tokens": sorted(set(toks)), "sources": []})
        if src not in c["sources"]:
            c["sources"].append(src)

    for ln in re.split(r"[\n|]+", cover_text or ""):
        if ln.strip():
            add(ln, "cover")
    for p, val in captions.items():
        title, body = split_caption(val)
        sents = [s for s in re.split(r"(?<=[.!?])\s+|\n+", (title + ". " + body).strip()) if s.strip()]
        for i, s in enumerate(sents):
            if i == 0 or PROMISE.search(s):
                add(s, p)
    return list(found.values())


def check_claims(captions, cover_text, transcript, threshold=0.6):
    tset = set(tokens(transcript))
    unmatched, matched = [], []
    for c in claims_from(captions, cover_text):
        hit = [t for t in c["tokens"] if t in tset]
        ratio = len(hit) / len(c["tokens"])
        c["overlap"] = round(ratio, 2)
        c["missing"] = [t for t in c["tokens"] if t not in tset]
        (matched if ratio >= threshold else unmatched).append(c)
    return matched, unmatched


def check_limits(p, rule, cap, video, x_premium):
    issues = []
    title, body = split_caption(cap)
    maxc = rule.get("caption_max_chars")
    if p == "x" and x_premium and rule.get("caption_max_chars_premium"):
        maxc = rule["caption_max_chars_premium"]
    if maxc is not None and len(body) > maxc:
        issues.append("caption %d chars > %d" % (len(body), maxc))
    tmax = rule.get("title_max_chars")
    if tmax is not None and len(title) > tmax:
        issues.append("title %d chars > %d" % (len(title), tmax))
    nh = len(hashtags(title + " " + body))
    hmax = rule.get("hashtags_max")
    if hmax is not None and nh > hmax:
        kind = "recommended" if rule.get("hashtags_max_kind") == "recommended" else "limit"
        issues.append("%d hashtags > %d (%s)" % (nh, hmax, kind))
    dmax = rule.get("duration_max_s")
    if dmax is not None and video["duration"] > dmax + 0.05:
        issues.append("duration %.1fs > %ss" % (video["duration"], dmax))
    ratio = video["width"] / float(video["height"])
    a = rule.get("aspect", "any")
    if a == "vertical" and not (0.5 <= ratio <= 0.6):
        issues.append("aspect %dx%d is not 9:16 vertical" % (video["width"], video["height"]))
    if a == "square_or_vertical" and ratio > 1.0:
        issues.append("aspect %dx%d is wider than square (will not count as a Short)" % (video["width"], video["height"]))
    unv = [k for k, v in (rule.get("verified") or {}).items() if not v]
    return issues, unv


def check_rights(p, drule, rights):
    issues, notes = [], []
    trig = set(drule.get("triggers", []))
    active = set()
    if rights.get("realistic_ai_video"): active.add("realistic_ai_video")
    if rights.get("synthetic_likeness"): active.add("synthetic_likeness")
    if rights.get("ai_music"): active.add("ai_music")
    if rights.get("synthetic_voice"):
        active.add("synthetic_voice")
        if not rights.get("voice_is_own_clone"):
            active.add("synthetic_voice_other")
    hit = sorted(trig & active)
    if hit and p not in (rights.get("disclosed_on") or []):
        issues.append("AI label needed (%s): %s" % (", ".join(hit), drule["action"]))
    if not drule.get("verified"):
        notes.append("UNVERIFIED RULE: check %s" % drule["source_url"])
    return issues, notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--captions", required=True)
    ap.add_argument("--transcript")
    ap.add_argument("--cover")
    ap.add_argument("--cover-text", default="")
    ap.add_argument("--rights")
    ap.add_argument("--limits", default=os.path.join(REF, "platform-limits.json"))
    ap.add_argument("--disclosure", default=os.path.join(REF, "disclosure-rules.json"))
    ap.add_argument("--x-premium", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    for f in (a.video, a.captions):
        if not os.path.exists(f):
            die("missing file " + f)
    captions = load_json(a.captions, "captions")
    if not isinstance(captions, dict):
        die("captions.json must be an object {platform: caption}")
    unknown = [k for k in captions if k not in PLATFORMS]
    if unknown:
        die("unknown platform keys: " + ", ".join(unknown))
    limits = load_json(a.limits, "limits")["platforms"]
    disc = load_json(a.disclosure, "disclosure")["platforms"]
    rights = load_json(a.rights, "rights") if a.rights else {}
    video = ffprobe(a.video)
    cover = None
    if a.cover:
        if not os.path.exists(a.cover):
            die("missing cover " + a.cover)
        cover = ffprobe(a.cover)

    res = {p: {"issues": [], "notes": []} for p in captions}

    # (a) consistency
    consistency = {"checked": False, "unmatched": [], "matched": [], "cta": {}}
    if a.transcript:
        if not os.path.exists(a.transcript):
            die("missing transcript " + a.transcript)
        tr = read_transcript(a.transcript)
        consistency["checked"] = True
        m, u = check_claims(captions, a.cover_text, tr)
        consistency["matched"], consistency["unmatched"] = m, u
        for c in u:
            for s in c["sources"]:
                if s in res:
                    res[s]["issues"].append("promise not found in transcript: \"%s\" (missing: %s)" % (c["text"], ", ".join(c["missing"])))
    for p, val in captions.items():
        consistency["cta"][p] = ctas(" ".join(split_caption(val)))
    sets = [tuple(v) for v in consistency["cta"].values()]
    if sets:
        mode = max(set(sets), key=sets.count)
        consistency["cta_reference"] = list(mode)
        for p, v in consistency["cta"].items():
            if tuple(v) != mode:
                res[p]["issues"].append("CTA differs: %s vs most platforms %s" % (v or "none", list(mode) or "none"))

    # (b) limits, (c) rights
    unverified_limits = {}
    for p, cap in captions.items():
        issues, unv = check_limits(p, limits[p], cap, video, a.x_premium)
        res[p]["issues"] += issues
        unverified_limits[p] = unv
        if unv:
            res[p]["notes"].append("UNVERIFIED RULE: limits %s (check %s)" % (", ".join(unv), limits[p]["source_url"]))
        i2, n2 = check_rights(p, disc[p], rights)
        res[p]["issues"] += i2
        res[p]["notes"] += n2
        for who in rights.get("real_people", []) + rights.get("brand_logos", []):
            name = who if isinstance(who, str) else who.get("name", "?")
            cleared = False if isinstance(who, str) else bool(who.get("cleared"))
            if not cleared:
                res[p]["issues"].append("not cleared: %s (get permission, blur or swap)" % name)
        if rights.get("music") in ("commercial_unlicensed", "unknown"):
            res[p]["issues"].append("music licence unclear (%s): use platform library or licensed track" % rights["music"])
    cover_notes = []
    if cover:
        r = cover["width"] / float(cover["height"])
        if not (0.5 <= r <= 0.6):
            cover_notes.append("cover %dx%d is not 9:16; vertical feeds will crop it" % (cover["width"], cover["height"]))

    out = {"video": video, "cover": cover, "cover_notes": cover_notes, "consistency": consistency, "platforms": res}
    status = {p: ("FIX" if r["issues"] else "PASS") for p, r in res.items()}
    out["status"] = status
    if a.json:
        print(json.dumps(out, indent=2))
    else:
        print("VIDEO: %dx%d, %.1fs" % (video["width"], video["height"], video["duration"]))
        print("")
        print("%-16s %-5s %s" % ("PLATFORM", "", "ISSUES"))
        for p in captions:
            r = res[p]
            first = r["issues"][0] if r["issues"] else "-"
            print("%-16s %-5s %s" % (p, status[p], first))
            for extra in r["issues"][1:]:
                print("%-22s %s" % ("", extra))
        print("")
        if not consistency["checked"]:
            print("CONSISTENCY: no transcript given, promises not checked")
        else:
            print("CONSISTENCY: %d claims matched, %d unmatched" % (len(consistency["matched"]), len(consistency["unmatched"])))
            for c in consistency["unmatched"]:
                print("  UNMATCHED [%s] %s (overlap %s, missing: %s)" % (",".join(c["sources"]), c["text"], c["overlap"], ", ".join(c["missing"])))
        for p, v in consistency["cta"].items():
            print("  CTA %-15s %s" % (p, ", ".join(v) or "none"))
        for n in cover_notes:
            print("COVER NOTE: " + n)
        shown = set()
        for p in captions:
            for n in res[p]["notes"]:
                if n not in shown:
                    shown.add(n)
                    print("[%s] %s" % (p, n))
        print("")
        print("RIGHTS REMINDERS (Claude fills rights.json from the transcript and cover):")
        print("  - Synthetic voice, face or realistic AI video: label it on each platform above.")
        print("  - Music: use a licensed or platform-library track.")
        print("  - Real people and brand logos on screen: list them, get permission or swap.")
        print("This is a helper, not professional advice. Check the figures before you act.")
    sys.exit(1 if "FIX" in status.values() else 0)


if __name__ == "__main__":
    main()
