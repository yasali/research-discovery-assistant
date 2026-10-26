"""Generate the two proposed-architecture SVGs without third-party dependencies."""

from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent
INK = "#193149"
MUTED = "#52677b"
BLUE = "#255a8a"


class Diagram:
    def __init__(self, width, height, title, description):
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
            "PROPOSED RESEARCH FLOW  ·  Foundation services exist; research pipeline pending",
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
        1020,
        1400,
        "Discover: from sources to an inspectable report",
        "Planned data preparation feeds a frozen local corpus into a fixed request workflow. "
        "Selected source text is packed for the local model; application checks references "
        "and evidence labels before a report. Citation validity is not proof of claim support.",
    )
    d.text(60, 135, "PREPARE A CORPUS", size=16, weight=700, color=MUTED)
    d.text(560, 135, "RUN A FIXED COMPARISON", size=16, weight=700, color=MUTED)

    d.node(
        60,
        170,
        340,
        110,
        "Research sources",
        ["OpenAlex metadata / abstracts", "Permission-cleared full texts"],
    )
    d.node(
        60,
        340,
        340,
        120,
        "Python / HTTPX ingestion",
        ["Preserve IDs, licences and hashes", "Structured text; PDF fallback"],
    )
    d.node(
        60,
        520,
        340,
        120,
        "Versioned local corpus",
        ["SQLite records + source files", "Passages, locators + lexical index"],
        fill="#eef7f2",
        stroke="#8cb8a0",
    )
    d.arrow((230, 280), (230, 340))
    d.label(245, 316, "raw records / texts", anchor="start")
    d.arrow((230, 460), (230, 520))
    d.label(245, 497, "normalized evidence", anchor="start")

    d.node(560, 170, 400, 95, "Jinja2 UI + small JavaScript", ["Question, filters, corpus + mode"])
    d.node(560, 340, 400, 95, "FastAPI + Pydantic", ["Validate question, scope + corpus"])
    d.node(
        560,
        520,
        400,
        120,
        "Python fixed retrieval",
        ["Rank papers, then rank passages", "Predetermined, bounded search"],
    )
    d.node(560, 720, 400, 95, "Evidence packing", ["Selected text + IDs / source locators"])
    d.node(
        560,
        890,
        400,
        95,
        "Selected local model",
        ["Generate a structured comparison"],
        fill="#edf3fb",
        stroke="#92aecf",
    )
    d.node(
        560,
        1060,
        400,
        120,
        "Application reference checks",
        ["Corpus/version + supplied evidence", "References and evidence-level labels"],
    )
    d.node(
        560,
        1255,
        400,
        105,
        "UI + report export",
        ["Reading list, comparison + citations", "Gaps, status + provenance"],
        fill="#eef7f2",
        stroke="#8cb8a0",
    )
    d.arrow((760, 265), (760, 340))
    d.arrow((760, 435), (760, 520))
    d.label(775, 481, "validated request", anchor="start")
    d.arrow((400, 580), (560, 580))
    d.label(480, 558, "records + text")
    d.arrow((760, 640), (760, 720))
    d.label(775, 688, "bounded passages", anchor="start")
    d.arrow((760, 815), (760, 890))
    d.label(775, 860, "evidence under input limit", anchor="start")
    d.arrow((760, 985), (760, 1060))
    d.label(775, 1030, "comparison + references", anchor="start")
    d.arrow((760, 1180), (760, 1255))
    d.label(775, 1225, "checked output / failure status", anchor="start")

    d.note(
        60,
        750,
        "Source access stays distinct",
        [
            "Metadata records",
            "Abstracts",
            "Stored full text",
            "Passages actually read",
            "",
            "Only selected text reaches the model.",
        ],
    )
    d.note(
        60,
        1005,
        "Frozen evaluation mode",
        [
            "Missing text stays unavailable.",
            "No live download during evaluation.",
            "No model-memory substitute for text.",
        ],
    )
    d.note(
        60,
        1185,
        "Fixed does not mean no AI",
        [
            "The control path is predetermined.",
            "Claim support needs a separate audit.",
            "See the mode diagram for budgets",
            "and the partial-report bypass.",
        ],
    )
    d.save("discover-flow.svg")


def modes():
    d = Diagram(
        1220,
        1470,
        "Three research modes, one set of controls",
        "A validated request selects fixed Python, a LangChain agent, or a LangGraph parent "
        "with up to three LangChain workers. All share corpus, model, policy and budget. "
        "A synthesis-capacity decision bypasses the model when insufficient, producing a "
        "deterministic partial evidence report. Application reference validation leads to "
        "a report or explicit failure status.",
    )
    d.node(410, 130, 400, 100, "Validated ResearchRequest", ["Question + scope + corpus + mode"])
    d.diamond(610, 340, 180, 65, ["Selected mode?", "One route per request"])
    d.arrow((610, 230), (610, 275))
    d.arrow((430, 340), (220, 340), (220, 480))
    d.arrow((610, 405), (610, 480))
    d.arrow((790, 340), (1000, 340), (1000, 480))
    d.label(237, 450, "FIXED", anchor="start")
    d.label(627, 450, "SINGLE", anchor="start")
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
        ["Plan → one to three workers", "Validate + merge evidence packets"],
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
        "Logical stages inside the selected mode. Cancellation stops new work; "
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
