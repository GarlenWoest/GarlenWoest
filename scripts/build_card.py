"""Builds the neofetch-style profile card (card-dark.svg / card-light.svg).

Run locally with no token to rebuild layout only, or in GitHub Actions with
GITHUB_TOKEN to count the public repos again. Private repos: assets/private.json.
Edit PROFILE below to change what the card says.
"""
import json
import os
import re
import subprocess
import tempfile
import urllib.request
from html import escape
from pathlib import Path

USER = "GarlenWoest"
ROOT = Path(__file__).resolve().parent.parent
TOKEN = os.environ.get("GITHUB_TOKEN")
# HTML is left out on purpose: most of it is saved test pages, not code
CODE = {".py": "Python", ".sql": "SQL", ".ts": "TypeScript", ".tsx": "TypeScript",
        ".js": "JavaScript", ".css": "CSS", ".sh": "Shell", ".mq5": "MQL5"}

# ---- content ---------------------------------------------------------------
# (key, value) rows; None = blank spacer; ("#", title) = section rule
PROFILE = [
    ("#", "garlen@woest"),
    ("Host", "Case Western Reserve University"),
    ("Kernel", "Finance & Business Analytics"),
    ("Program", "MS Business Analytics & Intelligence"),
    ("Background", "BSBA Finance, John Carroll University"),
    ("Experience", "Private Equity Intern, MCM Capital"),
    ("Location", "Cleveland, OH | Hamburg, DE"),
    None,
    ("Languages.Programming", "Python, SQL"),
    ("Languages.Tools", "pandas, scikit-learn, Postgres, Power BI"),
    ("Languages.Real", "German, English, Spanish"),
    None,
    ("Focus.Finance", "Valuation, LBO, Credit Risk, Private Equity"),
    ("Focus.Data", "ML, Forecasting, LLM Agents"),
    ("Workflow", "AI-assisted coding, automated tests"),
    ("Hobbies", "Soccer, Markets"),
    None,
    ("#", "Contact"),
    ("Website", "garlenwoest.github.io"),
    ("LinkedIn", "in/garlenwoest"),
    ("GitHub", "GarlenWoest"),
    None,
    ("#", "GitHub Stats"),
    "STATS",
]

WIDTH_CH = 62          # characters per info line
FONT = 15              # px
LINE = 19              # px line height
CH = FONT * 0.602      # monospace advance (DejaVu/Menlo); Consolas is narrower
PAD = 22

THEMES = {
    "dark": dict(bg="#161b22", border="#30363d", text="#c9d1d9", art="#adbac7",
                 key="#ffa657", val="#a5d6ff", rule="#6e7681", add="#3fb950", dele="#f85149"),
    "light": dict(bg="#f6f8fa", border="#d0d7de", text="#24292f", art="#57606a",
                  key="#953800", val="#0a3069", rule="#8c959f", add="#1a7f37", dele="#cf222e"),
}


