#!/usr/bin/env python3
"""
Render the profile README's cards as animated SVGs into cards/.

Matched to AviVashishta29's "Three Worlds" timing, layout geometry, and
paper-and-ink aesthetic (#f3f3f1 paper, #111111 ink), adapted to your
avatar-derived pink palette (#e54b84, #5b7cfa, #fdca54).

Supports STATIC=1 to render the final resting frame for previews/screenshots.
"""

from __future__ import annotations

import base64
import datetime
import json
import os
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "contributions.json"
PORTRAIT_PATH = ROOT / "data" / "portrait.txt"
FONTS_DIR = ROOT / "fonts"
CARDS_DIR = ROOT / "cards"

STATIC = os.environ.get("STATIC", "0").strip() == "1"

# ---- Paper, ink & brand tokens ----------------------------------------------
PAPER = "#f3f3f1"
PAPER_DEEP = "#e5e5e0"
INK = "#111111"
INK_SOFT = "#3a3a3c"
MUTED = "#6e6e73"
RULE = "#dcdcd7"

PINK = "#e54b84"
SKY_BLUE = "#5b7cfa"
STAR_GOLD = "#fdca54"

# Brand ramp for the contribution heatmap (paper-grey -> avatar rose-pink)
PINK_RAMP = [PAPER_DEEP, "#fddfe9", "#fcb9d8", "#f47fa7", PINK]

W = 880        # full card width, GitHub's README column at 100%
GAP = 12       # gap between cards, baked into the SVGs
BOTTOM = 12    # bottom padding per row, matching GAP

SERIF = "'Instrument Serif', Georgia, serif"
SANS = "Geist, system-ui, -apple-system, sans-serif"
MONO = "'Geist Mono', ui-monospace, SFMono-Regular, Menlo, monospace"

FONT_FILES = {
    "serif": ("Instrument Serif", "normal", 400, "instrument-serif-regular.woff"),
    "serif-i": ("Instrument Serif", "italic", 400, "instrument-serif-italic.woff"),
    "sans": ("Geist", "normal", 400, "geist-400.woff"),
    "sans-b": ("Geist", "normal", 600, "geist-600.woff"),
    "mono": ("Geist Mono", "normal", 400, "geistmono-400.woff"),
}

BASE_CSS = """
@keyframes rise{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes pop{0%{opacity:0;transform:scale(.3)}70%{opacity:1;transform:scale(1.15)}100%{opacity:1;transform:none}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}
@keyframes nudge{0%,100%{transform:none}50%{transform:translateX(4px)}}
@keyframes nudgeup{0%,100%{transform:none}50%{transform:translate(3px,-3px)}}
.r{opacity:0;animation:rise .8s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box}
.f{opacity:0;animation:fade .9s ease-out both}
.g{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:grow .8s cubic-bezier(.2,.7,.2,1) both}
.p{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .4s ease-out both}
.live{animation:pulse 1.6s ease-in-out infinite}
.n{transform-box:fill-box;animation:nudge 1.8s ease-in-out infinite}
.nu{transform-box:fill-box;animation:nudgeup 1.8s ease-in-out infinite}
@keyframes tilein{0%{opacity:0;transform:translateY(90px) scale(.6) rotate(-9deg)}55%{opacity:1;transform:translateY(-10px) scale(1.05) rotate(2deg)}75%{transform:translateY(3px) scale(.98) rotate(-.8deg)}90%{transform:translateY(-1px) scale(1.01) rotate(.2deg)}100%{opacity:1;transform:none}}
@keyframes slidein{from{opacity:0;transform:translateX(-26px)}to{opacity:1;transform:none}}
@keyframes arrowin{0%{opacity:0;transform:translateX(-30px)}60%{opacity:1;transform:translateX(6px)}100%{opacity:1;transform:none}}
@keyframes roll{from{transform:translateY(60px)}to{transform:none}}
@keyframes sheen{0%{transform:translateX(-260px) skewX(-20deg)}22%,100%{transform:translateX(420px) skewX(-20deg)}}
@keyframes ring{0%{opacity:.7;transform:scale(.2)}100%{opacity:0;transform:scale(2.4)}}
.ti{opacity:0;transform-box:fill-box;transform-origin:50% 60%;animation:tilein 1.1s cubic-bezier(.2,.8,.2,1) both}
.sl{opacity:0;transform-box:fill-box;animation:slidein .6s cubic-bezier(.2,.7,.2,1) both}
.ai{opacity:0;transform-box:fill-box;animation:arrowin .7s cubic-bezier(.2,.7,.2,1) both}
.ro{transform-box:fill-box;animation:roll .8s cubic-bezier(.15,.8,.2,1) both}
.sh{animation:sheen 5s ease-in-out infinite}
.rg{opacity:0;transform-box:fill-box;transform-origin:center;animation:ring 1s ease-out both}
@media (prefers-reduced-motion: reduce){
  .r,.f,.g,.p,.live,.n,.nu,.ti,.sl,.ai,.ro,.rg{animation:none!important;opacity:1!important;transform:none!important}
  .sh,.rg,.cu-step{display:none!important}
  .cu-final{opacity:1!important}
}
"""


