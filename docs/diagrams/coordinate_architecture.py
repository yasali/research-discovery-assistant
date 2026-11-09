"""Reproduce the shared Coordinate SVG with explicit orthogonal connector geometry."""

from html import escape
from pathlib import Path

WIDTH, HEIGHT = 1400, 1290
parts = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
    f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title desc">',
    '<title id="title">Coordinate: one root and private bounded workers</title>',
    '<desc id="desc">Public execution is currently closed. After qualification, a LangGraph '
    "plan fans out to LangChain workers or reuses verified committed packets. The original "
    "SQLite budget is authoritative. Source validation precedes deterministic aggregation "
    "and deadline-checked publication. No parent model synthesis occurs.</desc>",
    '<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" '
    'orient="auto-start-reverse"><path d="M0,0 L8,4 L0,8 Z" fill="#245c53"/></marker></defs>',
    '<rect width="1400" height="1290" fill="#fbfcfa"/>',
    '<g transform="translate(140 0)" font-family="Arial,sans-serif" fill="#183d37">',
    '<text x="560" y="35" text-anchor="middle" font-size="23" font-weight="700">'
    "Coordinate: one root, private workers</text>",
    '<text x="560" y="60" text-anchor="middle" font-size="14">'
    "Implemented engine; public qualification and activation remain pending.</text>",
]


def box(x: int, y: int, width: int, height: int, title: str, lines: tuple[str, ...]) -> None:
    parts.append(
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="9" '
        'fill="white" stroke="#aac6bf" stroke-width="1.5"/>'
    )
    for index, line in enumerate((title, *lines)):
        weight = ' font-weight="700"' if index == 0 else ""
        size = 16 if index == 0 else 14
        parts.append(
            f'<text x="{x + width // 2}" y="{y + 29 + index * 22}" text-anchor="middle" '
            f'font-size="{size}"{weight}>{escape(line)}</text>'
        )


def diamond(cx: int, cy: int, title: str, detail: str) -> None:
    points = f"{cx},{cy - 60} {cx + 155},{cy} {cx},{cy + 60} {cx - 155},{cy}"
    parts.append(f'<polygon points="{points}" fill="#eaf3ee" stroke="#aac6bf" stroke-width="1.5"/>')
    parts.append(
        f'<text x="{cx}" y="{cy - 4}" text-anchor="middle" font-size="14" '
        f'font-weight="700">{escape(title)}</text>'
    )
    parts.append(
        f'<text x="{cx}" y="{cy + 17}" text-anchor="middle" font-size="13">{escape(detail)}</text>'
    )


def edge(points: tuple[tuple[int, int], ...], *, future: bool = False, both: bool = False) -> None:
    assert all(x == a or y == b for (x, y), (a, b) in zip(points, points[1:], strict=False))
    coords = " ".join(f"{x},{y}" for x, y in points)
    optional = ' stroke-dasharray="5 5"' if future else ""
    optional += ' marker-start="url(#arrow)"' if both else ""
    parts.append(
        f'<polyline points="{coords}" fill="none" stroke="#245c53" '
        f'stroke-width="1.8" marker-end="url(#arrow)"{optional}/>'
    )


def label(x: int, y: int, text: str) -> None:
    parts.append(f'<text x="{x}" y="{y}" font-size="12" fill="#42665e">{escape(text)}</text>')


box(350, 85, 420, 80, "CLI / browser · FastAPI", ("Question, frozen corpus, worker count 1–3",))
diamond(560, 235, "Public Coordinate available?", "Current answer: NO")
box(
    865,
    185,
    230,
    100,
    "Unavailable / saved reads",
    ("No public model execution", "Owned artifacts stay readable"),
)
box(
    350,
    335,
    420,
    95,
    "LangGraph · plan + Send",
    ("Distinct roles, subquestions and exclusions", "Host authority stays in runtime context"),
)
diamond(560, 520, "Committed worker packet?", "Verified slot, per worker")
box(
    350,
    640,
    420,
    105,
    "LangChain · create_agent",
    ("Private history + typed frozen tools", "Unchanged 512 / forced 2048 output"),
)
box(
    35,
    628,
    235,
    128,
    "SQLite · original root",
    ("12 tools · 10 models", "20k input · 4k output", "Original 120s deadline"),
)
box(35, 825, 235, 100, "Frozen corpus", ("Registered source IDs", "Exact stored passages"))
box(
    350,
    825,
    420,
    105,
    "Python / Pydantic · validate evidence",
    ("Assignment → wire → reservation → source", "Tampering and unsafe reuse fail closed"),
)
box(
    350,
    995,
    420,
    105,
    "Python · deterministic join",
    ("Whole validated claims and citations", "All origins, overlap and missing-role gaps"),
)
box(
    350,
    1160,
    420,
    105,
    "SQLite CAS · publish partial report",
    ("Recheck owner, cancellation and deadline", "Independent Coordinate JSON / Markdown"),
)
edge(((560, 165), (560, 175)))
edge(((715, 235), (865, 235)))
label(770, 220, "NO")
edge(((560, 295), (560, 335)), future=True)
label(575, 321, "YES · after qualification")
edge(((560, 430), (560, 460)))
edge(((560, 580), (560, 640)))
label(575, 613, "NO · bounded worker turn")
edge(((715, 520), (815, 520), (815, 875), (770, 875)))
label(832, 575, "YES")
label(832, 596, "Reuse verified packet")
label(832, 617, "Zero repeated worker IO")
edge(((270, 692), (350, 692)), both=True)
label(277, 675, "Reserve /")
label(277, 716, "reconcile")
edge(((560, 745), (560, 825)))
label(575, 788, "Public trace + source-bound result")
edge(((270, 875), (350, 875)))
label(285, 859, "Bytes")
edge(((560, 930), (560, 995)))
label(575, 970, "Validated worker evidence only")
edge(((560, 1100), (560, 1160)))
label(575, 1138, "No parent model call / new scientific claim")
parts.append("</g></svg>")
Path(__file__).with_suffix(".svg").write_text("\n".join(parts) + "\n", encoding="utf-8")
