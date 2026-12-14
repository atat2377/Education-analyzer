import datetime
import os
import tempfile
import streamlit as st
from google import genai

# Initialize Gemini Client (automatically reads GEMINI_API_KEY from Streamlit Secrets)
client = genai.Client()

st.set_page_config(page_title="EduAssist - One-on-One Session Analyzer", page_icon="🎓")
st.title("🎓 One-on-One Session Analyzer")
st.markdown("Record or upload a session below. Gemini will separate speakers and analyze pedagogy and student understanding.")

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
                # Save Streamlit UploadedFile temporarily so Gemini Files API can upload it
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
                   model="gemini-3.5-flash-lite"
 ,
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

                # Store in session_state so clicking Download doesn't re-run the API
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
    full_report = (
        f"# One-on-One Session Report ({date_str})\n\n"
        f"**Lesson Goal:** {lesson_goal}\n\n"
        f"## 📊 AI Educational Analysis\n\n{st.session_state['report']}\n\n"
        f"---\n\n"
        f"## 📝 Session Transcript\n\n{st.session_state['transcript']}\n"
    )

    st.download_button(
        label="📥 Download Full Session Report (.md)",
        data=full_report,
        file_name=f"session_report_{date_str}.md",
        mime="text/markdown"
    )
