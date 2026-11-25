#!/usr/bin/env python3
"""Build synthetic fixtures into tests/fixtures (captions, transcript) and a temp dir (videos)."""
import json, os, subprocess, sys
fx = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
out = sys.argv[1]
os.makedirs(fx, exist_ok=True); os.makedirs(out, exist_ok=True)

def ff(args):
    subprocess.run(["ffmpeg", "-y", "-v", "error"] + args, check=True)

ff(["-f", "lavfi", "-i", "testsrc=size=540x960:rate=15:duration=2", "-f", "lavfi", "-i", "sine=duration=2",
    "-shortest", "-pix_fmt", "yuv420p", os.path.join(out, "vertical.mp4")])
ff(["-f", "lavfi", "-i", "testsrc=size=1280x720:rate=15:duration=2", "-pix_fmt", "yuv420p", os.path.join(out, "wide.mp4")])
ff(["-f", "lavfi", "-i", "testsrc=size=540x960", "-frames:v", "1", os.path.join(out, "cover.png")])

good_tags = " #editing #tips"
good = {
    "instagram": "3 ways to cut editing time in half. Follow for more." + good_tags,
    "tiktok": "3 ways to cut editing time in half. Follow for more." + good_tags,
    "youtube_shorts": {"title": "3 ways to cut editing time in half", "description": "Follow for more." + good_tags},
    "facebook": "3 ways to cut editing time in half. Follow for more.",
    "threads": "3 ways to cut editing time in half. Follow for more.",
    "x": "3 ways to cut editing time in half. Follow for more.",
    "linkedin": "3 ways to cut editing time in half. Follow for more." + good_tags,
}
bad = json.loads(json.dumps(good))
bad["instagram"] = "3 ways to cut editing time in half. Follow for more. " + " ".join("#tag%d" % i for i in range(31))
bad["tiktok"] = "3 ways to cut editing time in half. Free template pack inside. Follow for more."
bad["x"] = "3 ways to cut editing time in half. Follow for more. " + "word " * 60
bad["threads"] = "3 ways to cut editing time in half. Subscribe for more."
json.dump(good, open(os.path.join(fx, "captions_good.json"), "w"), indent=2)
json.dump(bad, open(os.path.join(fx, "captions_bad.json"), "w"), indent=2)
