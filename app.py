import re
import streamlit as st
from groq import Groq
from youtube_transcript_api import YouTubeTranscriptApi

# ---------- Page setup ----------
st.set_page_config(page_title="YouTube Summarizer", page_icon="🎬")
st.title("🎬 YouTube Video Summarizer")

MODEL = "llama-3.3-70b-versatile"   # free Groq model
MAX_CHARS = 24000                   # keeps text within free-tier limits

# ---------- Sidebar: configuration ----------
with st.sidebar:
    st.header("⚙️ Configuration")
    api_key = st.text_input("Enter your Groq API key", type="password")
    st.caption("Get a free key at console.groq.com")

# ---------- Session memory ----------
for key, default in [("content", ""), ("summary", ""), ("chat", [])]:
    if key not in st.session_state:
        st.session_state[key] = default


# ---------- Helper functions ----------
def get_video_id(url):
    """Pull the 11-character video ID out of a YouTube link."""
    match = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url)
    return match.group(1) if match else None


def get_transcript(video_id):
    """Download the video's captions as one block of text."""
    try:
        fetched = YouTubeTranscriptApi().fetch(video_id)   # newer versions
        return " ".join(s.text for s in fetched)
    except AttributeError:
        data = YouTubeTranscriptApi.get_transcript(video_id)  # older versions
        return " ".join(d["text"] for d in data)


def ask_groq(client, messages):
    """Send messages to Groq and return the reply text."""
    response = client.chat.completions.create(
        model=MODEL, messages=messages, temperature=0.3
    )
    return response.choices[0].message.content


# ---------- Input ----------
mode = st.radio("Choose input type", ["YouTube link", "Paste description / text"])

if mode == "YouTube link":
    user_input = st.text_input("Paste the YouTube link")
else:
    user_input = st.text_area("Paste the video description or transcript", height=200)

# ---------- Summarize button ----------
if st.button("Summarize", type="primary"):
    if not api_key:
        st.error("Please enter your Groq API key in the sidebar.")
    elif not user_input.strip():
        st.error("Please provide a link or some text.")
    else:
        try:
            with st.spinner("Working on it..."):
                if mode == "YouTube link":
                    video_id = get_video_id(user_input)
                    if not video_id:
                        st.error("That doesn't look like a valid YouTube link.")
                        st.stop()
                    content = get_transcript(video_id)
                else:
                    content = user_input

                content = content[:MAX_CHARS]
                client = Groq(api_key=api_key)

                prompt = (
                    "Summarize the following video content using exactly these "
                    "three sections with markdown headings:\n"
                    "## Overview\n(2-3 sentences)\n"
                    "## Key Points\n(5-7 bullet points)\n"
                    "## Conclusion\n(2-3 sentences)\n\n"
                    f"CONTENT:\n{content}"
                )
                summary = ask_groq(client, [{"role": "user", "content": prompt}])

                st.session_state.content = content
                st.session_state.summary = summary
                st.session_state.chat = []   # reset chat for new video
        except Exception as e:
            st.error(f"Something went wrong: {e}")
            st.info("If the link fails, switch to 'Paste description / text' and paste the text manually.")

# ---------- Show summary ----------
if st.session_state.summary:
    st.markdown(st.session_state.summary)
    st.divider()
    st.subheader("💬 Ask a follow-up question")

    # Show earlier chat messages
    for msg in st.session_state.chat:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # New question box
    question = st.chat_input("Ask something about the video...")
    if question:
        if not api_key:
            st.error("Please enter your Groq API key in the sidebar.")
        else:
            st.session_state.chat.append({"role": "user", "content": question})
            with st.chat_message("user"):
                st.markdown(question)

            system = (
                "You answer questions about a video using ONLY the content below. "
                "If the answer isn't in it, say so.\n\n"
                f"VIDEO CONTENT:\n{st.session_state.content}"
            )
            messages = [{"role": "system", "content": system}] + st.session_state.chat

            try:
                with st.chat_message("assistant"):
                    with st.spinner("Thinking..."):
                        answer = ask_groq(Groq(api_key=api_key), messages)
                    st.markdown(answer)
                st.session_state.chat.append({"role": "assistant", "content": answer})
            except Exception as e:
                st.error(f"Something went wrong: {e}")