def font_face(keys: list[str]) -> str:
    out = []
    for k in keys:
        fam, style, weight, fn = FONT_FILES[k]
        b64 = base64.b64encode((FONTS_DIR / fn).read_bytes()).decode("ascii")
        out.append(
            f"@font-face{{font-family:'{fam}';font-style:{style};font-weight:{weight};"
            f"src:url(data:font/woff;base64,{b64}) format('woff')}}"
        )
    return "".join(out)


def d(delay: float) -> str:
    return "" if STATIC else f'style="animation-delay:{delay:.2f}s"'


def wrap(text: str, n: int) -> list[str]:
    lines: list[str] = []
    line = ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > n:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line] if line else lines


def text_lines(x: float, y: float, lines: list[str], lh: float, attrs: str) -> str:
    return "".join(
        f'<text x="{x}" y="{y + i * lh}" {attrs}>{escape(l)}</text>' for i, l in enumerate(lines)
    )


def svg(w: float, h: float, body: str, fonts: list[str], label: str, left: float = 0, right: float = 0, bottom: float = BOTTOM) -> str:
    """Card of w x h drawn at x=left inside a transparent canvas, padded so rows tile exactly."""
    if left:
        body = f'<g transform="translate({left:.3f} 0)">{body}</g>'
    w, h = w + left + right, h + bottom
    css = font_face(fonts) + BASE_CSS
    if STATIC:
        css += ".r,.f,.g,.p,.live,.n,.nu,.ti,.sl,.ai,.ro{animation:none!important;opacity:1!important;transform:none!important}.sh,.rg,.cu-step{display:none!important}.cu-final{opacity:1!important}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}" height="{h}" viewBox="0 0 {w:.3f} {h}" '
        f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>'
        f"<style>{css}</style>{body}</svg>"
    )


def write(name: str, content: str) -> None:
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    path = CARDS_DIR / name
    path.write_text(content, encoding="utf-8")
    print(f"wrote cards/{name} ({len(content.encode('utf-8')) // 1024} KB){' [STATIC]' if STATIC else ''}")


