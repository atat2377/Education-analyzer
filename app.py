import streamlit as st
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
audio_value = st.audio_input("Record your session")

if audio_value is not None:
    st.audio(audio_value)
    
    with st.spinner("🤖 Processing session... (Transcribing and Analyzing)"):
        try:
            # Step A: Transcribe the audio directly from memory using Whisper
            transcript_text = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_value,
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
