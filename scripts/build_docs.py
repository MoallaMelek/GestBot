#!/usr/bin/env python3
# ruff: noqa: E501
"""Construit les livrables à partir des sources markdown versionnées.

  rapport  : docs/rapport/rapport_gestbot.md  → .html, .pdf (Edge/Chrome sans interface), .docx (éditable)
  slides   : docs/soutenance/slides.md         → slides.pptx (éditable) + slides.pdf (via HTML)
  autres   : tout .md passé en argument        → .pdf

Syntaxe des slides : diapositives séparées par une ligne `---` ; `# Titre`, puces `- `, image
`![](chemin)`, notes de l'orateur après une ligne `Notes:`.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { font-family: 'Segoe UI', 'DejaVu Sans', Arial, sans-serif; font-size: 10.5pt; line-height: 1.45; color: #1d232b; }
h1 { font-size: 20pt; color: #1f3550; border-bottom: 2px solid #c0703a; padding-bottom: 4px; page-break-before: always; }
h1:first-of-type { page-break-before: avoid; }
h2 { font-size: 14pt; color: #1f3550; margin-top: 18px; }
h3 { font-size: 11.5pt; color: #33475f; }
table { border-collapse: collapse; width: 100%; margin: 8px 0 12px; font-size: 9pt; page-break-inside: avoid; }
th, td { border: 1px solid #c9d1da; padding: 3px 6px; vertical-align: top; }
th { background: #eef2f6; text-align: left; }
img { max-width: 100%; display: block; margin: 8px auto; page-break-inside: avoid; }
blockquote { border-left: 4px solid #c0703a; margin: 8px 0; padding: 4px 10px; background: #faf5f0; }
code { font-family: Consolas, monospace; font-size: 9pt; background: #f2f4f7; padding: 0 2px; }
pre { background: #f2f4f7; padding: 6px; font-size: 8.5pt; white-space: pre-wrap; }
.cover { text-align: center; margin-top: 60mm; }
"""


def browser() -> str | None:
    for c in [r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
              r"C:/Program Files/Microsoft/Edge/Application/msedge.exe",
              r"C:/Program Files/Google/Chrome/Application/chrome.exe",
              "chromium", "chromium-browser", "google-chrome", "msedge"]:
        if Path(c).exists() or shutil.which(c):
            return c if Path(c).exists() else shutil.which(c)
    return None


def fix_lists(text: str) -> str:
    """python-markdown exige une ligne vide avant une liste qui suit un paragraphe."""
    pat = r"(?m)^((?![ ]*(?:[-*]|\d+\.) )(?![ ]*$)(?!\|).+)\n([ ]*(?:[-*]|\d+\.) )"
    return re.sub(pat, r"\1\n\n\2", text)


def md_to_html(md_path: Path, extra_css: str = "") -> Path:
    import markdown
    text = fix_lists(md_path.read_text(encoding="utf-8"))
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "toc", "sane_lists"])
    html = (f"<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'><title>{md_path.stem}</title>"
            f"<style>{CSS}{extra_css}</style></head><body>{body}</body></html>")
    out = md_path.with_suffix(".html")
    out.write_text(html, encoding="utf-8")
    return out