# ---- 1 · hero ---------------------------------------------------------------
def render_hero() -> None:
    h = 420
    raw_rows = PORTRAIT_PATH.read_text(encoding="utf-8").splitlines()
    cols = max((len(r) for r in raw_rows), default=140)
    rows = [r.ljust(cols) for r in raw_rows]

    portrait = []
    for i, line in enumerate(rows):
        y = 32 + i * 11.4
        portrait.append(
            f'<text class="f" style="animation-delay:{0.25 + i * 0.018:.3f}s;animation-duration:.35s" '
            f'xml:space="preserve" x="0" y="{y:.1f}" fill="{INK}" font-size="9.4" '
            f'textLength="800" lengthAdjust="spacing">{escape(line)}</text>'
        )

    s = 0.415
    shine_def = ""
    name_fill = INK
    if not STATIC:
        name_fill = "url(#shine)"
        shine_def = f"""
<defs>
  <linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="600" y2="0" gradientTransform="translate(-600 0)">
    <stop offset="0" stop-color="{INK}"/><stop offset=".42" stop-color="{INK}"/>
    <stop offset=".5" stop-color="{PINK}"/><stop offset=".58" stop-color="{INK}"/>
    <stop offset="1" stop-color="{INK}"/>
    <animateTransform attributeName="gradientTransform" type="translate" values="-600 0;600 0;600 0"
      keyTimes="0;.45;1" dur="7s" begin="1.6s" repeatCount="indefinite"/>
  </linearGradient>
</defs>"""

    body = f"""
{shine_def}
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<g class="f" {d(0)}>
  <rect class="live" x="48" y="49" width="8" height="8" rx="2" fill="{PINK}"/>
  <text x="66" y="57" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">IIT PATNA · @ABHINAVV-13</text>
</g>
<text class="r" {d(0.15)} x="44" y="190" font-family="{SERIF}" font-size="116" letter-spacing="-2.5" fill="{INK}">Abhinav</text>
<text class="r" {d(0.30)} x="44" y="290" font-family="{SERIF}" font-style="italic" font-size="116" letter-spacing="-2.5" fill="{name_fill}">Chavan</text>
<g class="r" {d(0.55)}>
  {text_lines(48, 338, ["I build AI agents, Next.js products,", "and automated video & data pipelines."], 27, f'font-family="{SANS}" font-size="18" fill="{INK_SOFT}"')}
</g>
<g class="f" {d(0.80)}>
  <text x="48" y="396" font-family="{MONO}" font-size="13" fill="{INK}">github.com/abhinavv-13</text>
  <text class="nu" x="234" y="396" font-family="{MONO}" font-size="13" fill="{PINK}">&#8599;</text>
</g>
<g transform="translate(514 48) scale({s})" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">
  {''.join(portrait)}
</g>
"""
    write(
        "hero.svg",
        svg(W, h, body, ["serif", "serif-i", "sans", "mono"], "Abhinav Chavan (@abhinavv-13). I build AI agents, Next.js products, and automated video & data pipelines."),
    )


# ---- 2 · pink contribution graph (right under hero) -------------------------
def render_heatmap(data: dict) -> None:
    days = data.get("days", [])
    first = datetime.date.fromisoformat(days[0]["date"])
    lead = (first.weekday() + 1) % 7  # sunday = 0
    cell, step, gx, gy = 12, 15, 44, 96
    cells, months, seen = [], [], set()

    for i, day in enumerate(days):
        k = i + lead
        col, row = divmod(k, 7)
        dt = datetime.date.fromisoformat(day["date"])
        if dt.day <= 7 and (dt.year, dt.month) not in seen and row == 0:
            seen.add((dt.year, dt.month))
            months.append((col, dt.strftime("%b")))
        lvl = max(0, min(4, int(day.get("level", 0))))
        c = day.get("count", 0)
        delay = 1.0 + col * 0.03 + row * 0.02
        cells.append(
            f'<rect class="p" style="animation-delay:{delay:.2f}s" x="{gx + col * step}" y="{gy + row * step}" '
            f'width="{cell}" height="{cell}" rx="3" fill="{PINK_RAMP[lvl]}">'
            f'<title>{day["date"]}: {c} contribution{"s" if c != 1 else ""}</title></rect>'
        )

    ncols = (len(days) + lead + 6) // 7
    right = gx + ncols * step - 3
    labels = "".join(
        f'<text x="{gx + col * step}" y="{gy + 7 * step + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">{m}</text>'
        for col, m in months if col < ncols - 12
    )
    legend_x = right - len(PINK_RAMP) * 14
    legend = "".join(
        f'<rect x="{legend_x + i * 14}" y="{gy + 7 * step + 6}" width="11" height="11" rx="2.5" fill="{col_hex}"/>'
        for i, col_hex in enumerate(PINK_RAMP)
    )
    h = gy + 7 * step + 44
    total = data.get("total_contributions", 0)
    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<text class="r" {d(0.8)} x="42" y="62" font-family="{SERIF}" font-size="34" fill="{INK}">Every day, <tspan font-style="italic" fill="{PINK}">in pink</tspan></text>
