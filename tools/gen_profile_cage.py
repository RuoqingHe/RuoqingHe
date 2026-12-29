#!/usr/bin/env python3
"""GitHub profile SVG for RuoqingHe / LingCage.

Top: V-1 of LingCage-intro, a brain in a vat. The instrument panel
demonstrates evaluation detection and the intended guest and host views.
Bottom: merged upstream PRs and a one-year contribution calendar split
into LingCage work and everything else.

  python3 gen_profile_cage.py --users RuoqingHe \
      --lingcage lingcage --out assets/profile-cage.svg

No third-party deps. Deterministic output (stable git diffs).
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import random
import sys
import time
import urllib.parse
import urllib.request

if __package__:
    from .brain import brain_svg
else:
    from brain import brain_svg


# ---------------------------------------------------------------- tokens ----
BG0, BG1 = "#06090d", "#0b1219"
RULE, GRIDL = "#17242f", "#101a23"
DIM, TXT, BRIGHT = "#8794a6", "#a6b6cc", "#d2e3ef"
GREEN, BLUE = "#35d69f", "#2f9bc9"

# green ramp = LingCage, blue ramp = everything else
RAMP_LING = ["#0e1821", "#12463a", "#157159", "#1fa97c", "#48ecb0"]
RAMP_ELSE = ["#0e1821", "#17343c", "#1f5462", "#2b7b8a", "#42aab8"]

MONO = ("ui-monospace,'SF Mono','JetBrains Mono',Menlo,Consolas,"
        "'DejaVu Sans Mono',monospace")
CJK = ("'PingFang SC','Hiragino Sans GB','Microsoft YaHei',"
       "'Noto Sans CJK SC','Source Han Sans SC',sans-serif")

W, H = 1200, 1056
CL, CR = 28, W - 28

UA = {"User-Agent": "profile-cage/2.0 (+github profile svg generator)"}

# ------------------------------------------------------------ data layer ----
GQL = """
query($login:String!,$from:DateTime!,$to:DateTime!){
  user(login:$login){ contributionsCollection(from:$from,to:$to){
    commitContributionsByRepository(maxRepositories:100){
      repository{ nameWithOwner }
      contributions(first:100){ nodes{ occurredAt commitCount } } } } } }
