"""Two small charts, written as SVG by hand so the repo needs no plotting library."""

from __future__ import annotations

import math

from .plan import Item, Plan

FONT = 'font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif"'
INK, MUTED, GRID = "#1f2328", "#59636e", "#d1d9e0"
BLUE, GREY, RED = "#0969da", "#8c959f", "#cf222e"


def _frame(width: int, height: int, title: str, body: list[str]) -> str:
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" role="img" aria-label="{title}">',
            f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
            f'<text x="16" y="26" {FONT} font-size="15" font-weight="600" fill="{INK}">'
            f"{title}</text>",
            *body,
            "</svg>",
            "",
        ]
    )


def _text(x, y, label, anchor="start", colour=MUTED, size=12) -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" {FONT} font-size="{size}" fill="{colour}" '
        f'text-anchor="{anchor}">{label}</text>'
    )


def _ticks(high: float, most: int = 6) -> list[float]:
    """Round tick values (1, 2 or 5 times a power of ten) from zero up to `high`."""
    size = 10 ** math.floor(math.log10(high))
    for factor in (0.1, 0.2, 0.5, 1, 2, 5, 10):
        if high / (size * factor) <= most:
            break
    step = size * factor
    return [step * k for k in range(int(high / step) + 1)]


def returns_chart(rows: list[dict], title: str) -> str:
    """Average return against next-euro return, one row per channel."""
    width, left, right, top, row = 720, 190, 24, 60, 34
    height = top + row * len(rows) + 40
    high = math.ceil(
        max(r["average"] if r.get("held") else max(r["average"], r["next"]) for r in rows) + 0.2
    )

    def x(value: float) -> float:
        return left + (width - left - right) * value / high

    body = []
    for tick in range(high + 1):
        body.append(
            f'<line x1="{x(tick):.1f}" x2="{x(tick):.1f}" y1="{top - 8}" y2="{height - 34}" '
            f'stroke="{GRID}" stroke-width="1"/>'
        )
        body.append(_text(x(tick), height - 16, f"€{tick}", "middle"))
    for i, r in enumerate(rows):
        centre = top + row * i + row / 2
        body.append(_text(left - 12, centre + 4, r["label"], "end", INK))
        if not r.get("held"):
            body.append(
                f'<line x1="{x(r["next"]):.1f}" x2="{x(r["average"]):.1f}" y1="{centre}" '
                f'y2="{centre}" stroke="{GREY}" stroke-width="1.5"/>'
            )
        body.append(
            f'<circle cx="{x(r["average"]):.1f}" cy="{centre}" r="5" fill="#ffffff" '
            f'stroke="{GREY}" stroke-width="2"/>'
        )
        if not r.get("held"):
            body.append(f'<circle cx="{x(r["next"]):.1f}" cy="{centre}" r="5" fill="{BLUE}"/>')
    body.append(
        f'<circle cx="{width - 300}" cy="22" r="5" fill="#ffffff" stroke="{GREY}" '
        f'stroke-width="2"/>'
    )
    body.append(_text(width - 290, 26, "average euro"))
    body.append(f'<circle cx="{width - 170}" cy="22" r="5" fill="{BLUE}"/>')
    body.append(_text(width - 160, 26, "next euro"))
    body.append(_text(16, 44, "Contract value attributed per euro of spend", "start", MUTED))
    return _frame(width, height, title, body)


def curve_chart(item: Item, title: str) -> str:
    """One campaign: its weeks, its fitted curve with a band, and the planned move."""
    width, height, left, right, top, bottom = 720, 320, 56, 20, 52, 44
    spends = [w[0] for w in item.weeks]
    x_high = max(spends) * 1.08
    y_high = max(max(w[1] for w in item.weeks), 7 * item.curve.leads_per_day(x_high)) * 1.1

    def x(spend: float) -> float:
        return left + (width - left - right) * spend / x_high

    def y(leads: float) -> float:
        return top + (height - top - bottom) * (1 - leads / y_high)

    body = []
    for level in _ticks(y_high):
        body.append(
            f'<line x1="{left}" x2="{width - right}" y1="{y(level):.1f}" y2="{y(level):.1f}" '
            f'stroke="{GRID}" stroke-width="1"/>'
        )
        body.append(_text(left - 8, y(level) + 4, f"{level:.0f}", "end"))
    for spend in _ticks(x_high)[1:]:
        body.append(_text(x(spend), height - 22, f"€{spend:.0f}", "middle"))
    body.append(_text(width - right, height - 6, "spend a day", "end"))
    body.append(_text(16, 44, "Leads a week", "start", MUTED))
    grid = [x_high * k / 60 for k in range(3, 61)]
    upper, lower = [], []
    for spend in grid:
        values = sorted(7 * a * spend**b for a, b, _ in item.draws)
        lower.append((spend, values[len(values) // 10]))
        upper.append((spend, values[len(values) * 9 // 10]))
    band = " ".join(f"{x(s):.1f},{y(v):.1f}" for s, v in upper + lower[::-1])
    body.append(f'<polygon points="{band}" fill="{BLUE}" fill-opacity="0.12"/>')
    for spend, leads, *_ in item.weeks:
        body.append(
            f'<circle cx="{x(spend):.1f}" cy="{y(leads):.1f}" r="2.5" fill="{GREY}" '
            f'fill-opacity="0.7"/>'
        )
    line = " ".join(f"{x(s):.1f},{y(7 * item.curve.leads_per_day(s)):.1f}" for s in grid)
    body.append(f'<polyline points="{line}" fill="none" stroke="{BLUE}" stroke-width="2"/>')
    lower_first = item.planned < item.current
    for spend, label, colour, anchor in (
        (item.current, "now", INK, "start" if lower_first else "end"),
        (item.planned, "planned", RED, "end" if lower_first else "start"),
    ):
        body.append(
            f'<line x1="{x(spend):.1f}" x2="{x(spend):.1f}" y1="{top}" y2="{height - bottom}" '
            f'stroke="{colour}" stroke-width="1" stroke-dasharray="4 3"/>'
        )
        body.append(
            _text(x(spend) + (-5 if anchor == "end" else 5), top + 12, label, anchor, colour)
        )
    return _frame(width, height, title, body)


def write(plan: Plan, channel_rows: list[dict], example: Item, out_dir) -> None:
    (out_dir / "average_vs_next_euro.svg").write_text(
        returns_chart(channel_rows, "The average euro and the next euro, by channel"),
        encoding="utf-8",
    )
    (out_dir / "response_curve.svg").write_text(
        curve_chart(example, f"Leads against spend: {example.key}"), encoding="utf-8"
    )