<text class="f" {d(0.8)} x="{right}" y="60" text-anchor="end" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">REFRESHED DAILY</text>
{''.join(cells)}
<g class="f" {d(2.4)}>{labels}
<text x="{legend_x - 8}" y="{gy + 7 * step + 16}" text-anchor="end" font-family="{MONO}" font-size="11" fill="{MUTED}">less</text>
{legend}
<text x="{legend_x + len(PINK_RAMP) * 14 + 2}" y="{gy + 7 * step + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">more</text></g>
"""
    write(
        "heatmap.svg",
        svg(W, h, body, ["serif", "serif-i", "mono"], f"Contribution graph: {total:,} contributions in the last year"),
    )


# ---- 3 · activity (monthly bars + streak, active days & busiest day) --------
def render_activity(data: dict) -> None:
    h = 340
    monthly = data.get("months", [])[-12:]
    best = max(monthly[:-1] or monthly, key=lambda m: (m["count"], m["month"])) if monthly else {"month": "", "count": 0}
    top = max(best.get("count", 1), 1)
    x0, x1, base, maxh, gap = 40, 600, 292, 140, 10
    bw = (x1 - x0 - gap * (len(monthly) - 1)) / max(len(monthly), 1)

    bars = []
    for i, m in enumerate(monthly):
        partial = i == len(monthly) - 1
        is_best = m is best and m["count"] > 0
        cnt = m["count"]
        bh = max(4, round(cnt / top * maxh)) if cnt > 0 else 3
        x = x0 + i * (bw + gap)
        fill = PINK if is_best else ("#c9c9c4" if partial or cnt == 0 else INK)
        label = m["label"]
        bars.append(
            f'<rect class="g" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x:.1f}" y="{base - bh}" '
            f'width="{bw:.1f}" height="{bh}" rx="4" fill="{fill}"><title>{label}: {cnt:,}</title></rect>'
            f'<text class="f" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x + bw / 2:.1f}" y="{base + 22}" '
            f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{MUTED}">{label}</text>'
        )
        if is_best:
            bars.append(
                f'<text class="p" style="animation-delay:3.2s" x="{x + bw / 2:.1f}" y="{base - bh - 10}" '
                f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{PINK}">{cnt:,}</text>'
            )

    cs = data.get("current_streak", 0)
    ls = data.get("longest_streak", 0)
    streak_note = "current streak, and the longest" if cs >= ls and cs > 0 else f"current streak, longest {ls}"
    total_days = len(data.get("days", []))
    active_days = data.get("active_days", 0)
    busiest = data.get("busiest_day", {"count": 0, "label": "—"})

    stats = [
        (f'{cs} <tspan font-style="italic">days</tspan>', streak_note),
        (f'{active_days}<tspan fill="#8e8e93"> / {total_days}</tspan>', "days with a commit"),
        (f'{busiest["count"]}', f'on the busiest day ({busiest["label"]})'),
    ]
    side = []
    for i, (big, small) in enumerate(stats):
        y = 104 + i * 92
        side.append(
            f'<g class="r" {d(2.6 + i * 0.15)}>'
            f'<text x="650" y="{y}" font-family="{SERIF}" font-size="40" fill="{INK}">{big}</text>'
            f'<text x="650" y="{y + 24}" font-family="{SANS}" font-size="13" fill="{MUTED}">{small}</text></g>'
        )
        if i < 2:
            side.append(f'<rect class="f" {d(2.6)} x="650" y="{y + 44}" width="190" height="1" fill="{RULE}"/>')

    total = data.get("total_contributions", 0)
    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<text class="f" {d(1.9)} x="40" y="58" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">THE LAST 12 MONTHS ON GITHUB</text>
<text class="r" {d(2.0)} x="38" y="114" font-family="{SERIF}" font-size="52" fill="{INK}">{total:,} <tspan font-style="italic">contributions</tspan></text>
{''.join(bars)}
{''.join(side)}
"""
    write(
        "activity.svg",
        svg(W, h, body, ["serif", "serif-i", "sans", "mono"], f"{total:,} contributions in the last year, {cs}-day streak"),
    )


