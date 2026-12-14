"""Small inline-SVG charts for static HTML reports (no plotting library).

Colours are CSS variables defined by the report, so light and dark themes
swap in one place. Every mark carries a <title> tooltip.
"""

import math
from html import escape


def _scale(lo, hi, a, b):
    span = (hi - lo) or 1.0
    return lambda v: a + (v - lo) / span * (b - a)


def _nice_ticks(lo, hi, count=5):
    span = hi - lo or 1.0
    raw = span / count
    magnitude = 10 ** math.floor(math.log10(raw))
    step = min(
        (m * magnitude for m in (1, 2, 2.5, 5, 10)),
        key=lambda s: abs(span / s - count),
    )
    first = (lo // step) * step
    ticks, value = [], first
    while value <= hi + step * 1e-9:
        if value >= lo - step * 1e-9:
            ticks.append(round(value, 10))
        value += step
    return ticks


def line_chart(series, labels, y_format, width=720, height=300, title=""):
    """Lines sharing x positions. ``series`` is [(name, css_var, values)]."""
    left, right, top, bottom = 56, 170, 16, 32
    values = [v for _, _, vals in series for v in vals if v is not None]
    lo, hi = min(values), max(values)
    pad = (hi - lo) * 0.06 or 1.0
    lo, hi = lo - pad, hi + pad
    x = _scale(0, max(len(labels) - 1, 1), left, width - right)
    y = _scale(lo, hi, height - bottom, top)
    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">'
    ]
    for t in _nice_ticks(lo, hi):
        parts.append(
            f'<line x1="{left}" x2="{width - right}" y1="{y(t):.1f}" y2="{y(t):.1f}" '
            f'class="grid"/><text x="{left - 8}" y="{y(t) + 4:.1f}" class="tick" '
            f'text-anchor="end">{escape(y_format(t))}</text>'
        )
    step = max(1, len(labels) // 6)
    for i in range(0, len(labels), step):
        parts.append(
            f'<text x="{x(i):.1f}" y="{height - 10}" class="tick" '
            f'text-anchor="middle">{escape(labels[i])}</text>'
        )
    ends = []
    for name, color, vals in series:
        points = " ".join(
            f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(vals) if v is not None
        )
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="var({color})" '
            'stroke-width="2" stroke-linejoin="round"/>'
        )
        for i, v in enumerate(vals):
            if v is not None:
                parts.append(
                    f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="6" class="hit">'
                    f"<title>{escape(name)}, {escape(labels[i])}: "
                    f"{escape(y_format(v))}</title></circle>"
                )
        last = [v for v in vals if v is not None][-1]
        ends.append([y(last), name, color, last])
    ends.sort()
    for n in range(1, len(ends)):  # keep end labels at least 16px apart
        ends[n][0] = max(ends[n][0], ends[n - 1][0] + 16)
    for pos, name, color, last in ends:
        parts.append(
            f'<circle cx="{width - right + 10}" cy="{pos - 4:.1f}" r="4" '
            f'fill="var({color})"/><text x="{width - right + 18}" y="{pos:.1f}" '
            f'class="label">{escape(name)} {escape(y_format(last))}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def bar_chart(
    labels, values, y_format, color="--series-1", width=720, height=260, title=""
):
    """Vertical bars from a zero baseline; negative bars hang below it."""
    left, right, top, bottom = 56, 16, 16, 32
    lo, hi = min(0.0, *values), max(0.0, *values)
    pad = (hi - lo) * 0.08 or 1.0
    lo, hi = lo - (pad if lo < 0 else 0), hi + pad
    y = _scale(lo, hi, height - bottom, top)
    slot = (width - left - right) / len(values)
    bar = max(2.0, slot - 2)
    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">'
    ]
    for t in _nice_ticks(lo, hi):
        parts.append(
            f'<line x1="{left}" x2="{width - right}" y1="{y(t):.1f}" y2="{y(t):.1f}" '
            f'class="grid"/><text x="{left - 8}" y="{y(t) + 4:.1f}" class="tick" '
            f'text-anchor="end">{escape(y_format(t))}</text>'
        )
    step = max(1, len(labels) // 8)
    for i, (label, v) in enumerate(zip(labels, values, strict=True)):
        x0 = left + i * slot + 1
        top_y, base = (y(v), y(0)) if v >= 0 else (y(0), y(v))
        parts.append(
            f'<rect x="{x0:.1f}" y="{top_y:.1f}" width="{bar:.1f}" '
            f'height="{max(base - top_y, 0.5):.1f}" rx="{min(4, bar / 2):.1f}" '
            f'fill="var({color})"><title>{escape(label)}: {escape(y_format(v))}'
            "</title></rect>"
        )
        if i % step == 0:
            parts.append(
                f'<text x="{x0 + bar / 2:.1f}" y="{height - 10}" class="tick" '
                f'text-anchor="middle">{escape(label)}</text>'
            )
    parts.append(
        f'<line x1="{left}" x2="{width - right}" y1="{y(0):.1f}" y2="{y(0):.1f}" '
        'class="axis"/></svg>'
    )
    return "".join(parts)