# ---- stats -----------------------------------------------------------------
def api(url, data=None):
    req = urllib.request.Request(url, data=data, headers={
        "Authorization": f"bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-card",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, (json.loads(r.read() or b"null"))


def count_repo(name, folder):
    """Commits, lines of code by language and test functions in one public repo."""
    run = lambda *a: subprocess.run(a, check=True, capture_output=True, text=True).stdout
    run("git", "clone", "-q", f"https://github.com/{name}", folder)
    # the daily commits by the card bot are not my work
    authors = run("git", "-C", folder, "log", "--format=%an").splitlines()
    commits = sum("[bot]" not in a for a in authors)
    code, tests = {}, 0
    for f in run("git", "-C", folder, "ls-files").splitlines():
        lang = CODE.get(Path(f).suffix)
        if not lang:
            continue
        text = (Path(folder) / f).read_text(errors="replace")
        code[lang] = code.get(lang, 0) + sum(1 for l in text.splitlines() if l.strip())
        tests += len(re.findall(r"^\s*(?:async )?def test_", text, re.M))
    return commits, code, tests


def fetch_stats():
    """Public repos are counted live, private ones come from assets/private.json."""
    if not TOKEN:
        return None
    _, repos = api(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner")
    repos = [r["full_name"] for r in repos if not r["fork"] and not r["private"]]
    p = json.loads((ROOT / "assets" / "private.json").read_text())
    s = dict(repos=len(repos) + p["repos"], public=len(repos), commits=p["commits"],
             code=dict(p["code"]), tests=p["tests"])
    with tempfile.TemporaryDirectory() as tmp:
        for i, name in enumerate(sorted(repos)):
            c, code, t = count_repo(name, f"{tmp}/{i}")
            s["commits"] += c
            s["tests"] += t
            for k, v in code.items():
                s["code"][k] = s["code"].get(k, 0) + v
    return s


def load_cached():
    p = ROOT / "assets" / "stats.json"
    return json.loads(p.read_text()) if p.exists() else None


# ---- svg -------------------------------------------------------------------
def dots(n):
    return " " + "." * max(n, 1) + " "


def kv_line(key, val):
    n = WIDTH_CH - 2 - len(key) - 1 - len(val) - 2
    return [(". ", "rule"), (key, "key"), (":", "text"), (dots(n), "rule"), (val, "val")]


def rule_line(title):
    if title == "garlen@woest":
        return [(title, "key"), (" " + "-" * (WIDTH_CH - len(title) - 1), "rule")]
    return [("- ", "rule"), (title, "text"), (" " + "-" * (WIDTH_CH - len(title) - 3), "rule")]


def filled(prefix, value, width):
    """prefix/value are segment lists; dots fill the gap to exactly `width` chars."""
    used = sum(len(t) for t, _ in prefix) + sum(len(t) for t, _ in value)
    return prefix + [(dots(width - used - 2), "rule")] + value


def stat_lines(s):
    left, right = 36, WIDTH_CH - 36 - 3
    sep = [(" | ", "rule")]
    key = lambda name: [(name, "key"), (":", "text")]
    total = sum(s["code"].values())
    return [
        filled([(". ", "rule")] + key("Repos"),
               [(str(s["repos"]), "val"), (" {", "text"), ("Public", "key"), (": ", "text"),
                (str(s["public"]), "val"), ("}", "text")], left)
        + sep + filled(key("Commits"), [(f"{s['commits']:,}", "val")], right),
        filled([(". ", "rule")] + key("Lines of Code"), [(f"{total:,}", "val")], left)
        + sep + filled(key("Tests"), [(f"{s['tests']:,}", "val")], right),
        filled([(". ", "rule")] + key("Counted"),
               [("no data or copies, private repos included", "val")], WIDTH_CH),
    ]


def build(theme, stats):
    t = THEMES[theme]
    art = (ROOT / "assets" / "ascii.txt").read_text().rstrip("\n").split("\n")
    if theme == "light":  # art encodes brightness for a dark background; invert for light
        ramp = ".:-=+*#%@"
        flip = {c: ramp[len(ramp) - 1 - i] for i, c in enumerate(ramp)}
        art = ["".join(flip.get(c, c) for c in l) for l in art]
    art_w = max(len(l) for l in art)

    info = []
    for row in PROFILE:
        if row is None:
            info.append([])
        elif row == "STATS":
            info += stat_lines(stats)
        elif row[0] == "#":
            info.append(rule_line(row[1]))
        else:
            info.append(kv_line(*row))
    info.append([])
    info.append([(">", "key")])

    rows = max(len(art), len(info))
    art_x = PAD
    info_x = PAD + art_w * CH + 28
    width = round(info_x + WIDTH_CH * CH + PAD)
    height = PAD * 2 + rows * LINE
    art_top = PAD + LINE + (rows - len(art)) * LINE / 2
    info_top = PAD + LINE + (rows - len(info)) * LINE / 2

    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
         f'viewBox="0 0 {width} {height}" font-size="{FONT}px" xml:space="preserve">',
         "<style>text,tspan{white-space:pre;font-family:ConsolasFallback,Consolas,'SF Mono',Menlo,"
         "'DejaVu Sans Mono','Liberation Mono',monospace}"
         f".text{{fill:{t['text']}}}.key{{fill:{t['key']}}}.val{{fill:{t['val']}}}"
         f".rule{{fill:{t['rule']}}}.add{{fill:{t['add']}}}.dele{{fill:{t['dele']}}}"
         f".art{{fill:{t['art']}}}</style>",
         f'<rect width="{width}" height="{height}" rx="14" fill="{t["bg"]}" '
         f'stroke="{t["border"]}" stroke-width="1.5"/>']

    o.append(f'<text x="{art_x:.1f}" y="{art_top:.1f}" class="art">')
    for i, l in enumerate(art):
        o.append(f'<tspan x="{art_x:.1f}" dy="{0 if i == 0 else LINE}">{escape(l) or " "}</tspan>')
    o.append("</text>")

    o.append(f'<text x="{info_x:.1f}" y="{info_top:.1f}" class="text">')
    for i, segs in enumerate(info):
        dy = 0 if i == 0 else LINE
        if not segs:
            o.append(f'<tspan x="{info_x:.1f}" dy="{dy}"> </tspan>')
            continue
        o.append(f'<tspan x="{info_x:.1f}" dy="{dy}">' +
                 "".join(f'<tspan class="{c}">{escape(s)}</tspan>' for s, c in segs) + "</tspan>")
    o.append("</text></svg>")
    return "\n".join(o)


def main():
    stats = None
    try:
        stats = fetch_stats()
    except Exception as e:
        print("stats fetch failed:", e)
    if stats:
        (ROOT / "assets" / "stats.json").write_text(json.dumps(stats, indent=2))
    else:
        stats = load_cached()
    for theme in THEMES:
        (ROOT / f"card-{theme}.svg").write_text(build(theme, stats))
    print("stats:", stats)


if __name__ == "__main__":
    main()