def html_to_pdf(html: Path) -> Path | None:
    b = browser()
    if not b:
        print("aucun navigateur sans interface trouvé : PDF non produit")
        return None
    pdf = html.with_suffix(".pdf")
    subprocess.run([b, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", html.resolve().as_uri()], check=True, capture_output=True, timeout=180)
    return pdf


# ------------------------------------------------------------------------------- DOCX
def _inline(par, text: str) -> None:
    for tok in re.split(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)", text):
        if not tok:
            continue
        if tok.startswith("**"):
            par.add_run(tok[2:-2]).bold = True
        elif tok.startswith("`"):
            r = par.add_run(tok[1:-1])
            r.font.name = "Consolas"
        elif tok.startswith("*") and len(tok) > 2:
            par.add_run(tok[1:-1]).italic = True
        else:
            par.add_run(re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", tok))


def md_to_docx(md_path: Path) -> Path:
    from docx import Document
    from docx.shared import Cm, Pt
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10.5)
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(2)
    lines = md_path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            p = doc.add_paragraph("\n".join(lines[i + 1:j]))
            for r in p.runs:
                r.font.name, r.font.size = "Consolas", Pt(8.5)
            i = j + 1
            continue
        m = re.match(r"^(#{1,4})\s+(.*)", ln)
        if m:
            doc.add_heading(m.group(2).strip(), level=min(len(m.group(1)), 3))
        elif ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|?$", lines[i + 1]):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                if not re.match(r"^\|[\s:|-]+\|?$", lines[i]):
                    rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            n = max(len(r) for r in rows)
            t = doc.add_table(rows=len(rows), cols=n)
            t.style = "Table Grid"
            for a, r in enumerate(rows):
                for b, c in enumerate(r):
                    cell = t.cell(a, b)
                    cell.text = ""
                    _inline(cell.paragraphs[0], c)
                    for run in cell.paragraphs[0].runs:
                        run.font.size = Pt(8.5)
                        run.bold = run.bold or a == 0
            continue
        elif (im := re.match(r"^!\[[^\]]*\]\(([^)]+)\)", ln.strip())):
            img = (md_path.parent / im.group(1)).resolve()
            if img.exists():
                doc.add_picture(str(img), width=Cm(16))
        elif re.match(r"^\s*[-*]\s+", ln):
            _inline(doc.add_paragraph(style="List Bullet"), re.sub(r"^\s*[-*]\s+", "", ln))
        elif re.match(r"^\s*\d+\.\s+", ln):
            _inline(doc.add_paragraph(style="List Number"), re.sub(r"^\s*\d+\.\s+", "", ln))
        elif ln.startswith(">"):
            p = doc.add_paragraph()
            _inline(p, ln.lstrip("> "))
            p.paragraph_format.left_indent = Cm(0.8)
        elif ln.strip() and not ln.startswith("<"):
            _inline(doc.add_paragraph(), ln)
        i += 1
    out = md_path.with_suffix(".docx")
    doc.save(out)
    return out


# ------------------------------------------------------------------------------- PPTX
def slides(md_path: Path) -> Path:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Emu, Pt
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)
    navy, rust = RGBColor(0x1F, 0x35, 0x50), RGBColor(0xC0, 0x70, 0x3A)
    blocks = re.split(r"^---\s*$", md_path.read_text(encoding="utf-8"), flags=re.M)
    for k, blk in enumerate(b for b in blocks if b.strip()):
        body, _, notes = blk.partition("\nNotes:")
        s = prs.slides.add_slide(prs.slide_layouts[6])
        W, H = prs.slide_width, prs.slide_height
        title = re.search(r"^#\s+(.*)", body, flags=re.M)
        bar = s.shapes.add_shape(1, 0, 0, W, Emu(80000))
        bar.fill.solid()
        bar.fill.fore_color.rgb = rust
        bar.line.fill.background()
        if title:
            tb = s.shapes.add_textbox(Emu(500000), Emu(250000), W - Emu(1000000), Emu(800000))
            p = tb.text_frame.paragraphs[0]
            p.text = title.group(1).strip()
            p.font.size, p.font.bold, p.font.color.rgb = Pt(30 if k else 40), True, navy
        img = re.search(r"!\[[^\]]*\]\(([^)]+)\)", body)
        bullets = [re.sub(r"\*\*|`", "", ln.strip()[2:]) for ln in body.splitlines() if ln.strip().startswith("- ")]
        subs = [ln.strip()[3:] for ln in body.splitlines() if ln.strip().startswith("## ")]
        text_w = W - Emu(1000000) if not img else Emu(5400000)
        tb = s.shapes.add_textbox(Emu(500000), Emu(1150000), text_w, H - Emu(1600000))
        tf = tb.text_frame
        tf.word_wrap = True
        first = True
        for sub in subs:
            p = tf.paragraphs[0] if first else tf.add_paragraph()
            first = False
            p.text, p.font.size, p.font.color.rgb = sub, Pt(20), rust
        for b in bullets:
            p = tf.paragraphs[0] if first else tf.add_paragraph()
            first = False
            p.text = "• " + b
            p.font.size = Pt(17 if len(bullets) <= 6 else 14)
            p.space_after = Pt(6)
        if img:
            path = (md_path.parent / img.group(1)).resolve()
            if path.exists():
                from PIL import Image
                w, h = Image.open(path).size
                maxw, maxh = W - Emu(6300000), H - Emu(1500000)
                sc = min(maxw / w, maxh / h)
                s.shapes.add_picture(str(path), Emu(6000000), Emu(1150000), int(w * sc), int(h * sc))
        foot = s.shapes.add_textbox(Emu(500000), H - Emu(420000), W - Emu(1000000), Emu(300000))
        fp = foot.text_frame.paragraphs[0]
        fp.text = f"GestBot — 4IA — {k + 1}"
        fp.font.size, fp.font.color.rgb = Pt(10), RGBColor(0x70, 0x7A, 0x86)
        if notes.strip():
            s.notes_slide.notes_text_frame.text = notes.strip()
    out = md_path.with_suffix(".pptx")
    prs.save(out)
    # version PDF : une page HTML par diapositive
    css = ("@page{size:338mm 190mm;margin:0} body{margin:0} section{width:338mm;height:190mm;box-sizing:border-box;"
           "padding:14mm 18mm;page-break-after:always;border-top:3mm solid #c0703a;position:relative}"
           "section h1{color:#1f3550;font-size:26pt;margin:0 0 6mm;border:0;page-break-before:avoid}"
           "section li{font-size:15pt;margin:2mm 0} section img{max-height:120mm;max-width:150mm;float:right;margin-left:6mm}"
           "section table{font-size:11pt;width:auto}")
    import markdown
    parts = [markdown.markdown(b.partition("\nNotes:")[0], extensions=["tables"]) for b in blocks if b.strip()]
    html = (f"<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'><style>{CSS}{css}</style></head><body>"
            + "".join(f"<section>{p}</section>" for p in parts) + "</body></html>")
    h = md_path.with_name(md_path.stem + "_print.html")
    h.write_text(html, encoding="utf-8")
    pdf = html_to_pdf(h)
    if pdf:
        pdf.replace(md_path.with_suffix(".pdf"))
    h.unlink(missing_ok=True)
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:] or ["rapport", "slides"]
    for a in args:
        if a == "rapport":
            md = ROOT / "docs" / "rapport" / "rapport_gestbot.md"
            h = md_to_html(md)
            print("HTML", h, "| PDF", html_to_pdf(h), "| DOCX", md_to_docx(md))
            h.unlink(missing_ok=True)
        elif a == "slides":
            print("PPTX", slides(ROOT / "docs" / "soutenance" / "slides.md"))
        else:
            h = md_to_html(Path(a))
            print("PDF", html_to_pdf(h))
            h.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