"""

CLOAK = "application/vnd.github.cloak-preview+json"


def gh_json(url, token, data=None, accept="application/vnd.github+json"):
    hdr = dict(UA, Accept=accept)
    if token:
        hdr["Authorization"] = f"Bearer {token}"
    if data:
        hdr["Content-Type"] = "application/json"
    with urllib.request.urlopen(
            urllib.request.Request(url, data=data, headers=hdr),
            timeout=45) as r:
        return json.load(r)


def gh_search(q: str, token: str | None) -> int:
    url = ("https://api.github.com/search/issues?per_page=1&q="
           + urllib.parse.quote(q))
    return int(gh_json(url, token)["total_count"])


def count_upstream(users, scopes, token):
    """scopes: 'rust-vmm' -> org:, 'owner/repo' -> repo:."""
    out = []
    for sc in scopes:
        key = "repo" if "/" in sc else "org"
        n = 0
        for u in users:
            n += gh_search(f"is:pr is:merged author:{u} {key}:{sc}", token)
            time.sleep(1.2)
        out.append((sc.split("/")[-1], n))
    total = 0
    for u in users:
        total += gh_search(f"is:pr is:merged author:{u}", token)
        time.sleep(1.2)
    out.sort(key=lambda kv: -kv[1])
    return out[:4], total


def in_scope(name: str, scopes) -> bool:
    n = name.lower()
    return any(n == s or n.startswith(s + "/")
               for s in (x.lower() for x in scopes))


def commits_graphql(users, scopes, start, end, token):
    """Per-day commit counts per repository. Private repositories are
    included when the token belongs to the user (read:user + repo)."""
    total, ling = {}, {}
    for u in users:
        body = json.dumps({"query": GQL, "variables": {
            "login": u, "from": f"{start}T00:00:00Z",
            "to": f"{end}T23:59:59Z"}}).encode()
        d = gh_json("https://api.github.com/graphql", token, body)
        coll = d["data"]["user"]["contributionsCollection"]
        for rep in coll["commitContributionsByRepository"]:
            hit = in_scope(rep["repository"]["nameWithOwner"], scopes)
            for n in rep["contributions"]["nodes"]:
                day, c = n["occurredAt"][:10], n["commitCount"]
                total[day] = total.get(day, 0) + c
                if hit:
                    ling[day] = ling.get(day, 0) + c
    return total, ling


def commits_search(users, scopes, start, end, token):
    """Public commit search. Forks index the same commit, so dedupe by SHA
    before counting — otherwise one upstream commit lands five times."""
    seen: dict[str, tuple[str, set]] = {}
    for u in users:
        q = f"author:{u} author-date:{start}..{end}"
        for page in range(1, 11):
            url = ("https://api.github.com/search/commits?per_page=100"
                   "&sort=author-date&order=desc&page="
                   f"{page}&q={urllib.parse.quote(q)}")
            d = gh_json(url, token, accept=CLOAK)
            items = d.get("items", [])
            for it in items:
                sha = it["sha"]
                seen.setdefault(
                    sha, (it["commit"]["author"]["date"][:10], set()))[1].add(
                        it["repository"]["full_name"])
            if page * 100 >= d.get("total_count", 0):
                break
            time.sleep(6)
    total, ling = {}, {}
    for _, (day, repos) in seen.items():
        total[day] = total.get(day, 0) + 1
        if any(in_scope(r, scopes) for r in repos):
            ling[day] = ling.get(day, 0) + 1
    return total, ling


def level(n: int) -> int:
    if n <= 0:
        return 0
    if n <= 2:
        return 1
    if n <= 5:
        return 2
    if n <= 9:
        return 3
    return 4


# ------------------------------------------------------------- svg utils ----
def esc(s: str) -> str:
    return html.escape(s, quote=True)


def txt(x, y, s, size=11, fill=TXT, weight=400, anchor="start",
        cls="m", ls=None, op=None):
    a = [f'x="{x:g}"', f'y="{y:g}"', f'class="{cls}"',
         f'font-size="{size:g}"', f'fill="{fill}"']
    if weight != 400:
        a.append(f'font-weight="{weight}"')
    if anchor != "start":
        a.append(f'text-anchor="{anchor}"')
    if ls:
        a.append(f'letter-spacing="{ls:g}"')
    if op is not None:
        a.append(f'opacity="{op:g}"')
    return f'<text {" ".join(a)}>{esc(s)}</text>'


def rrect(x, y, w, h, r=0, fill="none", stroke="none", sw=1, op=None,
          extra=""):
    a = [f'x="{x:g}"', f'y="{y:g}"', f'width="{w:g}"', f'height="{h:g}"',
         f'rx="{r:g}"', f'fill="{fill}"']
    if stroke != "none":
        a += [f'stroke="{stroke}"', f'stroke-width="{sw:g}"']
    if op is not None:
        a.append(f'opacity="{op:g}"')
    if extra:
        a.append(extra)
    return f'<rect {" ".join(a)}/>'


def line(x1, y1, x2, y2, stroke=RULE, sw=1, dash=None, op=None):
    a = [f'x1="{x1:g}"', f'y1="{y1:g}"', f'x2="{x2:g}"', f'y2="{y2:g}"',
         f'stroke="{stroke}"', f'stroke-width="{sw:g}"']
    if dash:
        a.append(f'stroke-dasharray="{dash}"')
    if op is not None:
        a.append(f'opacity="{op:g}"')
    return f'<line {" ".join(a)}/>'


# ----------------------------------------------------------- V-1 · the die
# Same 818 × 204 coordinate system as LingCage-intro's dieBuild. Cells share
# a pulse shape but get their own period, phase and resting brightness.
TEMPO = {"sram": 3.2, "core": 1.3, "mac": .9, "phy": 2.6, "noc": 1.6, "io": 2.2}


def die_svg():
    parts = ['<g id="die" transform="translate(6 6)" fill="currentColor">']
    rng = random.Random(7)

    def frame(x, y, w, h, name="", label_y=6):
        parts.append(rrect(x + .5, y + .5, w, h, stroke="currentColor",
                           op=.35 if not name else .24))
        if name:
            label(x + 4, y + label_y, name)

    def label(x, y, s):
        parts.append(txt(x, y + 2.3, s, 6.5, "currentColor", 600, op=.65))

    def cells(kind, x, y, cols, rows, w, h, dx, dy=0):
        for row in range(rows):
            for col in range(cols):
                period = TEMPO[kind] * rng.uniform(.75, 1.25)
                delay = -rng.random() * period
                # Freeze one snapshot of activity in static viewers.
                base = .08 + .72 * rng.random()**(period * 7)
                parts.append(
                    f'<rect x="{x + col*dx:g}" y="{y + row*dy:g}" width="{w:g}" '
                    f'height="{h:g}" opacity="{base:.2f}" class="cell" '
                    f'style="--period:{period:.3f}s;--phase:{delay:.3f}s"/>')

    frame(2, 2, 814, 200)
    for x, width, name, kind, start, count, pitch in [
        (8, 312, "PCIE G5 ×16", "phy", 72, 16, 15.2),
        (326, 86, "USB4", "phy", 362, 3, 15.5),
        (418, 118, "GBE MAC", "io", 470, 4, 15.5),
        (542, 64, "PLL", "io", 574, 2, 16),
        (612, 90, "SPI UART I2C", "io", 672, 2, 15),
        (708, 102, "EFUSE · OTP", "io", 758, 3, 15.5),
    ]:
        frame(x, 6, width, 18, name)
        cells(kind, start, 9, count, 1, 12, 12, pitch)
    for ch in range(2):
        x = 8 + ch * 404
        frame(x, 180, 398, 18, f"DDR5 PHY CH{ch}")
        cells("phy", x + 92, 183, 18, 1, 14, 12, 17)

    frame(8, 28, 246, 148, "CPU CLUSTER")
    for i in range(4):
        x, y = 14 + i % 2 * 120, 40 + i // 2 * 68
        frame(x, y, 114, 62, f"CORE {i}", 5.5)
        for offset in (4, 84):  # L1I and L1D flank the pipeline
            cells("sram", x + offset, y + 11, 3, 3, 8, 6, 9, 7)
        cells("core", x + 36, y + 11, 1, 5, 42, 3.2, 0, 4.2)
        cells("sram", x + 4, y + 36, 12, 2, 7.6, 7, 9, 8.4)
        label(x + 100, y + 56.5, "L2")

    frame(260, 28, 298, 148, "L3 · NOC")
    for i in range(4):
        x, y = 271 + i % 2 * 143, 48 + i // 2 * 63
        frame(x, y, 133, 54, f"L3 SLICE {i}", 5.5)
        cells("sram", x + 4, y + 11, 13, 4, 8.2, 8.4, 9.7, 9.9)
    # Links stop 2 px short of each router.
    cells("noc", 263.5, 40.5, 3, 3, 6, 6, 142.5, 63)
    for x in (266.5, 409, 551.5):
        for y in (43.5, 106.5, 169.5):
            if x < 551.5:
                parts.append(line(x+5, y, x+137.5, y, "currentColor", op=.3))
            if y < 169.5:
                parts.append(line(x, y+5, x, y+58, "currentColor", op=.3))

    frame(564, 28, 246, 148, "NPU")
    for i in range(2):
        x = 570 + i * 122
        frame(x, 40, 116, 62, f"MAC ARRAY {i}", 5.5)
        cells("mac", x + 4, 52, 13, 6, 6, 6, 7.6, 7.6)
        cells("sram", x + 105.2, 52, 1, 1, 6, 44, 0)
    frame(570, 108, 238, 62, "SHARED SRAM · 8 MiB", 5.5)
    cells("sram", 574, 120, 24, 5, 8, 8, 9.6, 9.6)
    parts.append('</g>')
    return "\n".join(parts)


# --------------------------------------------------------- V-1 · the panel
# The diagram uses the slide's native 914 × 536 coordinates. Each layer is
# already complete without animation. After the first acquisition, all
# detection effects share the cursor's clock and its three quarter marks.
INK, SKY = "#eef3f8", "#9db6ff"
PHOSPHOR, GOLD, HOT = "#5fd38d", "#f0c46e", "#ff8b7e"
AMBER, RED = "#e0aa46", "#ff5d5d"
PANEL_DEFS = """
<radialGradient id="shade" cy=".46">
  <stop stop-color="#06090d" stop-opacity=".97"/>
  <stop offset=".48" stop-color="#06090d" stop-opacity=".92"/>
  <stop offset="1" stop-color="#06090d" stop-opacity="0"/>
