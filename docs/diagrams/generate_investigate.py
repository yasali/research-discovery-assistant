"""Current guarded single-route overview; preserve the historical diagrams unchanged."""

from generate_architecture import Diagram


def investigate():
    d = Diagram(
        1400,
        1880,
        "Current routes: fixed baseline and guarded single agent",
        "CLI or UI input is host-validated. Fixed stays default. Conditional single admission "
        "requires the scoped proof and current checks. A guarded LangChain agent uses local "
        "Ollama native decisions and frozen tools until finish. "
        "Host source checks precede reports.",
        "IMPLEMENTED SOFTWARE  ·  Fixed is default; genuine scoped activation is currently absent",
    )
    d.node(
        490,
        120,
        420,
        95,
        "CLI / Jinja2 + JavaScript UI",
        ["Question, frozen corpus and explicit mode"],
    )
    d.node(
        490,
        260,
        420,
        110,
        "FastAPI / Pydantic + host",
        ["Validate inputs; assign trusted owner", "Keep limits and permissions host-owned"],
    )
    d.arrow((700, 215), (700, 260))
    d.arrow((700, 370), (700, 410))
    d.diamond(700, 470, 170, 60, ["Selected mode?", "Fixed is the default"])
    d.arrow((530, 470), (240, 470), (240, 610))
    d.label(258, 575, "FIXED · DEFAULT", anchor="start")
    d.arrow((870, 470), (940, 470), (940, 545))
    d.label(1025, 515, "EXPLICIT SINGLE")
    d.node(
        60,
        610,
        360,
        150,
        "Python fixed workflow",
        [
            "Frozen search / bounded evidence pack",
            "Synthesis when admissible",
            "Deterministic partial fallback",
        ],
    )
    d.diamond(940, 620, 210, 75, ["Single admission valid?", "Proof + current checks"])
    d.arrow((1150, 620), (1200, 620))
    d.label(1175, 600, "NO")
    d.node(
        1200,
        560,
        170,
        150,
        "Unavailable",
        ["Single blocked", "No task created", "No dispatch"],
        fill="#fff7e7",
        stroke="#b18a3c",
    )
    d.arrow((940, 695), (940, 780))
    d.label(960, 742, "YES", anchor="start")
    d.node(
        730,
        780,
        420,
        140,
        "LangChain create_agent",
        [
            "Scoped recipe / host-owned middleware",
            "LangGraph loop; original root budget",
            "Task-only state and replay fences",
        ],
        fill="#edf3fb",
        stroke="#92aecf",
    )
    d.arrow((940, 920), (940, 1000))
    d.label(950, 965, "model permit + reservation", anchor="start")
    d.node(
        730,
        1000,
        420,
        110,
        "HTTPX → Ollama / Qwen3",
        ["Bounded native action / finish JSON", "Provider identity + raw usage checked"],
    )
    d.arrow((940, 1110), (940, 1175))
    d.label(955, 1155, "native decision", anchor="start")
    d.diamond(940, 1235, 180, 60, ["Selected action?", "Research / finish"])
    d.arrow((1120, 1235), (1265, 1235), (1265, 1340))
    d.label(1270, 1215, "RESEARCH")
    d.label(1280, 1315, "tool permit", anchor="start")
    d.node(
        1160,
        1340,
        210,
        160,
        "LangChain tools",
        ["ResearchTools", "SQLite FTS5", "Verified source IDs", "Frozen local text"],
    )
    d.arrow((1370, 1420), (1385, 1420), (1385, 850), (1150, 850))
    d.label(1265, 910, "tool observations")
    d.arrow((940, 1295), (940, 1380), (700, 1380), (700, 1445))
    d.label(955, 1345, "FINISH", anchor="start")
    d.node(
        450,
        1445,
        500,
        120,
        "Application evidence checks",
        [
            "Producing-call citations; source/version/hash",
            "Partial / failed / cancelled stays explicit",
        ],
    )
    d.arrow((60, 685), (35, 685), (35, 1505), (450, 1505))
    d.label(230, 1485, "fixed result / retained evidence")
    d.arrow((700, 1565), (700, 1660))
    d.node(
        400,
        1660,
        600,
        130,
        "SQLite journal + CAS artifacts",
        [
            "UI / CLI status, trace, report and portable bundle",
            "Recover original scope, owner, deadline + usage",
            "Structural citation checks; separate semantic review",
        ],
        fill="#eef7f2",
        stroke="#8cb8a0",
    )
    d.note(
        60,
        850,
        "Two distinct readiness checks",
        [
            "Availability reads bounded proof bytes.",
            "Admission also verifies qualifiers, assets and sources.",
            "The real activation proof is currently absent.",
        ],
    )
    d.note(
        60,
        1030,
        "Input to the model",
        [
            "Question, native definitions and supplied tool text.",
            "Scope, owner and budgets stay outside tool arguments.",
            "Source text cannot grant permissions.",
        ],
    )
    d.note(
        60,
        1210,
        "Host control at every dispatch",
        [
            "Check / reserve each model call and tool attempt.",
            "Revocation or exhausted capacity stops new work.",
            "Known and unknown usage remains charged.",
        ],
    )
    d.text(
        60,
        1840,
        "Simplified overview. Fixed details remain in discover-flow.svg. "
        "Coordinate workers and saved preferences are later scope.",
        size=17,
        color="#52677b",
    )
    d.save("investigate-scoped-flow.svg")


if __name__ == "__main__":
    investigate()
