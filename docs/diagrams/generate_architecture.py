"""Generate current Discover and planned agent-mode SVGs without third-party dependencies."""

from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent
INK = "#193149"
MUTED = "#52677b"
BLUE = "#255a8a"


class Diagram:
    def __init__(self, width, height, title, description, subtitle):
        self.parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
            f'<title id="title">{escape(title)}</title>',
            f'<desc id="desc">{escape(description)}</desc>',
            '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" '
            'markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
            f'<path d="M 0 0 L 10 5 L 0 10 Z" fill="{BLUE}"/></marker></defs>',
            f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
            '<g font-family="Arial, Helvetica, sans-serif">',
        ]
        self.text(40, 48, title, size=28, weight=700)
        self.text(
            40,
            80,
            subtitle,
            size=16,
            color=MUTED,
        )

    def text(self, x, y, value, size=18, weight=400, color=INK, anchor="start"):
        self.parts.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{anchor}">{escape(value)}</text>'
        )

    def rect(self, x, y, w, h, fill="#f5f8fb", stroke="#c8d5e1", radius=10):
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
        )

    def node(self, x, y, w, h, title, lines=(), fill="#f5f8fb", stroke="#c8d5e1"):
        self.rect(x, y, w, h, fill, stroke)
        self.text(x + w / 2, y + 30, title, size=20, weight=700, anchor="middle")
        for i, line in enumerate(lines):
            self.text(x + w / 2, y + 58 + i * 25, line, anchor="middle")

    def diamond(self, cx, cy, rx, ry, lines):
        self.parts.append(
            f'<polygon points="{cx},{cy - ry} {cx + rx},{cy} {cx},{cy + ry} {cx - rx},{cy}" '
            'fill="#fff7e7" stroke="#b18a3c" stroke-width="1.5"/>'
        )
        start = cy - (len(lines) - 1) * 12 + 6
        for i, line in enumerate(lines):
            self.text(
                cx, start + i * 24, line, size=18, weight=700 if i == 0 else 400, anchor="middle"
            )

    def arrow(self, *points, head=True):
        for (x1, y1), (x2, y2) in zip(points, points[1:], strict=False):
            assert x1 == x2 or y1 == y2, f"Non-orthogonal segment: {points}"
            assert (x1, y1) != (x2, y2), f"Empty segment: {points}"
        coords = " ".join(f"{x},{y}" for x, y in points)
        marker = ' marker-end="url(#arrow)"' if head else ""
        self.parts.append(
            f'<polyline points="{coords}" fill="none" stroke="{BLUE}" '
            f'stroke-width="2.3" stroke-linejoin="miter"{marker}/>'
        )

    def label(self, x, y, value, anchor="middle"):
        self.text(x, y, value, size=15, color=BLUE, anchor=anchor)

    def note(self, x, y, title, lines):
        self.text(x, y, title, size=18, weight=700)
        for i, line in enumerate(lines):
            self.text(x, y + 28 + i * 25, line, size=17, color=MUTED)

    def save(self, filename):
        self.parts.extend(["</g>", "</svg>"])
        (OUT / filename).write_text("\n".join(self.parts) + "\n")