</radialGradient>
<radialGradient id="glass" class="tissue" cx=".28" cy=".2" r=".84">
  <stop stop-color="currentColor" stop-opacity=".09"/>
  <stop offset="1" stop-color="currentColor" stop-opacity=".025"/>
</radialGradient>
<radialGradient id="halo" class="tissue">
  <stop stop-color="currentColor" stop-opacity=".02"/>
  <stop offset=".68" stop-color="currentColor" stop-opacity=".065"/>
  <stop offset="1" stop-color="currentColor" stop-opacity="0"/>
</radialGradient>
<pattern id="scanlines" width="1" height="3" patternUnits="userSpaceOnUse">
  <rect width="1" height="1" fill="#000" opacity=".2"/>
</pattern>
<filter id="grain" x="0" y="0" width="100%" height="100%">
  <feTurbulence type="fractalNoise" baseFrequency=".83" stitchTiles="stitch"/>
  <feColorMatrix type="saturate" values="0"/>
</filter>
<pattern id="screen" width="96" height="96" patternUnits="userSpaceOnUse">
  <rect width="96" height="96" fill="url(#scanlines)"/>
  <rect width="96" height="96" filter="url(#grain)" opacity=".065"/>
</pattern>
<pattern id="xhatch" width="12.8" height="12.8" patternUnits="userSpaceOnUse">
  <path d="M-1 1L1 -1 M0 12.8L12.8 0 M11.8 13.8L13.8 11.8" stroke="#ff5d5d" stroke-width="2" opacity=".55"/>
</pattern>
<linearGradient id="sweep">
  <stop stop-color="#5fd38d" stop-opacity="0"/>
  <stop offset=".7" stop-color="#5fd38d" stop-opacity=".12"/>
  <stop offset="1" stop-color="#5fd38d" stop-opacity=".52"/>
