"""Reproduce the two data figures and transcript. Run python -m tools.render."""
from html import escape
import json
from pathlib import Path

from reflex_decisions.demo import demo

ROOT = Path(__file__).resolve().parents[1]
MINT, WHITE, GREY, AMBER = "#52e4c4", "#e7f2ff", "#adc2d8", "#ffc27d"


def svg(title, height, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" viewBox="0 0 1000 {height}" role="img">
<title>{title}</title>
<rect width="1000" height="{height}" rx="16" fill="#0c1724"/>
<g font-family="DejaVu Sans Mono,Consolas,monospace" font-size="19" xml:space="preserve">
{chr(10).join(body)}
</g>
</svg>
'''


def label(x, y, value, color=WHITE):
    return f'<text x="{x}" y="{y}" fill="{color}">{escape(value)}</text>'


def terminal(transcript):
    body = [label(42, 44, "$ python -m reflex_decisions demo --plain", GREY)]
    for i, line in enumerate(transcript.splitlines()):
        line = line.rstrip()
        color = WHITE
        if "disputed" in line:
            color = AMBER
        elif i == 0 or "resumed" in line or "calls saved" in line:
            color = MINT
        elif line.startswith("      ") or line.startswith("  --") or i == 2:
            color = GREY
        body.append(label(20, 91 + i * 27, line, color))
    return svg("Support routing demo, synthetic decisions", 600, body)


def chart(report):
    results = report["workflows"]
    n = results["agent"]["summary"]["total"]
    body = [label(40, 45, f"NET CALL REDUCTION    /    {n:,} synthetic decisions", MINT),
            label(40, 81, "Each calibration and audit costs one simulated call.", GREY)]
    rows = [("cache", "Exact cache"), ("cache_unique", "Skip repeats"), ("r2", "Frozen R2"),
            ("r3", "Frozen R3"), ("v1_off", "V1 audits off"), ("v1", "V1 audited")]
    for i, (system, title) in enumerate(rows):
        value = results[system]["summary"]["net"]
        y = 124 + i * 41
        color = MINT if system == "v1" else "#819eba"
        body.append(label(40, y + 3, title))
        for w, fill in [(586, "#213345"), (round(586 * value / .5, 2), color)]:
            body.append(f'<rect x="248" y="{y - 12}" width="{w}" height="16" rx="4" fill="{fill}"/>')
        body.append(label(870, y + 3, f"{value:.2%}", color))
    body.extend([label(248, 372, "0%", GREY), label(800, 372, "50%", GREY)])
    return svg("Net simulated reductions relative to always-agent", 402, body)


def artifacts():
    transcript = demo() + "\n"
    report = json.loads((ROOT / "reports/V1.json").read_text())
    return {"reports/demo.txt": transcript, "assets/demo.svg": terminal(transcript),
            "assets/savings.svg": chart(report)}


if __name__ == "__main__":
    for path, content in artifacts().items():
        (ROOT / path).write_text(content, encoding="utf-8")
