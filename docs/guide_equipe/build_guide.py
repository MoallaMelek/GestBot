"""Construit docs/gestbot_guide_equipe.pdf à partir de guide.src.html (SVG maison, Edge headless).

Usage : python docs/guide_equipe/build_guide.py
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hands  # noqa: E402

PCB, SILK, MINT, COPPER = "#132A24", "#EDF2E8", "#7FB8A2", "#C9844A"
RED, AMBER, GREEN, OFF, INK, INK2, SAND = "#E23D2D", "#F2A20C", "#1DB46A", "#D9D4C9", "#14231F", "#4A5C56", "#F3EEE4"


def led(x, y, c, r=9, on=True):
    glow = f'<circle cx="{x}" cy="{y}" r="{r*1.7}" fill="{c}" opacity=".22"/>' if on else ""
    return glow + f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c if on else OFF}"/>' \
        f'<circle cx="{x-r*.35}" cy="{y-r*.35}" r="{r*.28}" fill="#fff" opacity=".55"/>'


def hbar(rows, w=300, label_w=110, maxv=100, unit=" %", bh=16, gap=8, fmt="{:.1f}"):
    """rows: (label, value, color, note)"""
    h = len(rows) * (bh + gap) + 4
    out = [f'<svg viewBox="0 0 {w} {h}">']
    span = w - label_w - 52
    for i, (lab, v, c, note) in enumerate(rows):
        y = i * (bh + gap) + 2
        out.append(f'<text x="0" y="{y+bh*.72}" font-size="10" fill="{INK}">{lab}</text>')
        out.append(f'<rect x="{label_w}" y="{y}" width="{span}" height="{bh}" rx="4" fill="{SAND}"/>')
        out.append(f'<rect x="{label_w}" y="{y}" width="{max(span*v/maxv,3):.1f}" height="{bh}" rx="4" fill="{c}"/>')
        val = fmt.format(v).replace(".", ",") + unit
        out.append(f'<text x="{label_w+span*v/maxv+5:.1f}" y="{y+bh*.74}" font-size="10.5" font-weight="700" fill="{INK}">{val}</text>')
        if note:
            out.append(f'<text x="{label_w}" y="{y+bh+7.5}" font-size="7.5" fill="{INK2}">{note}</text>')
    out.append("</svg>")
    return "".join(out)


SVG = {}


def inner(svg):
    return re.sub(r"^<svg[^>]*>|</svg>$", "", svg.strip())


SVG["person"] = f'''<svg viewBox="0 0 80 80"><circle cx="40" cy="22" r="12" fill="{SILK}"/>
<path d="M16 74c0-16 10-28 24-28s24 12 24 28z" fill="{SILK}"/>
<g transform="translate(52 6) rotate(18)"><rect x="0" y="10" width="16" height="16" rx="5" fill="#F2C9A8"/>
<g stroke="#F2C9A8" stroke-width="4.2" stroke-linecap="round"><path d="M3 12V2"/><path d="M8 11V0"/><path d="M13 12V2"/><path d="M1 20l-5-5"/></g></g></svg>'''


def webcam(dark):
    body, lens = ("#2B4A41", SILK) if dark else ("#2A2F2D", "#DDE3E0")
    return f'''<svg viewBox="0 0 80 80"><rect x="34" y="52" width="12" height="12" fill="{body}"/>
<rect x="18" y="62" width="44" height="8" rx="4" fill="{body}"/>
<rect x="8" y="12" width="64" height="42" rx="21" fill="{body}"/>
<circle cx="40" cy="33" r="15" fill="{lens}"/><circle cx="40" cy="33" r="9" fill="#0E1A17"/>
<circle cx="36" cy="29" r="3" fill="#fff" opacity=".7"/><circle cx="62" cy="24" r="2.5" fill="{GREEN}"/></svg>'''


SVG["webcam_dark"] = webcam(True)
SVG["webcam"] = webcam(False)
SVG["chip"] = f'''<svg viewBox="0 0 80 80"><g fill="{COPPER}">{"".join(f'<rect x="{18+i*9}" y="8" width="4" height="10"/><rect x="{18+i*9}" y="62" width="4" height="10"/><rect x="8" y="{18+i*9}" width="10" height="4"/><rect x="62" y="{18+i*9}" width="10" height="4"/>' for i in range(5))}</g>
<rect x="16" y="16" width="48" height="48" rx="6" fill="#0B1714" stroke="{MINT}" stroke-width="1.5"/>
<text x="40" y="38" text-anchor="middle" font-size="13" font-weight="700" fill="{SILK}" font-family="Bahnschrift">IA</text>
<text x="40" y="51" text-anchor="middle" font-size="7" fill="{MINT}">int8</text></svg>'''
SVG["leds3"] = '<svg viewBox="0 0 90 60">' + led(18, 30, RED, 10) + led(45, 30, AMBER, 10) + led(72, 30, GREEN, 10) + "</svg>"
SVG["laptop"] = f'''<svg viewBox="0 0 120 80"><rect x="18" y="6" width="84" height="54" rx="5" fill="#2A2F2D"/>
<rect x="23" y="11" width="74" height="44" rx="2" fill="{PCB}"/>
<rect x="28" y="16" width="38" height="34" rx="2" fill="#2B4A41"/>
<circle cx="80" cy="22" r="4" fill="{RED}"/><circle cx="80" cy="33" r="4" fill="{AMBER}"/><circle cx="80" cy="44" r="4" fill="{GREEN}"/>
<path d="M6 62h108l-6 10H12z" fill="#9AA39F"/><rect x="50" y="62" width="20" height="3" rx="1.5" fill="#7C8681"/></svg>'''
SVG["pi"] = f'''<svg viewBox="0 0 120 80"><rect x="6" y="8" width="100" height="64" rx="6" fill="#2E8B57"/>
<g fill="#E9D79A">{"".join(f'<circle cx="{16+i*4.6:.1f}" cy="13" r="1.4"/><circle cx="{16+i*4.6:.1f}" cy="18" r="1.4"/>' for i in range(18))}</g>
<rect x="34" y="30" width="26" height="26" rx="2" fill="#B8BDBA"/><text x="47" y="46" text-anchor="middle" font-size="7" fill="#3A403D">CPU</text>
<rect x="90" y="24" width="24" height="16" rx="1.5" fill="#C9CFCC"/><rect x="90" y="46" width="24" height="16" rx="1.5" fill="#C9CFCC"/>
<rect x="12" y="62" width="14" height="10" rx="1" fill="#C9CFCC"/><rect x="66" y="34" width="14" height="10" rx="1" fill="#1D1F1E"/>
<text x="14" y="58" font-size="7" fill="#DDEFE4" font-weight="700">Raspberry Pi 4</text></svg>'''


def uno(scale_label=True, color="#1F6FAE"):
    pins = "".join(f'<rect x="{40+i*6.2:.1f}" y="9" width="4" height="5" fill="#111"/>' for i in range(14))
    return f'''<svg viewBox="0 0 130 86"><rect x="4" y="6" width="122" height="76" rx="6" fill="{color}"/>
<rect x="36" y="7" width="90" height="8" rx="1" fill="#0D0D0D"/>{pins}
<rect x="0" y="20" width="22" height="18" rx="1.5" fill="#BFC5C2"/><rect x="0" y="56" width="18" height="16" rx="2" fill="#1A1A1A"/>
<rect x="58" y="46" width="52" height="15" rx="1.5" fill="#1A1A1A"/>{"".join(f'<rect x="{61+i*7}" y="42" width="2.5" height="4" fill="#BFC5C2"/><rect x="{61+i*7}" y="61" width="2.5" height="4" fill="#BFC5C2"/>' for i in range(7))}
<text x="84" y="56" text-anchor="middle" font-size="6.5" fill="#cfd6d3">ATmega328P</text>
<rect x="56" y="72" width="66" height="7" rx="1" fill="#0D0D0D"/>
{"<text x='30' y='34' font-size='10' font-weight='700' fill='#fff' font-family='Bahnschrift'>UNO</text>" if scale_label else ""}</svg>'''


SVG["uno"] = uno()
SVG["leds_board"] = '<svg viewBox="0 0 120 70">' + "".join(
    f'<rect x="{x-1.2}" y="40" width="2.4" height="26" fill="#9AA39F"/><rect x="{x+5}" y="40" width="2.4" height="20" fill="#9AA39F"/>'
    f'<path d="M{x-9} 42v-16a10 10 0 0 1 20 0v16z" fill="{c}"/><rect x="{x-11}" y="40" width="24" height="4" rx="1" fill="{c}"/>'
    f'<circle cx="{x+1}" cy="24" r="26" fill="{c}" opacity=".12"/>'
    for x, c in ((22, RED), (60, AMBER), (98, GREEN))) + "</svg>"
SVG["numbers"] = '<svg viewBox="0 0 90 70">' + "".join(
    f'<rect x="{4+(i%6)*14}" y="{4+(i//6)*13}" width="12" height="11" rx="2" fill="{SAND}"/>'
    f'<text x="{10+(i%6)*14}" y="{12.2+(i//6)*13}" text-anchor="middle" font-size="6.2" fill="{INK}">{v}</text>'
    for i, v in enumerate([12, -40, 7, 88, -3, 51, 0, 64, -97, 23, 5, -18, 33, 9, -71, 46, 2, -6, 120, -12, 30, 8, -55, 17][:30])) + \
    f'<text x="45" y="68" text-anchor="middle" font-size="7.5" fill="{INK2}">… 42 nombres</text></svg>'
SVG["cable"] = f'''<svg viewBox="0 0 90 70"><path d="M8 35 C30 10, 50 60, 70 35" fill="none" stroke="#2A2F2D" stroke-width="5" stroke-linecap="round"/>
<rect x="66" y="27" width="18" height="16" rx="2" fill="#9AA39F"/><rect x="2" y="29" width="12" height="12" rx="2" fill="#9AA39F"/>
<g fill="{GREEN}">{"".join(f'<circle cx="{20+i*11}" cy="{55 - (i%2)*6}" r="2.2"/>' for i in range(5))}</g>
<text x="45" y="14" text-anchor="middle" font-size="7.5" fill="{INK2}">42 octets</text></svg>'''


def net(dark=True):
    fg, nodec, edge = (SILK, SILK, "#3F7A66") if dark else (INK, INK, "#B9C7C0")
    cols = [(10, 7), (45, 5), (80, 7)]
    pos = [[(x, 8 + j * (54 / (n - 1))) for j in range(n)] for x, n in cols]
    out = ['<svg viewBox="0 0 90 70">']
    for a, b in ((0, 1), (1, 2)):
        for p in pos[a]:
            for q in pos[b]:
                out.append(f'<line x1="{p[0]}" y1="{p[1]:.1f}" x2="{q[0]}" y2="{q[1]:.1f}" stroke="{edge}" stroke-width=".7"/>')
    for k, col in enumerate(pos):
        for j, (x, y) in enumerate(col):
            c = GREEN if (k == 2 and j == 4) else nodec
            out.append(f'<circle cx="{x}" cy="{y:.1f}" r="{3.2 if k != 1 else 3.8}" fill="{c}"/>')
    out.append("</svg>")
    return "".join(out)


SVG["net_dark"] = net(True)

SVG["cloud_flow"] = f'''<svg viewBox="0 0 300 96">
<g transform="translate(0 18) scale(.75)">{inner(webcam(False))}</g>
<path d="M66 48h46" stroke="{INK2}" stroke-width="2" stroke-dasharray="4 4"/><path d="M112 43l8 5-8 5z" fill="{INK2}"/>
<path d="M136 62a18 18 0 0 1 4-35 26 26 0 0 1 48-6 20 20 0 0 1 26 22 16 16 0 0 1-6 19z" fill="#fff" stroke="#B9B0A0" stroke-width="1.5"/>
<rect x="160" y="34" width="30" height="20" rx="3" fill="#2A2F2D"/><g fill="{GREEN}"><circle cx="166" cy="40" r="1.6"/><circle cx="166" cy="47" r="1.6"/></g>
<text x="175" y="80" text-anchor="middle" font-size="10" fill="{INK2}">serveur distant</text>
<path d="M226 48h34" stroke="{INK2}" stroke-width="2" stroke-dasharray="4 4"/><path d="M260 43l8 5-8 5z" fill="{INK2}"/>
<g transform="translate(270 36)">{led(12, 12, OFF, 8, False)}</g>
<text x="89" y="34" text-anchor="middle" font-size="9" fill="{INK2}">Internet</text>
<text x="243" y="34" text-anchor="middle" font-size="9" fill="{INK2}">attente</text></svg>'''
SVG["edge_flow"] = f'''<svg viewBox="0 0 300 96">
<g transform="translate(0 18) scale(.75)">{inner(webcam(True))}</g>
<path d="M66 48h24" stroke="{MINT}" stroke-width="2"/><path d="M90 43l8 5-8 5z" fill="{MINT}"/>
<text x="80" y="34" text-anchor="middle" font-size="9" fill="{MINT}">image</text>
<rect x="102" y="30" width="44" height="34" rx="4" fill="#2B4A41"/><text x="124" y="51" text-anchor="middle" font-size="8.5" fill="{SILK}">PC / Pi</text>
<path d="M148 48h24" stroke="{MINT}" stroke-width="2"/><path d="M172 43l8 5-8 5z" fill="{MINT}"/>
<text x="162" y="34" text-anchor="middle" font-size="9" fill="{MINT}">42 nb</text>
<g transform="translate(182 18) scale(.72)">{inner(uno(False))}</g>
<text x="229" y="88" text-anchor="middle" font-size="10" font-weight="700" fill="{SILK}">décide ici</text>
<g transform="translate(276 36)">{led(10, 12, GREEN, 8)}</g></svg>'''

SVG["shrink"] = f'''<svg viewBox="0 0 350 150">
<text x="0" y="12" font-size="10" font-weight="700" fill="{INK}">Modèle classique</text>
<text x="215" y="12" font-size="10" font-weight="700" fill="{INK}">Notre modèle (int8)</text>
<g>{"".join(f'<rect x="{(i%10)*15}" y="{22+(i//10)*15}" width="13" height="13" rx="2" fill="#C9C2B3"/>' for i in range(60))}</g>
<text x="0" y="128" font-size="9" fill="{INK2}">millions de nombres · 4 octets chacun</text>
<path d="M160 82h38" stroke="{INK}" stroke-width="2.5"/><path d="M196 75l10 7-10 7z" fill="{INK}"/>
<text x="182" y="72" text-anchor="middle" font-size="8.5" fill="{INK2}">réduire</text>
<text x="182" y="100" text-anchor="middle" font-size="8.5" fill="{INK2}">arrondir</text>
<rect x="215" y="52" width="72" height="62" rx="8" fill="{PCB}"/>
<g>{"".join(f'<rect x="{223+(i%6)*10}" y="{60+(i//6)*10}" width="7" height="7" rx="1.2" fill="{GREEN if i%7==3 else SILK}"/>' for i in range(30))}</g>
<text x="215" y="132" font-size="9" fill="{INK2}">407 nombres · 1 octet chacun</text>
<text x="215" y="146" font-size="9" fill="{INK2}">tient dans 2 Ko de mémoire</text></svg>'''

SVG["chart_acc"] = hbar([
    ("Modèle installé", 94.2, "#9AA9A2", "synthétique · 7 gestes"),
    ("", 83.2, PCB, "réel HaGRID · 5 gestes"),
    ("Version + HaGRID", 93.6, "#9AA9A2", "synthétique · 7 gestes"),
    ("(pas installée)", 98.1, PCB, "réel HaGRID · 5 gestes"),
], bh=14, gap=14)
SVG["chart_autre"] = hbar([
    ("Modèle installé", 34.5, RED, "environ 1 geste inconnu sur 3"),
    ("Version + HaGRID", 2.5, GREEN, "environ 1 sur 40"),
], maxv=40, bh=18, gap=16)
SVG["chart_models"] = hbar([
    ("A · le plus petit", 301, "#9AA9A2", ""),
    ("B · choisi", 407, PCB, "installé sur l'Uno"),
    ("C · le plus gros", 887, "#9AA9A2", ""),
], maxv=887, unit="", fmt="{:.0f}", bh=16, gap=12)
SVG["chart_fc"] = f'''<svg viewBox="0 0 220 120">
<text x="0" y="10" font-size="9" font-weight="700" fill="{INK}">Fausses commandes en 10 min</text>
<line x1="0" y1="96" x2="220" y2="96" stroke="#B9B0A0"/>
<rect x="20" y="{96-9.8*7}" width="44" height="{9.8*7}" rx="3" fill="#9AA9A2"/><text x="42" y="{90-9.8*7}" text-anchor="middle" font-size="11" font-weight="700" fill="{INK}">9,8</text>
<rect x="88" y="{96-7.7*7}" width="44" height="{7.7*7}" rx="3" fill="{PCB}"/><text x="110" y="{90-7.7*7}" text-anchor="middle" font-size="11" font-weight="700" fill="{INK}">7,7</text>
<line x1="8" y1="{96-14}" x2="212" y2="{96-14}" stroke="{GREEN}" stroke-width="1.6" stroke-dasharray="4 3"/>
<text x="212" y="{92-14}" text-anchor="end" font-size="8.5" font-weight="700" fill="#17663F">objectif : 2</text>
<text x="42" y="108" text-anchor="middle" font-size="8" fill="{INK2}">seuil d'origine</text>
<text x="110" y="108" text-anchor="middle" font-size="8" fill="{INK2}">seuil strict</text>
<text x="0" y="119" font-size="7.5" fill="{INK2}">simulation · objectif pas encore atteint</text></svg>'''


def wiring():
    W, H = 470, 250
    o = [f'<svg viewBox="0 0 {W} {H}">']
    # Arduino
    o.append(f'<rect x="10" y="40" width="170" height="170" rx="10" fill="#1F6FAE"/>')
    o.append('<rect x="20" y="44" width="150" height="18" rx="2" fill="#0D0D0D"/>')
    pins = ["GND", "13", "12", "11", "10", "9", "8"]
    px = {}
    for i, n in enumerate(pins):
        x = 32 + i * 21
        px[n] = x
        hl = n in ("9", "10", "11", "GND")
        o.append(f'<rect x="{x-4}" y="48" width="8" height="10" fill="{"#E9D79A" if hl else "#333"}"/>')
        o.append(f'<text x="{x}" y="74" text-anchor="middle" font-size="9" fill="#fff" font-weight="{700 if hl else 400}">{"D"+n if n.isdigit() else n}</text>')
    o.append('<rect x="10" y="150" width="34" height="30" rx="3" fill="#BFC5C2"/><text x="27" y="200" text-anchor="middle" font-size="8" fill="#DCE8F3">USB</text>')
    o.append('<rect x="80" y="120" width="80" height="24" rx="2" fill="#1A1A1A"/><text x="120" y="135" text-anchor="middle" font-size="8" fill="#cfd6d3">ATmega328P</text>')
    o.append('<text x="120" y="105" text-anchor="middle" font-size="16" font-weight="700" fill="#fff" font-family="Bahnschrift">Arduino Uno</text>')
    # breadboard
    bx, by, bw, bh = 220, 30, 240, 200
    o.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="8" fill="#F4F1EA" stroke="#D2CBBC"/>')
    o.append(f'<line x1="{bx+12}" y1="{by+bh-22}" x2="{bx+bw-12}" y2="{by+bh-22}" stroke="#4A6FB5" stroke-width="2"/>')
    o.append(f'<text x="{bx+bw-12}" y="{by+bh-8}" text-anchor="end" font-size="8.5" fill="#4A6FB5">rail – (GND)</text>')
    for r in range(9):
        for c in range(22):
            o.append(f'<rect x="{bx+14+c*10}" y="{by+18+r*16}" width="3" height="3" fill="#CFC7B6"/>')
    gnd_y = by + bh - 22
    rows = [("11", GREEN, 70, 18, bx + 36, "#3DA463"), ("10", AMBER, 115, 26, bx + 24, "#E0B23C"),
            ("9", RED, 160, 34, bx + 12, "#E2553A")]
    for n, col, y, h, cx, wire in rows:
        x0 = px[n]
        o.append(f'<path d="M{x0} 48 V{h} H{cx} V{y} H{bx+60}" fill="none" stroke="{wire}" stroke-width="3" stroke-linejoin="round"/>')
        o.append(f'<rect x="{bx+60}" y="{y-6}" width="44" height="12" rx="5" fill="#E6CFA0"/>')
        for k, bc in enumerate(["#C0392B", "#C0392B", "#6B3E26", "#C9A227"]):
            o.append(f'<rect x="{bx+66+k*9}" y="{y-6}" width="3.5" height="12" fill="{bc}"/>')
        o.append(f'<line x1="{bx+104}" y1="{y}" x2="{bx+140}" y2="{y}" stroke="#8C8C8C" stroke-width="2"/>')
        o.append(f'<text x="{bx+82}" y="{y-10}" text-anchor="middle" font-size="8.5" fill="{INK2}">220 Ω</text>')
        o.append(f'<circle cx="{bx+152}" cy="{y}" r="17" fill="{col}" opacity=".16"/>')
        o.append(f'<path d="M{bx+140} {y-9}h6a9 9 0 0 1 0 18h-6z" fill="{col}"/><circle cx="{bx+150}" cy="{y}" r="9" fill="{col}"/>')
        o.append(f'<text x="{bx+150}" y="{y+3}" text-anchor="middle" font-size="7" font-weight="700" fill="#fff">+</text>')
        o.append(f'<line x1="{bx+159}" y1="{y}" x2="{bx+200}" y2="{y}" stroke="#8C8C8C" stroke-width="2"/>')
        o.append(f'<line x1="{bx+200}" y1="{y}" x2="{bx+200}" y2="{gnd_y}" stroke="#2A2F2D" stroke-width="2.4"/>')
        o.append(f'<text x="{bx+176}" y="{y+18}" text-anchor="middle" font-size="8" font-weight="700" fill="{INK2}">D{n}</text>')
    o.append(f'<path d="M{px["GND"]} 48 V10 H{bx-10} V{gnd_y} H{bx+200}" fill="none" stroke="#2A2F2D" stroke-width="3" stroke-linejoin="round"/>')
    o.append(f'<text x="{bx-16}" y="{gnd_y-6}" text-anchor="end" font-size="8.5" fill="{INK2}">GND</text>')
    o.append("</svg>")
    return "".join(o)


SVG["wiring"] = wiring()


def icon(body):
    return f'<svg viewBox="0 0 40 40">{body}</svg>'


SVG["i_uno"] = icon('<rect x="3" y="8" width="34" height="24" rx="3" fill="#1F6FAE"/><rect x="12" y="10" width="22" height="3" fill="#111"/><rect x="18" y="20" width="14" height="5" fill="#1A1A1A"/>')
SVG["i_bb"] = icon('<rect x="3" y="8" width="34" height="24" rx="3" fill="#F4F1EA" stroke="#C9C1B1"/>' + "".join(f'<rect x="{7+c*4}" y="{13+r*5}" width="1.6" height="1.6" fill="#B5AC9A"/>' for r in range(4) for c in range(8)))
SVG["i_led"] = icon(f'<path d="M12 26V14a8 8 0 0 1 16 0v12z" fill="{RED}"/><rect x="10" y="25" width="20" height="3" fill="{RED}"/><rect x="15" y="28" width="2" height="10" fill="#9AA39F"/><rect x="23" y="28" width="2" height="7" fill="#9AA39F"/>')
SVG["i_res"] = icon('<line x1="2" y1="20" x2="38" y2="20" stroke="#8C8C8C" stroke-width="2"/><rect x="10" y="14" width="20" height="12" rx="5" fill="#E6CFA0"/><rect x="14" y="14" width="2.5" height="12" fill="#C0392B"/><rect x="19" y="14" width="2.5" height="12" fill="#C0392B"/><rect x="24" y="14" width="2.5" height="12" fill="#6B3E26"/>')
SVG["i_wire"] = icon('<path d="M5 30C14 6 26 34 35 10" fill="none" stroke="#E86A3A" stroke-width="3.2" stroke-linecap="round"/><rect x="32" y="6" width="6" height="6" rx="1" fill="#555"/><rect x="2" y="28" width="6" height="6" rx="1" fill="#555"/>')
SVG["i_todo"] = '<svg viewBox="0 0 20 20" style="width:5mm;height:5mm;flex:none"><circle cx="10" cy="10" r="8.5" fill="none" stroke="#C47A2C" stroke-width="1.8"/><path d="M10 5v6M10 14v.5" stroke="#C47A2C" stroke-width="2" stroke-linecap="round"/></svg>'


def build():
    src = (HERE / "guide.src.html").read_text(encoding="utf-8")
    src = re.sub(r"\{\{hand:(\w+):(\d+)\}\}", lambda m: hands.hand_svg(m.group(1), seed=int(m.group(2))), src)
    src = src.replace("{{skel:big}}", hands.skeleton_svg(size=300))
    src = src.replace("{{skel:small}}", hands.skeleton_svg(size=120))
    src = src.replace("{{waffle}}", "".join('<i></i>' if i < 94 else '<i class="x"></i>' for i in range(100)))
    vals = [0, 12, 31, 47, 60, 9, 33, 41, 58, 64, -2, 28, 30, 45, -5, -18, 24, 30, -21, -34, 15, 27, -12,
            -9, -40, -11, -57, -12, -41, 0, -71, -14, -38, -6, -50, 23, -60, 34, -70, 41, -76, 50]
    src = src.replace("{{nums}}", "".join(f"<span>{v}</span>" for v in vals))
    src = re.sub(r"\{\{svg:(\w+)\}\}", lambda m: SVG[m.group(1)], src)
    assert "{{" not in src, re.findall(r"\{\{[^}]+\}\}", src)
    out_html = HERE / "guide.html"
    out_html.write_text(src, encoding="utf-8")
    pdf = HERE.parent / "gestbot_guide_equipe.pdf"
    edge = r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
    subprocess.run([edge, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", out_html.as_uri()], check=True, capture_output=True, timeout=120)
    print(pdf)


if __name__ == "__main__":
    build()
