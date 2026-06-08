"""Convert interview markdown to docx (simple formatting)."""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.shared import Pt

ROOT = Path(__file__).resolve().parent.parent
MD_PATH = ROOT / "docs" / "AI研发实习生（餐饮SaaS方向）面试题库及参考答案.md"
OUT_PATH = ROOT / "docs" / "AI研发实习生（餐饮SaaS方向）面试题库及参考答案.docx"


def add_paragraph(doc: Document, line: str) -> None:
    line = line.rstrip()
    if not line:
        return
    if line.startswith("# "):
        p = doc.add_heading(line[2:].strip(), level=0)
        p.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
        return
    if line.startswith("## "):
        doc.add_heading(line[3:].strip(), level=1)
        return
    if line.startswith("### "):
        doc.add_heading(line[4:].strip(), level=2)
        return
    if line.startswith("---"):
        doc.add_paragraph("")
        return
    if line.startswith("|") and line.endswith("|"):
        p = doc.add_paragraph(line)
        p.style = "Normal"
        for run in p.runs:
            run.font.size = Pt(10)
        return
    if line.startswith("> "):
        p = doc.add_paragraph(line[2:].strip())
        for run in p.runs:
            run.italic = True
            run.font.size = Pt(10)
        return
    if line.startswith("- ") or line.startswith("* "):
        doc.add_paragraph(line[2:].strip(), style="List Bullet")
        return
    if line[0].isdigit() and ". " in line[:4]:
        doc.add_paragraph(line.split(". ", 1)[1].strip(), style="List Number")
        return
    if line.startswith("```"):
        return
    p = doc.add_paragraph(line)
    for run in p.runs:
        run.font.size = Pt(11)


def main() -> None:
    text = MD_PATH.read_text(encoding="utf-8")
    doc = Document()
    in_code = False
    code_lines: list[str] = []
    for raw in text.splitlines():
        if raw.strip().startswith("```"):
            if in_code:
                doc.add_paragraph("\n".join(code_lines), style="Normal")
                code_lines = []
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code_lines.append(raw)
            continue
        add_paragraph(doc, raw)
    doc.save(OUT_PATH)
    print(f"Written: {OUT_PATH}")


if __name__ == "__main__":
    main()
