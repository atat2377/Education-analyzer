import datetime
import os
import tempfile
import time
import streamlit as st
from google import genai
from exporters import create_docx, create_pdf

client = genai.Client()

st.set_page_config(page_title="EduAssist - One-on-One Session Analyzer", page_icon="🎓")
st.title("🎓 One-on-One Session Analyzer")
st.markdown("Record or upload a session below. Gemini will detect the subject, separate speakers, and analyze pedagogy.")

MODELS_TO_TRY = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]

def generate_with_retry(contents):
    last_error = None
    for model_name in MODELS_TO_TRY:
        for attempt in range(3):
            try:
                return client.models.generate_content(
                    model=model_name,
                    contents=contents
                )
            except Exception as e:
                last_error = e
                err_str = str(e)
                if "503" in err_str or "UNAVAILABLE" in err_str or "429" in err_str:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise e
    raise last_error

# Sidebar
st.sidebar.header("🛠️ Teacher Instructions")
report_language = st.sidebar.selectbox(
    "Report Language / لغة التقرير",
    options=["English", "Arabic (العربية)"],
    index=0
)
lesson_goal = st.sidebar.text_input(
    "Lesson Topic / Goal (Optional)",
    value="",
    placeholder="Leave blank to auto-detect from audio..."
)
analysis_focus = st.sidebar.text_area(
    "What should the AI look for?",
    value="- Identify specific concepts the student struggled with.\n- Did the teacher ask open-ended questions or rush to give answers?\n- List 3 recommendations for the next session."
)

# Audio Input
st.subheader("🎤 Session Audio")
tab_record, tab_upload = st.tabs(["🎙️ Record Live", "📁 Upload Audio File"])

audio_source = None
with tab_record:
    recorded_audio = st.audio_input("Record your session")
    if recorded_audio is not None:
        audio_source = recorded_audio

with tab_upload:
    uploaded_audio = st.file_uploader("Upload a recording", type=["mp3", "wav", "m4a", "ogg", "webm"])
    if uploaded_audio is not None:
        audio_source = uploaded_audio

if audio_source is not None:
    st.audio(audio_source)

    if st.button("🚀 Analyze Session", type="primary"):
        with st.spinner("🤖 Processing 50-minute session with Gemini (this may take 1–2 minutes)..."):
            tmp_path = None
            uploaded_file = None
            try:
                suffix = os.path.splitext(audio_source.name)[1] or ".wav"
                with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_file:
                    tmp_file.write(audio_source.getvalue())
                    tmp_path = tmp_file.name

                uploaded_file = client.files.upload(file=tmp_path)

                diarization_prompt = """
                You are an expert transcription editor for educational sessions.
                Transcribe this audio word-for-word in the exact language(s) spoken (such as Arabic, English, French, or code-switched speech).
                Separate the speakers into **Teacher:** and **Student:** based on their voices and conversational context.
                Keep every word accurate without translating, summarizing, or skipping content.
                """
                transcript_response = generate_with_retry([diarization_prompt, uploaded_file])
                formatted_transcript = transcript_response.text

                target_lang = "Arabic" if "Arabic" in report_language else "English"

                if lesson_goal.strip():
                    detected_topic = lesson_goal.strip()
                else:
                    topic_prompt = (
                        f"Identify the academic subject and specific lesson topic/goal from this tutoring transcript. "
                        f"Reply in {target_lang} with a single concise phrase only (e.g., 'Mathematics: Long Division' or 'الرياضيات: القسمة المطولة').\n\n"
                        f"Transcript:\n{formatted_transcript}"
                    )
                    topic_response = generate_with_retry(topic_prompt)
                    detected_topic = topic_response.text.strip()

                analysis_prompt = f"""
                You are an expert educational consultant. Analyze the following one-on-one session transcript based on the teacher's guidelines.
                Write the entire analysis report in {target_lang}.
                Detected Subject & Lesson Goal: {detected_topic}
                Analysis Focus:
                {analysis_focus}

                Session Transcript:
                {formatted_transcript}
                """
                analysis_response = generate_with_retry(analysis_prompt)
                analysis_report = analysis_response.text

                st.session_state["transcript"] = formatted_transcript
                st.session_state["report"] = analysis_report
                st.session_state["detected_topic"] = detected_topic
                st.session_state["is_arabic"] = (target_lang == "Arabic")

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
    final_topic = st.session_state.get("detected_topic", "General Lesson")

    with st.expander("📝 View Speaker-Separated Transcript"):
        st.markdown(st.session_state["transcript"])

    st.success(f"✅ Analysis Complete! | **Detected Topic:** {final_topic}")
    st.subheader("📊 AI Educational Analysis Report")
    st.markdown(st.session_state["report"])

    date_str = datetime.date.today().isoformat()
    is_arabic = st.session_state.get("is_arabic", False)

    full_md = (
        f"# One-on-One Session Report ({date_str})\n\n"
        f"**Subject & Lesson Goal:** {final_topic}\n\n"
        f"## 📊 AI Educational Analysis\n\n{st.session_state['report']}\n\n"
        f"---\n\n"
        f"## 📝 Session Transcript\n\n{st.session_state['transcript']}\n"
    )
    docx_bytes = create_docx(date_str, final_topic, st.session_state["report"], st.session_state["transcript"], is_arabic)
    pdf_bytes = create_pdf(date_str, final_topic, st.session_state["report"], st.session_state["transcript"])

    st.subheader("📥 Download Report")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.download_button("📄 Word (.docx)", docx_bytes, f"session_report_{date_str}.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", use_container_width=True)
    with col2:
        st.download_button("📕 PDF (.pdf)", pdf_bytes, f"session_report_{date_str}.pdf", "application/pdf", use_container_width=True)
    with col3:
        st.download_button("📝 Markdown (.md)", full_md, f"session_report_{date_str}.md", "text/markdown", use_container_width=True)
