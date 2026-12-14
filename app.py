import streamlit as st
from audio_recorder_streamlit import audio_recorder
from openai import OpenAI

# Initialize OpenAI Client
client = OpenAI()

st.set_page_config(page_title="EduAssist - One-on-One Session Analyzer", page_icon="🎓")
st.title("🎓 One-on-One Session Analyzer")
st.markdown("Record your session below. The AI will transcribe and analyze the pedagogy and student understanding.")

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

st.subheader("🎤 Session Recording")
st.write("Click the mic icon to start recording, and click it again to stop.")

audio_data = audio_recorder(
    text="Click to record",
    recording_text="Recording... Click again to stop",
    neutral_color="#2b5c8f",
    recording_color="#e63946"
)

if audio_data is not None:
    st.audio(audio_data, format="audio/wav")
    
    temp_filename = "temp_session.wav"
    with open(temp_filename, "wb") as f:
        f.write(audio_data)
        
    with st.spinner("🤖 Processing session... (Transcribing and Analyzing)"):
        try:
            # Step A: Transcribe the audio file using Whisper
            with open(temp_filename, "rb") as audio_file:
                transcript_text = client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    response_format="text"
                )
            
            with st.expander("📝 View Full Session Transcript"):
                st.write(transcript_text)
                
            # Step B: Analyze the transcript text using GPT-4o-mini
            system_prompt = f"""
            You are an expert educational consultant. Analyze the following session transcript based on the teacher's guidelines.
            Lesson Goal: {lesson_goal}
            Analysis Focus:
            {analysis_focus}
            """
            
            analysis_response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Here is the transcript:\n\n{transcript_text}"}
                ],
                temperature=0.3
            )
            
            st.success("✅ Analysis Complete!")
            st.subheader("📊 AI Educational Analysis Report")
            st.markdown(analysis_response.choices[0].message.content)
            
        except Exception as e:
            st.error(f"An error occurred: {e}")
