import io
import os
import re
import requests
import streamlit as st
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from fpdf import FPDF

ARABIC_FONT_PATH = "NotoSansArabic.ttf"
ARABIC_FONT_URL = (
    "https://githubusercontent.com"
    "ofl/notosansarabic/NotoSansArabic%5Bwdth%2Cwght%5D.ttf"
)

@st.cache_resource
def ensure_arabic_font() -> str | None:
    if not os.path.exists(ARABIC_FONT_PATH):
        try:
            resp = requests.get(ARABIC_FONT_URL, timeout=15)
            resp.raise_for_status()
            with open(ARABIC_FONT_PATH, "wb") as f:
                f.write(resp.content)
        except Exception:
            return None
    return ARABIC_FONT_PATH

def has_arabic(text: str) -> bool:
    return bool(re.search(r"[\u0600-\u06FF]", text))

def set_paragraph_rtl(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    pPr = paragraph._p.get_or_add_pPr()
    pPr.append(OxmlElement("w:bidi"))

def create_docx(date_str: str, lesson_goal: str, report: str, transcript: str, is_arabic: bool) -> bytes:
    doc = Document()
    title = doc.add_heading(f"One-on-One Session Report ({date_str})", level=1)
    if is_arabic:
        set_paragraph_rtl(title)

    p = doc.add_paragraph()
    p.add_run("Lesson Goal: ").bold = True
    p.add_run(lesson_goal)
    if is_arabic or has_arabic(lesson_goal):
        set_paragraph_rtl(p)

    h1 = doc.add_heading("AI Educational Analysis", level=2)
    if is_arabic:
        set_paragraph_rtl(h1)

    for line in report.splitlines():
        clean = line.strip()
        if not clean:
            continue
        if clean.startswith("### "):
            para = doc.add_heading(clean[4:].replace("**", ""), level=3)
        elif clean.startswith("## "):
            para = doc.add_heading(clean[3:].replace("**", ""), level=2)
        elif clean.startswith(("- ", "* ")):
            para = doc.add_paragraph(clean[2:].replace("**", ""), style="List Bullet")
        else:
            para = doc.add_paragraph(clean.replace("**", ""))
        if is_arabic or has_arabic(clean):
            set_paragraph_rtl(para)

    h2 = doc.add_heading("Session Transcript", level=2)
    if is_arabic:
        set_paragraph_rtl(h2)

    for line in transcript.splitlines():
        clean = line.strip()
        if clean:
            para = doc.add_paragraph(clean.replace("**", ""))
            if has_arabic(clean):
                set_paragraph_rtl(para)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()

def create_pdf(date_str: str, lesson_goal: str, report: str, transcript: str) -> bytes:
    font_path = ensure_arabic_font()
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    use_unicode = font_path is not None and os.path.exists(font_path)
    if use_unicode:
        pdf.add_font("NotoArabic", style="", fname=font_path)

    def clean_text(text: str) -> str:
        cleaned = re.sub(r"[\U00010000-\U0010ffff]", "", text)
        cleaned = cleaned.replace("**", "").replace("### ", "").replace("## ", "").replace("# ", "")
        if not use_unicode:
            cleaned = cleaned.encode("latin-1", "ignore").decode("latin-1")
        return cleaned

    def write_lines(text: str, font_size: int = 11, line_height: int = 7):
        for raw_line in clean_text(text).splitlines():
            line = raw_line.strip()
            if not line:
                pdf.ln(3)
                continue
            if use_unicode:
                pdf.set_font("NotoArabic", size=font_size)
                direction = "rtl" if has_arabic(line) else "ltr"
                align = "R" if direction == "rtl" else "L"
                pdf.set_text_shaping(use_shaping_engine=True, direction=direction)
                pdf.multi_cell(0, line_height, line, align=align)
            else:
                pdf.set_font("Helvetica", size=font_size)
                pdf.multi_cell(0, line_height, line, align="L")

    write_lines(f"One-on-One Session Report ({date_str})", font_size=15, line_height=9)
    pdf.ln(2)
    write_lines(f"Lesson Goal: {lesson_goal}", font_size=11, line_height=7)
    pdf.ln(4)
    write_lines("AI Educational Analysis", font_size=13, line_height=8)
    pdf.ln(1)
    write_lines(report, font_size=11, line_height=7)
    pdf.ln(5)
    write_lines("Session Transcript", font_size=13, line_height=8)
    pdf.ln(1)
    write_lines(transcript, font_size=10, line_height=7)

    return bytes(pdf.output())
