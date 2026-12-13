"""Generate the README graphics from version, benchmark and demo records."""
from html import escape
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
W = 1080
MINT = "#9AF0D1"
AMBER = "#FFD28C"
INK = "#EAF7FA"
MUTED = "#A6BCC5"

STYLE = """
  text { font-family: system-ui, 'Segoe UI', sans-serif; fill: #EAF7FA }
  .mono { font-family: ui-monospace, 'DejaVu Sans Mono', monospace; letter-spacing: 1.1px }
  .muted { fill: #A6BCC5 }
  .mint { fill: #9AF0D1 }
  .amber { fill: #FFD28C }
  .signal { stroke-dasharray: 17 300; animation: travel 9s linear infinite }
  .signal.delay { animation-delay: -4s }
  @keyframes travel { to { stroke-dashoffset: -634 } }
  @media (prefers-reduced-motion: reduce) { .signal { animation: none; opacity: 0 } }
"""


def svg(title, description, height, content, *, animated=False):
    style = STYLE if animated else STYLE.split("  .signal", 1)[0]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" viewBox="0 0 {W} {height}" role="img" aria-labelledby="title description">
<title id="title">{escape(title)}</title>
<desc id="description">{escape(description)}</desc>
<style>{style}</style>
<defs>
  <linearGradient id="surface" x2="1" y2="1" gradientUnits="objectBoundingBox">
    <stop stop-color="#111F2A"/><stop offset="1" stop-color="#09151C"/>
  </linearGradient>
  <radialGradient id="bloom">
    <stop stop-color="#275E55" stop-opacity=".58"/><stop offset="1" stop-color="#0B1720" stop-opacity="0"/>
  </radialGradient>
  <pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">
    <path d="M24 0H0V24" fill="none" stroke="#264651" stroke-opacity=".45"/>
  </pattern>
  <clipPath id="frame"><rect x="1" y="1" width="{W-2}" height="{height-2}" rx="22"/></clipPath>
  <linearGradient id="fade"><stop stop-color="#9AF0D1"/><stop offset="1" stop-color="#54C5AA"/></linearGradient>
</defs>
<g clip-path="url(#frame)">
  <rect width="{W}" height="{height}" fill="url(#surface)"/>
  {content}
</g>
<rect x="1" y="1" width="{W-2}" height="{height-2}" rx="22" fill="none" stroke="#2B4954" stroke-width="2"/>
</svg>
"""


def hero(version):
    lines = """M625 153H675C720 153 723 85 770 85H854C902 85 892 153 947 153H1020"""
    audit = """M675 153C720 153 723 224 770 224H854C902 224 904 170 947 153"""
    return svg("Reflex", "Teach your agent when it can skip the model. Reuse an eligible label, or verify and fall back when evidence is uncertain.", 330, f"""
  <ellipse cx="857" cy="148" rx="340" ry="267" fill="url(#bloom)"/>
  <rect x="592" y="0" width="488" height="330" fill="url(#grid)" opacity=".74"/>
  <path d="M589 38V276" stroke="#2B4954" stroke-dasharray="2 7"/>
  <rect x="48" y="38" width="45" height="45" rx="12" fill="#192F36" stroke="#3B655E"/>
  <path d="M59 70V52H73a6 6 0 0 1 0 12h-6l12 9" fill="none" stroke="#9AF0D1" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
  <text x="110" y="66" class="mono mint" font-size="16">DECISION RUNTIME</text>
  <text x="49" y="166" font-size="86" font-weight="760" letter-spacing="-5">Reflex</text>
  <text x="53" y="221" font-size="30" font-weight="540">Teach your agent when it</text>
  <text x="53" y="258" class="mint" font-size="30" font-weight="620">can skip the model.</text>
  <path d="M50 286H1030" stroke="#2B4954"/>
  <text x="53" y="310" class="mono muted" font-size="13">V{escape(version)}   /   PYTHON SDK   /   MIT</text>
  <text x="1020" y="310" class="mono muted" font-size="13" text-anchor="end">LEARN · AUDIT · ADAPT</text>
  <path d="{lines}" fill="none" stroke="#355A5B" stroke-width="2"/>
  <path d="{lines}" class="signal" fill="none" stroke="#9AF0D1" stroke-width="2.5" stroke-linecap="round"/>
  <path d="{audit}" fill="none" stroke="#B59369" stroke-width="2" stroke-dasharray="4 6"/>
  <path d="{audit}" class="signal delay" fill="none" stroke="#FFD28C" stroke-width="2.5" stroke-linecap="round"/>
  <circle cx="625" cy="153" r="5" fill="#9AF0D1"/>
  <circle cx="675" cy="153" r="9" fill="#0C2028" stroke="#9AF0D1" stroke-width="2"/>
  <circle cx="947" cy="153" r="9" fill="#0C2028" stroke="#9AF0D1" stroke-width="2"/>
  <circle cx="1020" cy="153" r="5" fill="#9AF0D1"/>
  <rect x="765" y="63" width="95" height="44" rx="12" fill="#112D33" stroke="#568479"/>
  <text x="812.5" y="91" text-anchor="middle" class="mint" font-size="20" font-weight="660">Reuse</text>
  <rect x="765" y="202" width="95" height="44" rx="12" fill="#2A2727" stroke="#8A6D53"/>
  <text x="812.5" y="230" text-anchor="middle" class="amber" font-size="20" font-weight="660">Audit</text>
  <text x="625" y="184" class="mono muted" font-size="13">INPUT</text>
  <text x="1020" y="184" text-anchor="end" class="mono muted" font-size="13">LABEL</text>