# ---- 4 · three world tiles (exact 880/3 - 8 = 285.333 + baked gaps) ---------
TILE_W, TILE_H = 880 / 3 - 8, 210


def count_up(num: str, word: str, x: float, y: float, attrs: str, begin: float, dur: float = 1.1, frames: int = 18) -> str:
    """Number counts up from 0 with SMIL <set> frames (works inside <img>), easing out."""
    m = re.match(r"([\d.]+)(.*)", num)
    val, suf = float(m.group(1)), m.group(2)
    dec = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
    tail = f' <tspan font-style="italic">{escape(word)}</tspan>'
    if STATIC:
        return f'<text x="{x}" y="{y}" {attrs}>{escape(num)}{tail}</text>'
    steps = []
    for i in range(frames):
        e = 1 - (1 - i / frames) ** 3
        txt = f"{val * e:.{dec}f}{suf}"
        on = begin + dur * i / frames
        off = begin + dur * (i + 1) / frames
        steps.append(
            f'<text x="{x}" y="{y}" {attrs} opacity="0">{escape(txt)}{tail}'
            f'<set attributeName="opacity" to="1" begin="{on:.3f}s"/>'
            f'<set attributeName="opacity" to="0" begin="{off:.3f}s"/></text>'
        )
    final_on = begin + dur
    return (
        f'<g class="cu-step">{"".join(steps)}</g>'
        f'<text class="cu-final" x="{x}" y="{y}" {attrs} opacity="0">{escape(num)}{tail}'
        f'<set attributeName="opacity" to="1" begin="{final_on:.3f}s"/></text>'
    )


def render_tile(filename: str, label: str, color: str, on: str, num: str, word: str, blurb: str, delay: float, pos: int) -> None:
    lines = wrap(blurb, 34)
    blurb_svg = "".join(
        f'<text class="r" {d(delay + 0.75 + i * 0.1)} x="24" y="{150 + i * 20}" font-family="{SANS}" '
        f'font-size="14" fill="{on}" opacity=".92">{escape(l)}</text>'
        for i, l in enumerate(lines)
    )
    body = f"""
<defs>
  <clipPath id="card"><rect width="{TILE_W}" height="{TILE_H}" rx="14"/></clipPath>
  <clipPath id="slot"><rect x="0" y="62" width="{TILE_W}" height="62"/></clipPath>
  <linearGradient id="gl" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>
    <stop offset=".5" stop-color="#fff" stop-opacity=".35"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
</defs>
<g class="ti" {d(delay)}>
  <g clip-path="url(#card)">
    <rect width="{TILE_W}" height="{TILE_H}" fill="{color}"/>
    <circle class="rg" {d(delay + 0.5)} cx="{TILE_W - 40}" cy="{TILE_H - 40}" r="60" fill="none" stroke="{on}" stroke-opacity=".5" stroke-width="2"/>
    <rect class="sh" style="animation-delay:{delay + 1.4:.2f}s" x="0" y="-20" width="90" height="{TILE_H + 40}" fill="url(#gl)" transform="translate(-260 0)"/>
  </g>
  <text class="sl" {d(delay + 0.35)} x="24" y="38" font-family="{MONO}" font-size="12" letter-spacing="1.2" fill="{on}">{escape(label)}</text>
  <g class="ai" {d(delay + 0.5)}><text class="n" style="animation-delay:{delay + 1.3:.2f}s" x="250" y="38" font-family="{MONO}" font-size="14" fill="{on}">&#8594;</text></g>
  <g clip-path="url(#slot)"><g class="ro" {d(delay + 0.45)}>
    {count_up(num, word, 22, 112, f'font-family="{SERIF}" font-size="44" fill="{on}"', delay + 0.45)}
  </g></g>
  {blurb_svg}
</g>
"""
    write(
        filename,
        svg(TILE_W, TILE_H, body, ["serif", "serif-i", "sans", "mono"], f"{label}: {num} {word}. {blurb}", left=4 * pos, right=8 - 4 * pos),
    )