def discover():
    d = Diagram(
        1060,
        1700,
        "Discover: the implemented fixed workflow",
        "Explicit OpenAlex and licensed PMC BioC ingestion prepares an immutable local corpus. "
        "A validated fixed request retrieves bounded passages. Admissible synthesis packs text "
        "for the pinned Qwen3 model through Ollama; unavailable synthesis bypasses the model. "
        "Application citation checks precede publication. Cancellation excludes late findings; "
        "diagnostic traces remain available without a report. Semantic review is separate.",
        "IMPLEMENTED DISCOVER  ·  Local software verified; scientific acceptance remains open",
    )
    d.text(60, 135, "EXPLICIT PREPARATION", size=16, weight=700, color=MUTED)
    d.text(560, 135, "ONE FIXED REQUEST", size=16, weight=700, color=MUTED)
    d.node(
        60,
        170,
        340,
        110,
        "Registered public sources",
        ["OpenAlex metadata / abstracts", "Licensed PMC BioC text"],
    )
    d.node(
        60,
        340,
        340,
        120,
        "Python / HTTPX adapters",
        ["Allowlisted acquisition; safe XML", "Raw hashes, rights + parser identity"],
    )
    d.node(
        60,
        520,
        340,
        120,
        "Frozen corpus + SQLite FTS5",
        ["Versioned records and paragraphs", "Verified source bytes + index hash"],
        fill="#eef7f2",
        stroke="#8cb8a0",
    )
    d.arrow((230, 280), (230, 340))
    d.label(245, 316, "explicit collection", anchor="start")
    d.arrow((230, 460), (230, 520))
    d.label(245, 497, "freeze + build index", anchor="start")

    d.node(
        560, 170, 440, 95, "Jinja2 UI / JavaScript or CLI", ["Question, filters + frozen corpus"]
    )
    d.node(
        560,
        340,
        440,
        120,
        "FastAPI / Pydantic + host",
        ["Validate fixed request; assign root", "Capture context + durable limits"],
    )
    d.node(
        560,
        520,
        440,
        120,
        "Python fixed retrieval",
        ["Rank ≤10 papers; select ≤5", "Retrieve ≤4 passages per selection"],
    )
    d.arrow((780, 265), (780, 340))
    d.arrow((780, 460), (780, 520))
    d.arrow((400, 580), (560, 580))
    d.label(480, 558, "local text")

    d.diamond(780, 760, 200, 65, ["Synthesis admissible?", "Evidence, assets + capacity"])
    d.arrow((780, 640), (780, 695))
    d.arrow((780, 825), (780, 890))
    d.label(800, 863, "YES", anchor="start")
    d.arrow((580, 760), (430, 760), (430, 1135), (400, 1135))
    d.label(440, 742, "NO — bypass model")
    d.node(
        560,
        890,
        440,
        120,
        "Evidence packer / Qwen tokenizer",
        ["Whole selected paragraphs + schema", "Conservative complete-prompt count"],
    )
    d.node(
        560,
        1080,
        440,
        110,
        "HTTPX → local Ollama / Qwen3",
        ["Atomic reservation before dispatch", "Pinned Instruct model; structured JSON"],
        fill="#edf3fb",
        stroke="#92aecf",
    )
    d.node(
        60,
        1080,
        340,
        110,
        "Deterministic partial result",
        ["Retained evidence + explicit gaps", "No extra model call"],
        fill="#fff7e7",
        stroke="#b18a3c",
    )
    d.arrow((780, 1010), (780, 1080))
    d.label(797, 1053, "bounded text + IDs", anchor="start")
    d.node(
        560,
        1260,
        440,
        110,
        "Application evidence checks",
        ["Producing-call citation membership", "Source/version/hash + access level"],
    )
    d.arrow((780, 1190), (780, 1260))
    d.node(
        560,
        1450,
        440,
        120,
        "Journal + UI / Markdown / bundle",
        ["Report or explicit failure / partial", "Usage, checkpoints + portable context"],
        fill="#eef7f2",
        stroke="#8cb8a0",
    )
    d.arrow((780, 1370), (780, 1450))
    d.arrow((60, 1135), (30, 1135), (30, 1510), (560, 1510))
    d.label(260, 1494, "verified host evidence")
    d.note(
        60,
        850,
        "The same safe fallback handles",
        [
            "packing / model / schema failures.",
            "Invalid evidence is never published.",
            "Fatal source errors expose failure.",
        ],
    )
    d.note(
        60,
        1250,
        "Control stays with the host",
        [
            "Cancel: no late model findings.",
            "Recover: original usage + deadline.",
            "No report? Inspect safe diagnostics.",
        ],
    )
    d.text(
        60,
        1630,
        "Frozen execution never fetches missing text. "
        "Selected paragraphs reach the model, not entire papers.",
        size=17,
        color=MUTED,
    )
    d.text(
        60,
        1660,
        "Citation integrity is structural. Human relevance and claim-support review "
        "remain a separate acceptance gate.",
        size=17,
        color=MUTED,
    )
    d.save("discover-flow.svg")


