import datetime
import streamlit as st
from openai import OpenAI

# Initialize OpenAI Client
client = OpenAI()

st.set_page_config(page_title="EduAssist - One-on-One Session Analyzer", page_icon="🎓")
st.title("🎓 One-on-One Session Analyzer")
st.markdown("Record or upload a session below. The AI will separate speakers and analyze pedagogy and student understanding.")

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
        "Upload a recording (max 25 MB)",
        type=["mp3", "wav", "m4a", "ogg", "webm"]
    )
    if uploaded_audio is not None:
        audio_source = uploaded_audio

if audio_source is not None:
    st.audio(audio_source)

    with st.spinner("🤖 Processing session... (Transcribing, Separating Speakers, and Analyzing)"):
        try:
            # Step 1: Transcribe audio using Whisper
            raw_transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_source,
                response_format="text"
            )

            # Step 2: Separate Teacher vs. Student dialogue
            diarization_prompt = """
            You are an expert transcription editor for educational sessions.
            Reformat the raw transcript below by separating the speakers into **Teacher:** and **Student:** based on conversational context.
            Keep every word accurate without summarizing or skipping content.
            """
            diarization_response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": diarization_prompt},
                    {"role": "user", "content": f"Raw transcript:\n\n{raw_transcript}"}
                ],
                temperature=0.1
            )
            formatted_transcript = diarization_response.choices[0].message.content

            with st.expander("📝 View Speaker-Separated Transcript"):
                st.markdown(formatted_transcript)

            # Step 3: Analyze pedagogy and student understanding
            analysis_prompt = f"""
            You are an expert educational consultant. Analyze the following one-on-one session transcript based on the teacher's guidelines.
            Lesson Goal: {lesson_goal}
            Analysis Focus:
            {analysis_focus}
            """
            analysis_response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": analysis_prompt},
                    {"role": "user", "content": f"Here is the session transcript:\n\n{formatted_transcript}"}
                ],
                temperature=0.3
            )
            analysis_report = analysis_response.choices[0].message.content

            st.success("✅ Analysis Complete!")
            st.subheader("📊 AI Educational Analysis Report")
            st.markdown(analysis_report)

            # Step 4: Prepare downloadable report
            date_str = datetime.date.today().isoformat()
            full_report = (
                f"# One-on-One Session Report ({date_str})\n\n"
                f"**Lesson Goal:** {lesson_goal}\n\n"
                f"## 📊 AI Educational Analysis\n\n{analysis_report}\n\n"
                f"---\n\n"
                f"## 📝 Session Transcript\n\n{formatted_transcript}\n"
            )

            st.download_button(
                label="📥 Download Full Session Report (.md)",
                data=full_report,
                file_name=f"session_report_{date_str}.md",
                mime="text/markdown"
            )

        except Exception as e:
            st.error(f"An error occurred: {e}")
