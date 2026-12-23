#!/usr/bin/env python3
"""Turns a GitHub contribution graph into a looping Space Invaders SVG.

    GH_TOKEN=... python3 invaders.py <login> <out.svg>
"""
import json, os, sys, urllib.request
from datetime import date

LEVELS = ["FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
COLOURS = ["#3fb950", "#39c5cf", "#a78bfa", "#faa614"]
SPRITES = [  # busier days are rarer species
    ["..#.....#..", "...#...#...", "..#######..", ".##.###.##.", "###########", "#.#######.#", "#.#.....#.#", "...##.##..."],
    ["....###....", "..#######..", ".#########.", ".##.###.##.", ".#########.", "...#...#...", "..#.###.#..", ".#.#...#.#."],
    ["...#####...", ".#########.", "###########", "##..###..##", "###########", "...##.##...", "..##.#.##..", "##.......##"],
    ["#...###...#", "##.#####.##", "###########", "#..#####..#", "###########", ".#########.", "..#.#.#.#..", ".#..#.#..#."],
]
SHIP = [".......#.......", "......###......", "......###......", ".#############.", "###############", "###############", "###############"]
FONT = {k: v.split("/") for k, v in {
    "0": "###/#.#/#.#/#.#/###", "1": ".#./##./.#./.#./###", "2": "###/..#/###/#../###", "3": "###/..#/###/..#/###",
    "4": "#.#/#.#/###/..#/..#", "5": "###/#../###/..#/###", "6": "###/#../###/#.#/###", "7": "###/..#/..#/..#/..#",
    "8": "###/#.#/###/#.#/###", "9": "###/#.#/###/..#/###", " ": "../../../../..",
    "A": ".##./#..#/####/#..#/#..#", "B": "###./#..#/###./#..#/###.", "C": ".###/#.../#.../#.../.###", "D": "###./#..#/#..#/#..#/###.",
    "E": "####/#.../###./#.../####", "F": "####/#.../###./#.../#...", "G": ".###/#.../#.##/#..#/.###", "H": "#..#/#..#/####/#..#/#..#",
    "I": "###/.#./.#./.#./###", "J": "..##/...#/...#/#..#/.##.", "K": "#..#/#.#./##../#.#./#..#", "L": "#.../#.../#.../#.../####",
    "M": "#...#/##.##/#.#.#/#...#/#...#", "N": "#..#/##.#/#.##/#..#/#..#", "O": ".##./#..#/#..#/#..#/.##.", "P": "###./#..#/###./#.../#...",
    "Q": ".##./#..#/#..#/#.#./.#.#", "R": "###./#..#/###./#.#./#..#", "S": ".###/#.../.##./...#/###.", "T": "#####/..#../..#../..#../..#..",
    "U": "#..#/#..#/#..#/#..#/.##.", "V": "#...#/#...#/.#.#./.#.#./..#..", "W": "#...#/#...#/#.#.#/##.##/#...#",
    "X": "#...#/.#.#./..#../.#.#./#...#", "Y": "#...#/.#.#./..#../..#../..#..", "Z": "####/..#./.#../#.../####",
}.items()}

PITCH, MARGIN, TOP, SHIP_Y, H = 15, 27, 78, 236, 268
SHOT, FLIGHT, INTRO, OUTRO = .46, .34, 1.4, 4.2


def fetch(login):
    q = "query($l:String!){user(login:$l){name contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionCount contributionLevel}}}}}}"
    r = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": q, "variables": {"l": login}}).encode(),
                               {"Authorization": "Bearer " + os.environ["GH_TOKEN"], "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=30) as f:
        res = json.load(f)
    if res.get("errors") or not res["data"]["user"]:
        sys.exit(f"GitHub API: {res.get('errors') or 'no such user'}")
    u = res["data"]["user"]
    return u["name"] or login, u["contributionsCollection"]["contributionCalendar"]


def pixels(rows, x=0, y=0, s=1):
    """Bitmap -> path data, one horizontal run at a time."""
    out = []
    for r, row in enumerate(rows):
        c = 0
        while c < len(row):
            n = c
            while n < len(row) and row[n] == "#":
                n += 1
            if n > c:
                out.append(f"M{x + c * s:g} {y + r * s:g}h{(n - c) * s:g}v{s:g}h-{(n - c) * s:g}z")
            c = n + 1
    return "".join(out)


def text(msg, x, y, s, align=0):
    """align: 0 left, .5 centre, 1 right"""
    glyphs = [FONT[ch] for ch in msg.upper() if ch in FONT]
    x -= align * s * (sum(len(g[0]) + 1 for g in glyphs) - 1)
    out = []
    for g in glyphs:
        out.append(pixels(g, x, y, s))
        x += (len(g[0]) + 1) * s
    return "".join(out)


def render(name, cal):
    weeks, total = cal["weeks"], cal["totalContributions"]
    W = MARGIN * 2 + len(weeks) * PITCH
    cx = lambda w: MARGIN + w * PITCH + PITCH / 2
    cy = lambda d: TOP + d * PITCH + PITCH / 2
    foes = {w: [d for d in wk["contributionDays"] if d["contributionCount"]] for w, wk in enumerate(weeks)}
    live = [w for w in foes if foes[w]]
    order = [w for w in live if w % 2 == 0] + [w for w in reversed(live) if w % 2]  # out, then back
    fire = {w: INTRO + i * SHOT for i, w in enumerate(order)}
    clear = INTRO + len(order) * SHOT + .2
    T = clear + OUTRO
    pc = lambda t: f"{min(max(t / T * 100, 0), 100):.3f}%"
    css, body = [], []

    # invaders: pop as the shot passes, come back as the next wave
    for w in live:
        for d in foes[w]:
            lv, y = LEVELS.index(d["contributionLevel"]), cy(d["weekday"])
            t = fire[w] + FLIGHT * (SHIP_Y - y) / (SHIP_Y - TOP)
            k = f"k{w}_{d['weekday']}"
            css.append(f"@keyframes {k}{{0%,{pc(t)}{{opacity:1;fill:{COLOURS[lv]};transform:none}}{pc(t + .02)}{{opacity:1;fill:#fff;transform:scale(1.25)}}"
                       f"{pc(t + .24)},{pc(T - .7)}{{opacity:0;fill:#fff;transform:scale(1.7)}}{pc(T - .69)},100%{{opacity:1;fill:{COLOURS[lv]};transform:none}}}}")
            body.append(f'<g transform="translate({cx(w):g} {y:g})"><use href="#s{lv}" fill="{COLOURS[lv]}" style="animation-name:{k}"/></g>')

    # ship: glides from column to column, home at both ends of the loop
    home = W / 2
    path = [(0, home), (INTRO - .8, home)] + [(fire[w], cx(w)) for w in order] + [(clear + .9, home), (T, home)]
    css.append("@keyframes ship{" + "".join(f"{pc(t)}{{transform:translate({x:g}px,{SHIP_Y}px)}}" for t, x in path) + "}")

    def ship_at(t):
        for (a, xa), (b, xb) in zip(path, path[1:]):
            if a <= t <= b:
                return xa + (xb - xa) * (t - a) / ((b - a) or 1)

    # one laser element, re-used for every shot
    shot = ["0%{opacity:0;transform:translate(0,0)}"]
    for w in order:
        a, x = fire[w], cx(w)
        shot.append(f"{pc(a - .01)}{{opacity:0;transform:translate({x:g}px,{SHIP_Y - 10}px)}}{pc(a)}{{opacity:1;transform:translate({x:g}px,{SHIP_Y - 10}px)}}"
                    f"{pc(a + FLIGHT)}{{opacity:1;transform:translate({x:g}px,{TOP - 6}px)}}{pc(a + FLIGHT + .01)}{{opacity:0;transform:translate({x:g}px,{TOP - 6}px)}}")
    css.append("@keyframes shot{" + "".join(shot) + "100%{opacity:0}}")

    # return fire, only from living invaders and only where the ship will not be
    t, i = INTRO + 1.5, 0
    while t < clear - 3:
        land = t + 1.5
        near = [w for w in live if fire[w] > t + .4 and all(abs(ship_at(min(land + o, T)) - cx(w)) > 26 for o in (-.3, -.15, 0, .15))]
        if near:
            w = min(near, key=lambda w: abs(cx(w) - ship_at(land)))
            y0 = cy(max(d["weekday"] for d in foes[w])) + 6
            css.append(f"@keyframes b{i}{{0%,{pc(t)}{{opacity:0;transform:translate({cx(w):g}px,{y0:g}px)}}{pc(t + .01)}{{opacity:1;transform:translate({cx(w):g}px,{y0:g}px)}}"
                       f"{pc(land)}{{opacity:1;transform:translate({cx(w):g}px,{H - 22}px)}}{pc(land + .01)},100%{{opacity:0;transform:translate({cx(w):g}px,{H - 22}px)}}}}")
            body.append(f'<path class="hide" d="M-1 0h2v3h2v3h-2v3h-2v-3h-2v-3h2z" fill="#f85149" style="animation-name:b{i}"/>')
            i += 1
        t += 2.3

    # score: real contributions, added a week at a time
    score, marks = 0, [(0, 0)]
    for w in order:
        score += sum(d["contributionCount"] for d in foes[w])
        marks.append((fire[w] + FLIGHT, score))
    digits = len(str(total))
    for n, (a, s) in enumerate(marks):
        last = n == len(marks) - 1
        b = T if last else marks[n + 1][0]
        first = "0%" if n == 0 else f"0%,{pc(a - .005)}{{opacity:0}}{pc(a)}"
        css.append(f"@keyframes n{n}{{{first}{{opacity:1}}{pc(b - .005)}{{opacity:1}}" + ("" if last else f"{pc(b)},100%{{opacity:0}}") + "}")
        body.append(f'<path class="{"" if last else "hide"}" fill="#e6edf3" d="{text(str(s).zfill(digits), MARGIN + 78, 22, 3)}" style="animation-name:n{n}"/>')

    css.append(f"@keyframes end{{0%,{pc(clear + .3)}{{opacity:0}}{pc(clear + .31)},{pc(T - .9)}{{opacity:1}}{pc(T - .89)},100%{{opacity:0}}}}")
    grid = "".join(f"M{cx(w) - 1:g} {cy(d['weekday']) - 1:g}h2v2h-2z" for w, wk in enumerate(weeks) for d in wk["contributionDays"])
    months, seen = "", -9
    for w, wk in enumerate(weeks):
        first = [d for d in wk["contributionDays"] if d["date"].endswith("-01")]
        if first and w - seen > 2:
            months += text(date.fromisoformat(first[0]["date"]).strftime("%b"), cx(w) - 5, TOP - 18, 1.5)
            seen = w
    defs = "".join(f'<path id="s{i}" d="{pixels(s, -5.5, -4)}"/>' for i, s in enumerate(SPRITES))
    mid = TOP + 3.5 * PITCH
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" shape-rendering="crispEdges">
<title>{name}'s GitHub contributions as Space Invaders: {total} in the last year</title>
<style>
use,path[style],.ship,.shot,.end{{animation:{T:.2f}s linear infinite both}}
.fleet{{animation:hop 1.2s steps(1) infinite}}
.ship{{animation-name:ship}}.shot{{animation-name:shot}}.end{{animation-name:end}}
.hide,.shot,.end{{opacity:0}}
@keyframes hop{{0%{{transform:none}}50%{{transform:translateX(2px)}}}}
{"".join(css)}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<defs>{defs}</defs>
<rect width="{W}" height="{H}" rx="10" fill="#0d1117" shape-rendering="auto"/>
<path fill="#8b949e" d="{text("score", MARGIN, 22, 3)}"/>
<path fill="#e6edf3" d="{text(name, W - MARGIN, 22, 3, 1)}"/>
<path fill="#6e7681" d="{months}"/>
<path fill="#30363d" d="{grid}"/>
<path fill="#3fb950" d="M{MARGIN} {H - 18}H{W - MARGIN}v2H{MARGIN}z"/>
<g class="fleet">
{chr(10).join(b for b in body if b.startswith("<g"))}
</g>
{chr(10).join(b for b in body if not b.startswith("<g"))}
<path class="shot" d="M-1 0h2v10h-2z" fill="#fff"/>
<g class="ship" transform="translate({home:g} {SHIP_Y})"><path fill="#e6edf3" d="{pixels(SHIP, -15, -4, 2)}"/></g>
<g class="end"><path fill="#faa614" d="{text("wave cleared", W / 2, mid - 24, 6, .5)}"/><path fill="#e6edf3" d="{text(f"{total} contributions in a year", W / 2, mid + 22, 3, .5)}"/></g>
</svg>
'''


if __name__ == "__main__":
    login, out = sys.argv[1:]
    svg = render(*fetch(login))
    with open(out, "w") as f:
        f.write(svg)