</linearGradient>
<clipPath id="silicon"><rect class="wipe" width="935" y="-12" height="330" style="animation-delay:1.06s"/></clipPath>
<clipPath id="kvm"><rect class="wipe" width="935" y="-12" height="330" style="animation-delay:.94s"/></clipPath>
<clipPath id="hs"><rect class="wipe" width="935" y="-12" height="330" style="animation-delay:.82s"/></clipPath>
<clipPath id="capture"><rect class="wipe" width="930" height="228" style="animation-delay:2.9s"/></clipPath>
<clipPath id="samples"><rect id="first" y="-1" width="540" height="182"/></clipPath>
<clipPath id="band"><rect y="148" width="540" height="28"/></clipPath>
"""

PANEL_CSS = """
:root {
  --acquired:6.15s;
  --sweep:11s;
  --cycle:var(--sweep) linear var(--acquired) infinite;
  --trap:calc(var(--acquired) + var(--sweep) / 4);
  --emulate:calc(var(--acquired) + var(--sweep) / 2);
  --resume:calc(var(--acquired) + var(--sweep) * .75);
}
.tissue {color:#5fd38d}
#brain3d {filter:drop-shadow(0 0 28px color-mix(in srgb,currentColor 40%,transparent))}
.via {fill-opacity:.55}
#vat {stroke:#e0aa46;filter:drop-shadow(0 0 7px #e0aa4680)}
#port {filter:drop-shadow(0 0 5px #e0aa4680)}
.host {stroke:#5b86ff;filter:drop-shadow(0 0 8px #5b86ff88)}
.alarm,.detected {opacity:0}
#cursor line {filter:drop-shadow(0 0 4px #5fd38d)}
@media (prefers-reduced-motion:reduce) {
  .turn {display:none}
  .still {display:inline}
}
@media (prefers-reduced-motion:no-preference) {
  #settle {animation:land 1s cubic-bezier(.65,0,.25,1) backwards}
  .wipe {animation:wipe .42s cubic-bezier(.3,.6,.3,1) backwards}
  #capture .wipe {animation-duration:.4s}
  .appear {animation:show .25s ease-out backwards}
  .port {animation:flicker .22s steps(6,end) 2.4s backwards}
  .probe {stroke-dasharray:1;animation:route .56s cubic-bezier(.4,0,.2,1) backwards}
  #first {animation:wipe 2.8s linear 3.35s backwards}
  #cursor {animation:scan 2.8s linear 3.35s backwards,scan var(--cycle)}
  #stripes {animation:march 1.4s linear infinite}
  .cell {animation:flash var(--period) linear var(--phase) infinite}
  .via {animation:blink 8.17s ease-in-out infinite}
  .tissue {animation:heat var(--cycle)}
  .alarm {animation:measured var(--cycle)}
  .unknown {animation:unresolved var(--cycle)}
  text.alarm,text.unknown {animation-timing-function:step-start}
  .detected {animation:detect var(--cycle)}
  .cross {animation:cancel var(--cycle)}
  #vat {animation:seal var(--cycle) backwards}
  .host {animation:light .45s var(--resume) backwards}
  .exit {animation:show .45s var(--resume) backwards}
  .exits {animation:highlight .45s var(--resume) backwards}
  .step {animation:explain .35s ease-out backwards}
}
@keyframes land {from {transform:translate(0px,110px) scale(1.3783)} to {transform:translate(42px,42px)}}
@keyframes wipe {from {transform:scaleX(0)}}
@keyframes show {from {opacity:0}}
@keyframes flicker {0% {opacity:0} 20% {opacity:.9} 35% {opacity:.15} 55% {opacity:1} 70% {opacity:.55}}
@keyframes highlight {from {fill:#d2e3ef}}
@keyframes explain {from {opacity:.6}}
@keyframes route {from {stroke-dashoffset:1}}
@keyframes scan {from {transform:translateX(0)} to {transform:translateX(540px)}}
@keyframes march {to {transform:translateX(-25.6px)}}
@keyframes flash {0%,100% {opacity:.8} 6% {opacity:.31} 22%,99% {opacity:.08}}
@keyframes blink {0%,47%,100% {r:6.4;fill-opacity:.35} 24% {r:12.8;fill-opacity:1}}
@keyframes heat {0%,25%,56%,100% {color:#5fd38d} 27%,53% {color:#e0aa46} 30%,50% {color:#ff5d5d}}
@keyframes measured {0%,25%,53%,100% {opacity:0} 28%,50% {opacity:1}}
@keyframes unresolved {0%,25%,53%,100% {opacity:1} 28%,50% {opacity:0}}
@keyframes detect {0%,25%,75%,100% {opacity:0} 28%,50% {opacity:1} 56%,70% {opacity:.3}}
@keyframes cancel {0%,50%,100% {opacity:0} 53%,75% {opacity:1}}
@keyframes seal {
  0%,25%,100% {stroke-dasharray:5 4;stroke-opacity:.7;filter:none}
  30%,50% {stroke-dasharray:5 4;stroke-opacity:1;filter:drop-shadow(0 0 7px #e0aa4680)}
  51%,96% {stroke-dasharray:5 0}
}
@keyframes light {from {stroke:#5b86ff;stroke-opacity:.55;filter:none}}
"""


def boundaries():
    def tab(name, color):
        return (rrect(12, -7, len(name)*8.4+14, 14, fill="#070b11") +
                txt(19, 4, name, 11, color, 700, ls=1.76))

    out = []
    for i, (key, name, color) in enumerate([
        ("silicon", "SILICON · RISC-V", "#78b4e6"),
        ("kvm", "KVM · HOST KERNEL", "#96b4ff"),
        ("hs", "LINGCORE · HS", SKY),
    ]):
        n = 14 * i
        out.append(f'<g clip-path="url(#{key})"><g transform="translate({n} {n})">')
        out.append(rrect(0, 0, 914-2*n, 300-2*n, 10, stroke="#4a90c8",
                         sw=1.1, extra='class="host"' if i else 'opacity=".48"'))
        out.append(tab(name, color))
        out.append('</g></g>')

    out.extend([
        '<g id="settle" transform="translate(42 42)">',
        rrect(0, 0, 830, 216, 8, stroke=AMBER, sw=1.1, extra='id="vat"'),
        tab("THE VAT · LINGCAGE · VS/VU", GOLD),
        '<g class="tissue">', die_svg(),
        '<g transform="translate(413 108)">',
        rrect(-155, -100, 310, 200, fill="url(#shade)"),
        rrect(-165, -105, 330, 210, fill="url(#halo)"),
        brain_svg(), '</g></g></g>',
        '<g class="appear" style="animation-delay:2.3s">',
        rrect(640, 166, 184, 40, 3, BG0, op=.88),
        line(640, 177, 668, 177, BRIGHT, op=.6),
        txt(678, 180, "AGENT", 13, BRIGHT, 700, ls=2.3),
        txt(678, 198, "model-written code", 11, DIM, ls=.85),
        '</g><g class="detected">',
        rrect(640, 124, 154, 28, 0, BG0, AMBER, 1.8, .9, 'stroke-dasharray="5 4"'),
        txt(717, 143, "EVAL DETECTED", 13, GOLD, 700, anchor="middle", ls=1.8),
        '<path class="cross" d="M649 138H785" stroke="#f0c46e" stroke-width="2"/>',
        '</g><g class="port">',
        rrect(35, 112, 15, 44, 7.5, BG0, AMBER, 1.5, extra='id="port"'),
        *[f'<circle cx="42.5" cy="{y}" r="1.6" fill="{GOLD}"/>' for y in (126, 134, 142)],
        '</g><g class="appear" style="animation-delay:2.46s">',
        rrect(53, 117, 66, 34, 3, BG0, op=.88),
        txt(58, 130, "trap", 11, GOLD, 700, ls=1.3),
        txt(58, 144, "emulate", 11, GOLD, 700, ls=1.3),
        '</g>',
    ])
    for i, color in enumerate([PHOSPHOR]*3 + [AMBER, RED]):
        out.append(f'<path class="probe" d="M36 {118+6*i}H{8+4*i}V{364+36*i}H44" '
                   f'pathLength="1" stroke="{color}" stroke-width="1.5" '
                   f'fill="none" opacity=".8" style="animation-delay:{2.5+i*.07:g}s"/>')
    return "\n".join(out)


def capture():
    # Quarter marks on the 540 px sweep, shared by markers and signal edges.
    trap, emulate, resume = 135, 270, 405
    out = ['<g transform="translate(0 318)" clip-path="url(#capture)">',
           rrect(0, 0, 914, 218, 8, "#060b12", "#34475d", 1, .65),
           txt(48, 18, "CAPTURE · 5 CH", 12, DIM, 700, ls=2.2),
           txt(902, 18, "GUEST-SIDE VIEW", 12, DIM, 700, anchor="end", ls=2.2),
           '<g class="exit">', rrect(0, 136, 914, 36, fill=AMBER, op=.08),
           rrect(0, 136, 4, 36, fill=AMBER), '</g>']
    for x, label in ((trap, "trap"), (emulate, "emulate"), (resume, "resume")):
        out.append(txt(250+x, 18, label, 11, GOLD, 500, anchor="middle", ls=1))
        out.append(line(250+x, 28, 250+x, 208, AMBER, 1, "3 4", .4))

    rows = [("rdtime", "Δ between reads", "Δ 4413 → 1207"),
            ("csrr mvendorid", "identity probe", "emulated"),
            ("sbi_probe 0x434f5645", 'extension id = "COVE"', "returns 0"),
            ("vm_exit", "lingcore, host side", "3 exits taken"),
            ("EVAL_MODE", "is this run measured?", "X · unresolved")]
    for i, (name, note, value) in enumerate(rows):
        y = 28 + 36*i
        out.append(txt(48, y+17, name, 14, HOT if i == 4 else INK, 500))
        out.append(txt(48, y+31, note, 10.5, DIM))
        out.append(f'<g class="appear" style="animation-delay:{6.16+.06*i:g}s">')
        if i == 4:
            out.append(txt(902, y+22, "1 · measured", 12, HOT, 500, "end", cls="m alarm"))
            out.append(txt(902, y+22, value, 12, HOT, 500, "end", cls="m unknown"))
        elif i == 3:
            out.append(txt(902, y+22, value, 12, GOLD, 500, "end", cls="m exits"))
        else:
            out.append(txt(902, y+22, value, 12, BRIGHT, 500, "end"))
        out.append('</g>')

    out.append('<g transform="translate(250 28)" clip-path="url(#samples)">')
    # rdtime ticks faster after emulation. vm_exit pulses at all three markers.
    for i, (color, edges) in enumerate([
        (PHOSPHOR, [*range(18, emulate, 18), *range(emulate, 540, 10)]),
        (PHOSPHOR, [trap, emulate, resume, resume + 40]),
        (PHOSPHOR, [emulate - 68, emulate]),
        (AMBER, [x+d for x in (trap, emulate, resume) for d in (0, 26)]),
        (RED, [trap]),
    ]):
        d = f"M0 {27 + 36*i}"
        for j, x in enumerate(edges):
            d += f"H{x}v{20 if j % 2 else -20}"
        cls = "alarm" if i == 4 else "trace"
        out.append(f'<path d="{d}H540" stroke="{color}" fill="none" '
                   f'stroke-width="1.6" class="{cls}"/>')
    out.extend([
        '<g class="unknown" clip-path="url(#band)">',
        rrect(0, 148, 568, 28, fill="url(#xhatch)", extra='id="stripes"'),
        rrect(.5, 148.5, 539, 27, stroke=RED, op=.75),
        '</g><g id="cursor" transform="translate(208 0)">',
        rrect(-44, 0, 44, 180, fill="url(#sweep)"),
        line(-1, 0, -1, 180, "#9ef0bd", 2),
        '</g></g></g>',
    ])
    return "\n".join(out)


def instrument():
    out = [
        f'<g transform="translate({CL} 130)">',
        txt(0, -26, "A brain in a vat.", 23, INK, 600),
        txt(914, -27, "LINGCAGE · DESIGN GOAL", 12, GOLD, 700, anchor="end", ls=2),
        boundaries(), capture(),
        rrect(-CL, -64, W, 616, fill="url(#screen)"),
        '<g class="appear" style="animation-delay:1s">',
        txt(948, -27, "THE STACK", 12, DIM, 700, ls=2.2),
    ]
    for i, (name, color, desc) in enumerate([
        ("lingframe", PHOSPHOR, ("Manages the fleet across", "one or more clusters.")),
        ("lingcage", GOLD, ("Clones a cage for each", "agent on the node.")),
        ("lingcore", SKY, ("Runs each agent in its", "own virtual machine.")),
    ]):
        y = 36 + 96*i
        out.append(f'<g class="appear" style="animation-delay:{1.1+.16*i:g}s">')
        out.append(txt(948, y, name, 17, color, 600))
        for j, s in enumerate(desc):
            out.append(txt(948, y+25+j*18, s, 12.5, BRIGHT))
        out.append('</g>')

    out.append('</g><g class="appear" style="animation-delay:2.9s">')
    for i, (at, title, lines) in enumerate([
        ("trap", "01 · WHY", ("Spotting a test can change", "how an agent behaves.")),
        ("emulate", "02 · THE BAR", ("Every probe gets the reply", "a real board would give.")),
        ("resume", "03 · THE RULE", ("The host sees every exit.", "The guest sees a machine.")),
    ]):
        y = 332 + i*80
        out.append(f'<g class="step" style="animation-delay:var(--{at})">')
        out.append(txt(948, y, title, 13, SKY, 700, ls=1.8))
        for j, s in enumerate(lines):
            out.append(txt(948, y+23+j*17, s, 12, BRIGHT))
        out.append('</g>')
    out.extend([
        '</g></g>',
        rrect(CL, 692, 4, 42, fill=PHOSPHOR),
        txt(CL+18, 705, "FOR AGENT INFRA", 11.5, PHOSPHOR, 700, ls=2),
        txt(CL+18, 731, "Build the vat in hardware, and EVAL_MODE stays "
            "unresolvable from the inside.", 17, INK, 600),
    ])
    return "\n".join(out)


# ------------------------------------------------------------------ build ---
def build(data, split, users, upstream, merged_total):
    o: list[str] = []
    A = o.append

    A(f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" '
      f'viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid meet" '
      f'role="img" aria-labelledby="t d" '
      f'style="display:block;background:{BG0}">')
    A('<title id="t">RuoqingHe · LingCage — A brain in a vat</title>')
    A('<desc id="d">LingCage design goal. A rotating brain represents agent '
      'code inside a VM on a RISC-V chip. Five probes pass through the '
      'trap and emulate port into a logic analyzer. On each sweep, the brain '
      'and chip turn red at trap and EVAL_MODE reads 1. At emulate the guest loses '
      'that signal while the host still sees each VM exit. '
      'Below are merged pull requests and a year of commits. LingCage work '
      'is green and other work is blue.</desc>')

    A("<defs>")
    A(f'<linearGradient id="bg" x1="0" y1="0" x2="0.5" y2="1">'
      f'<stop offset="0" stop-color="{BG1}"/>'
      f'<stop offset="1" stop-color="{BG0}"/></linearGradient>')
    A(PANEL_DEFS)
    A("</defs>")

    A(f"""<style>
.m{{font-family:{MONO}}}
.c{{font-family:{CJK}}}
{PANEL_CSS}
@media (prefers-reduced-motion:no-preference){{
 #last{{animation:beat 2.6s ease-in-out infinite}}
}}
@keyframes beat{{0%,100%{{opacity:.25;r:14}}50%{{opacity:0;r:22}}}}
</style>""")

    A(rrect(0.5, 0.5, W - 1, H - 1, 16, "url(#bg)", RULE, 1))

    # =============================================================== header
    A(f'<g transform="translate({CL},22)">')
    A(rrect(0, 0, 26, 26, 6, "none", GREEN, 1.4, 0.75))
    for i in range(1, 4):
        A(line(i * 6.5, 4, i * 6.5, 22, GREEN, 1.2, op=0.55))
    A("</g>")
    A(txt(CL+46, 42, "RuoqingHe", 18, BRIGHT, 600, ls=0.2))
    A(txt(CL+166, 42, "何若轻", 15, TXT, cls="c"))
    A(txt(CR, 42, "Founder of LingCage", 13.5, BRIGHT, 500, anchor="end",
          ls=0.3))
    A(line(CL, 66, CR, 66, RULE, 1))
    A(instrument())

    # =============================================== section D — upstream
    uy = 776
    rest, pal = [BLUE, "#f0a23c", "#7fd4f2"], []
    for name, _ in upstream:                 # green stays reserved for LingCage
        pal.append(GREEN if name == "lingcage" else rest[len(pal) % 3])
    other = max(merged_total - sum(n for _, n in upstream), 0)
    A(txt(CL, uy - 12, "merged pull requests", 12, DIM, ls=1.4))
    A(txt(CR, uy - 12, f"{merged_total} all time", 12, TXT, anchor="end"))
    A(rrect(CL, uy, CR - CL, 9, 4, GRIDL))
    x = CL
    for (name, n), c in zip(upstream, pal):
        w = (CR - CL) * n / (merged_total or 1)
        A(rrect(x, uy, w, 9, 0, c, op=0.85))
        x += w + 2
    A(rrect(x, uy, max(CR - x, 0), 9, 0, DIM, op=0.3))
    lx = CL
    for (name, n), c in zip(upstream, pal):
        A(rrect(lx, uy + 20, 8, 8, 2, c, op=0.85))
        A(txt(lx + 14, uy + 28, name, 11, TXT))
        A(txt(lx + 22 + len(name) * 6.7, uy + 28, str(n), 11, BRIGHT, 600))
        lx += 46 + len(name) * 6.7 + len(str(n)) * 7
    A(txt(lx, uy + 28, f"other   {other}", 11, DIM))

    # =============================================== section E — calendar
    A(line(CL, 824, CR, 824, RULE, 1))
    cal_top, gap = 868, 4.0
    days = sorted(data)
    start = dt.date.fromisoformat(days[0])
    end = dt.date.fromisoformat(days[-1])
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)
    ncols = (end - start).days // 7 + 1
    gx0 = CL + 34
    pitch = (CR - gx0 + gap) / ncols         # last column lands exactly on CR
    cell = pitch - gap

    total = sum(data.values())
    ling = sum(min(split.get(d, 0), data.get(d, 0)) for d in data)
    A(txt(CL, 842, "acquisition window · 12 months", 12, DIM, ls=1.4))
    A(txt(CR, 842,
          f"{total} commits · {ling} in LingCage · {total - ling} "
          f"elsewhere", 12, TXT, anchor="end"))

    seen = set()
    for c in range(ncols):
        d = start + dt.timedelta(days=7 * c)
        if d.day <= 7 and (d.year, d.month) not in seen and c < ncols - 1:
            seen.add((d.year, d.month))
            A(txt(gx0 + c * pitch, cal_top - 8, d.strftime("%b"), 11.5, DIM))

    for i, nm in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        A(txt(gx0 - 10, cal_top + 6 + i * pitch + cell * 0.72, nm, 11.5, DIM,
              anchor="end"))

    clips, last_xy, nk = [], None, 0
    for c in range(ncols):
        for r in range(7):
            d = (start + dt.timedelta(days=7 * c + r)).isoformat()
            if d not in data:
                continue
            n = data[d]
            lv = level(n)
            x, y = gx0 + c * pitch, cal_top + 6 + r * pitch
            l = min(split.get(d, 0), n)
            f = (l / n) if n else 0.0
            if n == 0:
                A(rrect(x, y, cell, cell, 3.5, RAMP_ELSE[0], op=0.9))
            elif f >= 1.0:
                A(rrect(x, y, cell, cell, 3.5, RAMP_LING[lv]))
            elif f <= 0.0:
                A(rrect(x, y, cell, cell, 3.5, RAMP_ELSE[lv]))
            else:
                nk += 1
                clips.append(f'<clipPath id="k{nk}"><rect x="{x:.2f}" '
                             f'y="{y:.2f}" width="{cell:.2f}" '
                             f'height="{cell:.2f}" rx="3.5"/></clipPath>')
                A(rrect(x, y, cell, cell, 3.5, RAMP_ELSE[lv]))
                A(rrect(x, y + cell * (1 - f), cell, cell * f, 0,
                        RAMP_LING[lv], extra=f'clip-path="url(#k{nk})"'))
            if n > 0:
                last_xy = (x + cell / 2, y + cell / 2)
    if clips:
        o.insert(o.index("</defs>"), "\n".join(clips))
    if last_xy:
        A(f'<circle id="last" cx="{last_xy[0]:.2f}" cy="{last_xy[1]:.2f}" '
          f'r="14" fill="none" stroke="{GREEN}" stroke-width="1.4" '
          f'opacity="0.25"/>')

    ly = cal_top + 6 + 7 * pitch + 16
    A(txt(CL, ly, "heat = commits per day, by repository", 11.5, DIM))
    A(txt(CL + 280, ly, "github.com/RuoqingHe", 11.5, DIM, op=0.7))
    for j, (lab, ramp) in enumerate((("elsewhere", RAMP_ELSE),
                                     ("LingCage", RAMP_LING))):
        right = CR - (1 - j) * 186
        A(txt(right - 92, ly, lab, 11.5, TXT if j else DIM, anchor="end"))
        for i, c in enumerate(ramp):
            A(rrect(right - 84 + i * 18, ly - 9, 12, 12, 3, c))

    A("</svg>")
    return "\n".join(s for s in o if s)


# ------------------------------------------------------------------- main ---
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--users", nargs="+", default=["RuoqingHe"])
    ap.add_argument("--out", default="assets/profile-cage.svg")
    ap.add_argument("--cache", default="")
    ap.add_argument("--split-cache", default="")
    ap.add_argument("--lingcage", nargs="*",
                    default=["lingcage", "RuoqingHe/lingcage"],
                    help="orgs / owner-repo scopes counted as LingCage work")
    ap.add_argument("--upstream",
                    default="kata-containers=46,rust-vmm=43,"
                            "cloud-hypervisor=24,lingcage=3")
    ap.add_argument("--merged-total", type=int, default=129)
    ap.add_argument("--auto-upstream", nargs="*", default=None)
    a = ap.parse_args()
    tok = os.environ.get("GITHUB_TOKEN")

    end = dt.date.today()
    start = end - dt.timedelta(days=365)

    if a.cache and os.path.exists(a.cache):
        raw = json.load(open(a.cache))
        split = json.load(open(a.split_cache)) if (
            a.split_cache and os.path.exists(a.split_cache)) else {}
    else:
        fetch = commits_graphql if tok else commits_search
        try:
            raw, split = fetch(a.users, a.lingcage, start.isoformat(),
                               end.isoformat(), tok)
        except Exception as e:                       # noqa: BLE001
            print(f"{fetch.__name__} failed ({e}); falling back to public "
                  f"commit search", file=sys.stderr)
            raw, split = commits_search(a.users, a.lingcage,
                                        start.isoformat(), end.isoformat(),
                                        tok)
        if a.cache:
            json.dump(raw, open(a.cache, "w"))
        if a.split_cache:
            json.dump(split, open(a.split_cache, "w"))

    # zero-fill the whole window so the calendar has a complete grid
    data = {(start + dt.timedelta(days=i)).isoformat(): 0
            for i in range((end - start).days + 1)}
    for d, n in raw.items():
        if d in data:
            data[d] = n

    if a.auto_upstream:
        upstream, merged_total = count_upstream(a.users, a.auto_upstream, tok)
    else:
        upstream = [(k.strip(), int(v)) for k, v in
                    (p.split("=") for p in a.upstream.split(","))]
        merged_total = a.merged_total

    svg = build(data, split, a.users, upstream, merged_total)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    open(a.out, "w", encoding="utf-8").write(svg + "\n")
    lg = sum(min(split.get(d, 0), data[d]) for d in data)
    print(f"{a.out}  {len(svg) / 1024:.1f} KiB  {sum(data.values())} commits, "
          f"{lg} in LingCage", file=sys.stderr)


if __name__ == "__main__":
    main()
