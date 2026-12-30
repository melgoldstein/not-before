"""Draw the history twice: where the commits say they are, and where they can be at the earliest.

One small square is one commit (or a few, in a long history). Every square with a false date flies from the day that it
claims to the first day that is possible, and leaves a pale square behind. The picture is one SVG file without any
script, so it also moves inside a README. Where nothing can move, it shows the end.
"""
from __future__ import annotations

import html
from collections import Counter

from .proof import DAY, Result
from .report import day, span, text

WIDTH, LEFT, RIGHT, FLOOR, HIGH = 880, 30, 850, 300, 190
MOST_SQUARES = 700

STYLE = """
.nb{font:14px system-ui,-apple-system,"Segoe UI",sans-serif;fill:#1f2328}.nb .big{font-size:22px;font-weight:650}
.nb .small{font-size:12px;fill:#59636e}.nb .paper{fill:#fff}.nb .axis{stroke:#d1d9e0}.nb .limit{stroke:#cf222e;stroke-dasharray:4 4}
.nb .ok{fill:#2da44e}.nb .ghost{fill:#dafbe1;stroke:#aceebb;stroke-width:.6}.nb .no{fill:#8c959f}.nb .bad{fill:#cf222e;animation:fly 9s ease-in-out infinite}.nb .bads{fill:#cf222e}
.nb .one{opacity:0;animation:one 9s infinite}.nb .two{animation:two 9s infinite}
@keyframes fly{0%,22%{transform:translate(var(--x),var(--y));fill:#2da44e}48%,100%{transform:none;fill:#cf222e}}
@keyframes one{0%,24%{opacity:1}30%,100%{opacity:0}}@keyframes two{0%,40%{opacity:0}48%,100%{opacity:1}}
@media (prefers-reduced-motion:reduce){.nb .bad,.nb .one,.nb .two{animation:none}}
"""


def svg(r: Result) -> str:
    step = -(-len(r.commits) // MOST_SQUARES) or 1
    false = {c.id for c in r.false}
    shown = sorted(r.commits, key=lambda c: c.commit_time)[::step]
    end = max([r.earliest(c) for c in shown] + [c.commit_time for c in shown])
    start = min(c.commit_time for c in shown)
    long = max(end - start, DAY)
    columns = 102
    side = (RIGHT - LEFT) / columns

    def column(time: int) -> int:
        return min(columns - 1, max(0, int((time - start) / long * columns)))

    says = Counter(column(c.commit_time) for c in shown)
    can = Counter(column(r.earliest(c)) for c in shown)
    tall = min(side, HIGH / max([*says.values(), *can.values()]))
    level_says: Counter = Counter()
    level_can: Counter = Counter()
    ghosts, marks = [], []
    for c in sorted(shown, key=lambda c: c.id in false):       # those that stay lie at the bottom
        a, b = column(c.commit_time), column(r.earliest(c))
        level_says[a] += 1
        level_can[b] += 1
        x, y = LEFT + b * side, FLOOR - level_can[b] * tall
        kind = "bad" if c.id in false else "ok" if c.id in r.limits else "no"
        size = f'width="{side - 1:.1f}" height="{max(tall - 1, tall * .7):.1f}"'
        move = ""
        if kind == "bad":
            left, down = (a - b) * side, (level_can[b] - level_says[a]) * tall
            move = f' style="--x:{left:.0f}px;--y:{down:.1f}px"'
            ghosts.append(f'<rect class="ghost" x="{x + left:.1f}" y="{y + down:.1f}" {size}/>')
        marks.append(f'<rect class="{kind}" x="{x:.1f}" y="{y:.1f}" {size}{move}/>')
    first = shown[0]
    claim = f"Git says: this project began on {day(first.commit_time)}."
    if r.false:
        limit = min((r.limits[c.id].issue for c in r.false), key=lambda i: i.time)
        x = LEFT + column(limit.time) * side
        end_text = "end" if x > WIDTH / 2 else "start"
        answer = (f"Impossible: it holds files that did not exist before {day(limit.time)}." if first.id in false else      # else the start may be true
                  f"{len(r.false)} of its {len(r.commits)} commits have a date that is impossible.")
        head = (f'<text class="big one" x="{LEFT}" y="38">{claim}</text>'
                f'<text class="big two" x="{LEFT}" y="38">{answer}</text>')
        line = (f'<g class="two"><line class="limit" x1="{x:.1f}" y1="84" x2="{x:.1f}" y2="{FLOOR}"/>'
                f'<text class="small" x="{x - 6 if end_text == "end" else x + 6:.1f}" y="94" text-anchor="{end_text}">not before {day(limit.time)}: {html.escape(limit.name)} {html.escape(limit.version)}</text></g>')
        below = f"{len(r.false)} of {len(r.commits)} commits have an impossible date. Pale: the day they claim. Red: the first possible day"
    else:
        head = f'<text class="big" x="{LEFT}" y="38">{claim}</text>'
        line, below = "", "Green: the date is possible" if r.limits else "No commit holds a known file, nothing can be checked"
    if r.unknown and r.limits:
        below += ". Grey: nothing is known"
    if step > 1:
        below += f". One square is {step} commits"
    ticks = "".join(f'<text class="small" x="{LEFT + (RIGHT - LEFT) * k / 4:.0f}" y="{FLOOR + 20}" text-anchor="{["start", "middle", "middle", "middle", "end"][k]}">{day(int(start + long * k / 4))}</text>' for k in range(5))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" class="nb" viewBox="0 0 {WIDTH} 350" role="img" aria-label="{html.escape(claim)}"><style>{STYLE}</style>'
            f'<rect class="paper" width="{WIDTH}" height="350" rx="8"/>{head}<text class="small" x="{LEFT}" y="60">{below}</text>'
            f'<line class="axis" x1="{LEFT}" y1="{FLOOR + .5}" x2="{RIGHT}" y2="{FLOOR + .5}"/>{line}{"".join(ghosts + marks)}{ticks}</svg>')


def page(r: Result) -> str:
    """One HTML file with the picture, the result in words and the strongest evidence."""
    rows = []
    seen = set()
    for c in sorted(r.false or [c for c in r.commits if c.id in r.papers], key=r.lie, reverse=True):
        limit = r.limits[c.id]
        if limit.issue in seen:
            continue
        seen.add(limit.issue)
        rows.append(f"<tr><td><code>{c.id[:10]}</code></td><td>{day(c.commit_time)}</td><td>{day(limit.issue.time)}</td>"
                    f"<td>{html.escape(limit.issue.name)} {html.escape(limit.issue.version)}</td><td>{span(r.lie(c)) if r.lie(c) else 'possible'}</td></tr>")
        if len(rows) == 15:
            break
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>not-before</title>
<style>body{{margin:32px auto;max-width:900px;padding:0 16px;font:15px/1.5 system-ui,"Segoe UI",sans-serif;color:#1f2328;background:#f6f8fa}}
svg,pre,table{{width:100%;box-sizing:border-box}}pre{{white-space:pre-wrap;background:#fff;border-radius:8px;padding:16px 20px;font-size:14px}}
table{{border-collapse:collapse;background:#fff;border-radius:8px}}td,th{{text-align:left;padding:6px 14px;border-top:1px solid #eaeef2}}th{{border:0}}</style>
{svg(r)}<pre>{html.escape(text(r))}</pre>
<table><tr><th>commit</th><th>says</th><th>not before</th><th>because it holds, or follows a commit that holds</th><th>too early by</th></tr>{"".join(rows)}</table></html>"""
