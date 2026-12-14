import datetime
import io
import os
import re
import tempfile
import streamlit as st
from docx import Document
from fpdf import FPDF
from google import genai

# Initialize Gemini Client (automatically reads GEMINI_API_KEY from Streamlit Secrets)
client = genai.Client()

st.set_page_config(page_title="EduAssist - One-on-One Session Analyzer", page_icon="🎓")
st.title("🎓 One-on-One Session Analyzer")
st.markdown("Record or upload a session below. Gemini will separate speakers and analyze pedagogy and student understanding.")


def create_docx(date_str: str, lesson_goal: str, report: str, transcript: str) -> bytes:
    doc = Document()
    doc.add_heading(f"One-on-One Session Report ({date_str})", level=1)
    p = doc.add_paragraph()
    p.add_run("Lesson Goal: ").bold = True
    p.add_run(lesson_goal)

    doc.add_heading("AI Educational Analysis", level=2)
    for line in report.splitlines():
        clean = line.strip()
        if not clean:
            continue
        if clean.startswith("### "):
            doc.add_heading(clean[4:].replace("**", ""), level=3)
        elif clean.startswith("## "):
            doc.add_heading(clean[3:].replace("**", ""), level=2)
        elif clean.startswith(("- ", "* ")):
            doc.add_paragraph(clean[2:].replace("**", ""), style="List Bullet")
        else:
            doc.add_paragraph(clean.replace("**", ""))

    doc.add_heading("Session Transcript", level=2)
    for line in transcript.splitlines():
        clean = line.strip()
        if clean:
            doc.add_paragraph(clean.replace("**", ""))

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def create_pdf(date_str: str, lesson_goal: str, report: str, transcript: str) -> bytes:
    def safe_text(text: str) -> str:
        # Remove emojis and unsupported non-latin1 characters for standard PDF font compatibility
        cleaned = re.sub(r"[^\x00-\xff]", "", text)
        return cleaned.replace("**", "").replace("### ", "").replace("## ", "").replace("# ", "")

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(0, 10, safe_text(f"One-on-One Session Report ({date_str})"))
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 11)
    pdf.multi_cell(0, 7, safe_text(f"Lesson Goal: {lesson_goal}"))
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 13)
    pdf.multi_cell(0, 8, "AI Educational Analysis")
    pdf.ln(1)
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6, safe_text(report))
    pdf.ln(5)

    pdf.set_font("Helvetica", "B", 13)
    pdf.multi_cell(0, 8, "Session Transcript")
    pdf.ln(1)
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 6, safe_text(transcript))

    return bytes(pdf.output())


# Sidebar for Teacher Customization
st.sidebar.header("🛠️ Teacher Instructions")
lesson_goal = st.sidebar.text_input(
    "What is the lesson topic/goal?",
    value="Explaining long division"
)
analysis_focus = st.sidebar.text_area(
    "What should the AI look for?",
    value="- Identify specific concepts the student struggled with.\n- Did the teacher ask open-ended questions or rush to give answers?\n- List 3 recommendations for the next session."
)

# Tabs for Live Recording vs. Audio Upload
st.subheader("🎤 Session Audio")
tab_record, tab_upload = st.tabs(["🎙️ Record Live", "📁 Upload Audio File"])

audio_source = None

with tab_record:
    recorded_audio = st.audio_input("Record your session")
    if recorded_audio is not None:
        audio_source = recorded_audio

with tab_upload:
    uploaded_audio = st.file_uploader(
        "Upload a recording",
        type=["mp3", "wav", "m4a", "ogg", "webm"]
    )
    if uploaded_audio is not None:
        audio_source = uploaded_audio

if audio_source is not None:
    st.audio(audio_source)

    if st.button("🚀 Analyze Session", type="primary"):
        with st.spinner("🤖 Processing session with Gemini... (Transcribing, Separating Speakers, and Analyzing)"):
            tmp_path = None
            uploaded_file = None
            try:
                suffix = os.path.splitext(audio_source.name)[1] or ".wav"
                with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_file:
                    tmp_file.write(audio_source.getvalue())
                    tmp_path = tmp_file.name

                uploaded_file = client.files.upload(file=tmp_path)

                # Step 1: Transcribe and separate Teacher vs. Student directly from audio
                diarization_prompt = """
                You are an expert transcription editor for educational sessions.
                Transcribe this audio word-for-word, separating the speakers into **Teacher:** and **Student:** based on their voices and conversational context.
                Keep every word accurate without summarizing or skipping content.
                """
                transcript_response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=[diarization_prompt, uploaded_file]
                )
                formatted_transcript = transcript_response.text

                # Step 2: Analyze pedagogy and student understanding
                analysis_prompt = f"""
                You are an expert educational consultant. Analyze the following one-on-one session transcript based on the teacher's guidelines.
                Lesson Goal: {lesson_goal}
                Analysis Focus:
                {analysis_focus}

                Session Transcript:
                {formatted_transcript}
                """
                analysis_response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=analysis_prompt
                )
                analysis_report = analysis_response.text

                st.session_state["transcript"] = formatted_transcript
                st.session_state["report"] = analysis_report

            except Exception as e:
                st.error(f"An error occurred: {e}")
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    os.remove(tmp_path)
                if uploaded_file:
                    try:
                        client.files.delete(name=uploaded_file.name)
                    except Exception:
                        pass

if "report" in st.session_state and "transcript" in st.session_state:
    with st.expander("📝 View Speaker-Separated Transcript"):
        st.markdown(st.session_state["transcript"])

    st.success("✅ Analysis Complete!")
    st.subheader("📊 AI Educational Analysis Report")
    st.markdown(st.session_state["report"])

    date_str = datetime.date.today().isoformat()
    full_md = (
        f"# One-on-One Session Report ({date_str})\n\n"
        f"**Lesson Goal:** {lesson_goal}\n\n"
        f"## 📊 AI Educational Analysis\n\n{st.session_state['report']}\n\n"
        f"---\n\n"
        f"## 📝 Session Transcript\n\n{st.session_state['transcript']}\n"
    )
    docx_bytes = create_docx(date_str, lesson_goal, st.session_state["report"], st.session_state["transcript"])
    pdf_bytes = create_pdf(date_str, lesson_goal, st.session_state["report"], st.session_state["transcript"])

    st.subheader("📥 Download Report")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.download_button(
            label="📄 Word (.docx)",
            data=docx_bytes,
            file_name=f"session_report_{date_str}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            use_container_width=True
        )
    with col2:
        st.download_button(
            label="📕 PDF (.pdf)",
            data=pdf_bytes,
            file_name=f"session_report_{date_str}.pdf",
            mime="application/pdf",
            use_container_width=True
        )
    with col3:
        st.download_button(
            label="📝 Markdown (.md)",
            data=full_md,
            file_name=f"session_report_{date_str}.md",
            mime="text/markdown",
            use_container_width=True
        )