def modes():
    d = Diagram(
        1220,
        1470,
        "Roadmap: fixed today; agent modes planned",
        "A validated request selects fixed Python, a LangChain agent, or a LangGraph parent "
        "with up to three LangChain workers. All share corpus, model, policy and budget. "
        "A synthesis-capacity decision bypasses the model when insufficient, producing a "
        "deterministic partial evidence report. Application reference validation leads to "
        "a report or explicit failure status. Only fixed mode currently accepts requests.",
        "CURRENT: FIXED ONLY  ·  LangChain, LangGraph and MCP routes below are planned",
    )
    d.node(
        410, 130, 400, 100, "Research request (conceptual)", ["Today: fixed; future: three modes"]
    )
    d.diamond(610, 340, 180, 65, ["Selected mode?", "One route per request"])
    d.arrow((610, 230), (610, 275))
    d.arrow((430, 340), (220, 340), (220, 480))
    d.arrow((610, 405), (610, 480))
    d.arrow((790, 340), (1000, 340), (1000, 480))
    d.label(237, 450, "FIXED · CURRENT", anchor="start")
    d.label(627, 450, "SINGLE · PLANNED", anchor="start")
    d.label(1017, 450, "COORDINATED", anchor="start")
    d.node(
        50,
        480,
        340,
        140,
        "Python fixed plan",
        ["Predetermined search + retrieve", "Pack bounded passages"],
    )
    d.node(
        440,
        480,
        340,
        140,
        "LangChain create_agent",
        ["Choose approved search/read tools", "Collect evidence; decide to finish"],
    )
    d.node(
        830,
        480,
        340,
        140,
        "LangGraph + LangChain",
        ["Plan → one to three workers", "Validate + merge evidence packets", "PLANNED"],
    )
    d.arrow((220, 620), (220, 670), (610, 670), head=False)
    d.arrow((1000, 620), (1000, 670), (610, 670), head=False)
    d.arrow((610, 620), (610, 735))
    d.label(790, 704, "selected evidence + gaps")

    d.diamond(610, 810, 190, 75, ["Enough synthesis budget?", "Per task: reserved capacity"])
    d.arrow((610, 885), (610, 940))
    d.label(630, 920, "YES", anchor="start")
    d.arrow((800, 810), (1010, 810), (1010, 940))
    d.label(905, 792, "NO — bypass model")
    d.node(
        440,
        940,
        340,
        110,
        "Selected model",
        ["Structured comparison", "Supplied text / evidence packets"],
        fill="#edf3fb",
        stroke="#92aecf",
    )
    d.node(
        840,
        940,
        340,
        110,
        "Deterministic partial report",
        ["Retain collected evidence + gaps", "No additional model call"],
        fill="#fff7e7",
        stroke="#b18a3c",
    )
    d.arrow((610, 1050), (610, 1130))
    d.arrow((1010, 1050), (1010, 1090), (610, 1090), head=False)
    d.node(
        410,
        1130,
        400,
        120,
        "Application validation",
        ["References, provenance + access labels", "Reject invalid evidence / output"],
    )
    d.arrow((610, 1250), (610, 1310))
    d.node(
        410,
        1310,
        400,
        100,
        "UI + export / run status",
        ["Findings, evidence gaps or failure"],
        fill="#eef7f2",
        stroke="#8cb8a0",
    )

    d.rect(50, 750, 330, 350, fill="#f8fafc", stroke="#e0e7ee")
    d.note(
        72,
        784,
        "Shared by all three modes",
        [
            "Same corpus, tools and model",
            "One host-owned durable ledger",
            "Reserve before every dispatch",
            "Retries + repairs count",
            "Workers divide the root budget",
            "Resume preserves spent resources",
            "",
            "MCP exposes the same services;",
            "it does not authorize actions.",
        ],
    )
    d.text(
        40,
        1445,
        "Roadmap only: non-fixed requests are rejected today. Cancellation stops new work; "
        "missing evidence and worker failures remain visible.",
        size=17,
        color=MUTED,
    )
    d.save("research-modes.svg")


if __name__ == "__main__":
    discover()
    modes()
    print(
        "Generated discover-flow.svg and research-modes.svg; all connector segments are orthogonal."
    )