# ---- 5 · section title & featured repo cards --------------------------------
def render_section_title(text: str, italic: str, theme: str) -> None:
    fg = "#e6edf3" if theme == "dark" else INK
    accent = "#ff6fa3" if theme == "dark" else PINK
    body = (
        f'<text class="r" {d(4.4)} x="2" y="46" font-family="{SERIF}" font-size="34" fill="{fg}">{escape(text)} '
        f'<tspan font-style="italic" fill="{accent}">{escape(italic)}</tspan></text>'
    )
    write(f"title-coding-{theme}.svg", svg(W, 64, body, ["serif", "serif-i"], f"{text} {italic}", bottom=0))


REPO_W, REPO_H = 880 / 3 - 8, 176


def render_repo_card(i: int, repo: dict, color: str) -> None:
    delay = 4.6 + i * 0.12
    name = repo["name"]
    desc = repo.get("description") or ""
    lang = repo.get("language") or "Code"
    stars = repo.get("stars", 0)
    meta = f"{lang}  ·  ★ {stars}" if stars else f"{lang}  ·  live"
    body = f"""
<rect width="{REPO_W}" height="{REPO_H}" rx="14" fill="{PAPER}"/>
<g class="r" {d(delay)}>
  <rect x="24" y="30" width="8" height="8" rx="2" fill="{color}"/>
  <text x="40" y="39" font-family="{SANS}" font-weight="600" font-size="18" fill="{INK}">{escape(name)}</text>
  {text_lines(24, 72, wrap(desc, 34)[:3], 21, f'font-family="{SANS}" font-size="14" fill="{INK_SOFT}"')}
  <text x="24" y="{REPO_H - 24}" font-family="{MONO}" font-size="12" fill="{MUTED}">{escape(meta)}</text>
</g>
"""
    slug = name.lower().replace("_", "-")
    write(
        f"repo-{slug}.svg",
        svg(REPO_W, REPO_H, body, ["sans", "sans-b", "mono"], f"{name}: {desc}", left=4 * i, right=8 - 4 * i),
    )


def main() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    CARDS_DIR.mkdir(parents=True, exist_ok=True)

    for old_p in CARDS_DIR.glob("repo-*.svg"):
        old_p.unlink()

    render_hero()
    render_heatmap(data)
    render_activity(data)

    user = data.get("user", {})
    render_tile(
        "tile-build.svg",
        "BUILD",
        PINK,
        "#ffffff",
        str(user.get("public_repos", 10)),
        "repos",
        "Maply, Hirely, Bunki, Jobsy, Seeksy, chopper, and AI tools.",
        3.1,
        0,
    )
    render_tile(
        "tile-stack.svg",
        "CRAFT",
        SKY_BLUE,
        "#ffffff",
        str(user.get("total_stars", 5)),
        "stars",
        "TypeScript, Python, Next.js, Puppeteer, SQLite WAL and SSE.",
        3.35,
        1,
    )
    render_tile(
        "tile-pulse.svg",
        "PULSE",
        STAR_GOLD,
        INK,
        str(data.get("total_contributions", 0)),
        "commits",
        f"{data.get('active_days', 0)} active days on GitHub across the last 12 months.",
        3.6,
        2,
    )

    render_section_title("What I'm", "coding", "light")
    render_section_title("What I'm", "coding", "dark")

    repo_colors = [PINK, SKY_BLUE, STAR_GOLD]
    for idx, repo in enumerate(data.get("repos", [])):
        render_repo_card(idx, repo, repo_colors[idx % len(repo_colors)])


if __name__ == "__main__":
    main()