""", animated=True)


def demo_card(transcript):
    events = re.findall(r"#(\d+)  Audit disputed (\w+)  /  verified (\w+)", transcript)
    (first, proposal, checked), (second, _, after_change) = events
    mistakes = int(re.search(r"Hidden exception\s+(?:\d+\s+){4}(\d+)", transcript)[1])
    cells = [
        (46, "01  REUSE", proposal, "A learned route handles repeat requests.", MINT),
        (380, f"02  AUDIT AT #{first}", checked, f"Verifier corrects the route after {mistakes} misses.", AMBER),
        (714, f"03  POLICY SHIFT · #{second}", after_change, "A fresh audit detects another change.", MINT),
    ]
    blocks = []
    for x, name, value, note, color in cells:
        blocks.append(f"""
    <rect x="{x}" y="82" width="320" height="128" rx="14" fill="#112631" stroke="#2B4954"/>
    <text x="{x+18}" y="113" class="mono" font-size="14" style="fill:{color}">{escape(name)}</text>
    <text x="{x+18}" y="153" font-size="30" font-weight="700">{escape(value)}</text>
    <text x="{x+18}" y="185" class="muted" font-size="14">{escape(note)}</text>""")
    return svg("A support routing rule changes twice", "An offline demo reuses a label, corrects a hidden exception on audit, and audits again after an unannounced policy change.", 238, f"""
  <text x="46" y="48" class="mono mint" font-size="15">DEMO REPLAY</text>
  <text x="1034" y="48" text-anchor="end" class="mono muted" font-size="14">OFFLINE SUPPORT QUEUE</text>
  {''.join(blocks)}
""")


def results_card(report):
    workflows = report["workflows"]
    n = workflows["agent"]["summary"]["total"]
    labels = [("cache_unique", "Cache, skip repeats"), ("r3", "Reflex R3"), ("v1", "Reflex v1 · audited")]
    rows = []
    for i, (k, name) in enumerate(labels):
        y = 110 + 48 * i
        value = workflows[k]["summary"]["net"]
        fill = MINT if k == "v1" else "#7196A5"
        rows.append(f"""
  <text x="46" y="{y+7}" font-size="20" font-weight="{650 if k == 'v1' else 500}">{escape(name)}</text>
  <rect x="284" y="{y-11}" width="581" height="21" rx="5" fill="#213640"/>
  <rect x="284" y="{y-11}" width="{581*value/.5:.1f}" height="21" rx="5" fill="{fill}"/>
  <text x="1034" y="{y+7}" text-anchor="end" font-size="25" font-weight="700" style="fill:{fill}">{value:.2%}</text>""")
    return svg("Net reduction in simulated calls", f"Results from {n:,} synthetic decisions. Audited Reflex v1 saved {workflows['v1']['summary']['net']:.2%} compared with always calling the agent.", 288, f"""
  <text x="46" y="49" class="mono mint" font-size="15">NET SIMULATED CALL REDUCTION</text>
  <text x="1034" y="49" text-anchor="end" class="mono muted" font-size="14">{n:,} DECISIONS</text>
  {''.join(rows)}
  <line x1="46" y1="239" x2="1034" y2="239" stroke="#2B4954"/>
  <text x="46" y="268" class="muted" font-size="17">Calibration, fallback and audits all count toward cost.</text>
""")


def artifacts():
    version = re.search(r'^__version__ = "([^"]+)"',
                        (ROOT / "reflex_decisions/__init__.py").read_text(), re.M)[1]
    return {
        "assets/readme-hero.svg": hero(version),
        "assets/readme-demo.svg": demo_card((ROOT / "reports/demo.txt").read_text()),
        "assets/readme-results.svg": results_card(json.loads((ROOT / "reports/V1.json").read_text())),
    }


if __name__ == "__main__":
    for name, content in artifacts().items():
        (ROOT / name).write_text(content, encoding="utf-8")
