"""MediAI - public healthcare education chatbot (Streamlit UI)."""
import os
import subprocess
import sys
import uuid
import streamlit as st
import config as cfg
import database as db
from ai_service import generate_reply, split_followups, AIError
from safety import is_emergency, EMERGENCY_NOTICE, validate_input, rate_limit_message
from reminders import render_reminders
from tts import speak
st.set_page_config(page_title="MediAI", page_icon="🩺", layout="wide")


@st.cache_resource
def _boot():
    db.init()
    db.purge(cfg.RETENTION_DAYS)
    return True


_boot()
ss = st.session_state
ss.setdefault("sid", uuid.uuid4().hex)
ss.setdefault("chat_id", None)
ss.setdefault("messages", [])
ss.setdefault("followups", [])
ss.setdefault("times", [])
ss.setdefault("upk", 0)          # changes after sending, which clears the attach widgets
ss.setdefault("last_atts", [])   # attachments of the latest message (used by Regenerate)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _toggle_live():
    """Start or stop the hands-free voice mode (robot.py) when the switch is flipped."""
    p = ss.get("robot_proc")
    if ss.get("live_on"):
        if p is None or p.poll() is not None:
            ss.robot_proc = subprocess.Popen(
                [sys.executable, "robot.py"], cwd=BASE_DIR,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    else:
        if p is not None and p.poll() is None:
            p.terminate()
        ss.robot_proc = None


st.markdown("""
<style>
.block-container{max-width:860px;padding-top:2rem}
.hero{text-align:center;margin:2.5rem 0 1rem}
.hero h1{font-size:2.6rem;margin:0;color:#1E88E5}
.hero p{font-size:1.1rem;opacity:.8;margin:.3rem 0 0}
.stButton>button{border-radius:12px}
</style>""", unsafe_allow_html=True)

CARDS = ["What is diabetes?", "How does the human heart work?",
         "What are common dengue symptoms?", "How can I improve my sleep?"]
MAX_MB = 5
MIMES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp",
         "pdf": "application/pdf", "txt": "text/plain", "wav": "audio/wav"}


def reset_chat():
    ss.chat_id, ss.messages, ss.followups, ss.last_atts = None, [], [], []


def to_markdown():
    lines = ["# MediAI conversation", ""]
    for m in ss.messages:
        lines += [f"**{'You' if m['role'] == 'user' else 'MediAI'}:**", "", m["content"], ""]
    lines.append("_Educational information only; not medical advice._")
    return "\n".join(lines)


with st.sidebar:
    st.markdown("## 🩺 MediAI")
    st.caption("Your Intelligent Healthcare Assistant")
    if st.button("➕ New chat", use_container_width=True):
        reset_chat()
        st.rerun()
    st.toggle("🔊 Read answers aloud", key="tts_on")
    if cfg.ENABLE_LOCAL_ROBOT:
        st.toggle("🎙️ Live voice mode", key="live_on", on_change=_toggle_live,
                  help="Desktop-only hands-free microphone and speaker mode.")
        if ss.get("live_on"):
            _p = ss.get("robot_proc")
            if _p is not None and _p.poll() is not None:
                st.warning("Voice mode stopped unexpectedly. Check the terminal for the error, "
                           "then turn the switch off and on again.")
            else:
                st.caption("🎤 Listening... speak your question. Turn the switch off to stop.")
    else:
        st.caption("🎤 To ask by voice, use the Voice question uploader below. "
                   "Hands-free microphone mode is available only in the local desktop setup.")
    for c in db.list_chats(ss.sid):
        a, b = st.columns([5, 1])
        if a.button(c["title"], key="o" + c["id"], use_container_width=True):
            ss.chat_id, ss.messages, ss.followups, ss.last_atts = c["id"], db.load(c["id"]), [], []
            st.rerun()
        if b.button("🗑", key="d" + c["id"], help="Delete this chat"):
            db.delete_chat(c["id"])
            if ss.chat_id == c["id"]:
                reset_chat()
            st.rerun()
    if ss.messages:
        st.divider()
        st.download_button("⬇️ Download conversation", to_markdown(), "mediai-chat.md",
                           "text/markdown", use_container_width=True)
        if st.button("🧹 Clear conversation", use_container_width=True):
            db.clear_msgs(ss.chat_id)
            ss.messages, ss.followups = [], []
            st.rerun()
    st.divider()
    st.caption("Chats are stored under an anonymous ID and deleted after "
               f"{cfg.RETENTION_DAYS} days. Don't share names, phone numbers or addresses.")

prompt = st.chat_input("Ask a health question in English or বাংলা…")
if not prompt:
    prompt = ss.pop("pending", None)
regen = ss.pop("regen", False)
if regen and ss.messages and ss.messages[-1]["role"] == "assistant":
    db.pop_last(ss.chat_id)
    ss.messages.pop()
    ss.followups = []

if not ss.messages and not prompt:
    st.markdown('<div class="hero"><h1>🩺 MediAI</h1><p>Your Intelligent Healthcare Assistant</p></div>',
                unsafe_allow_html=True)
    st.info("Hello! Welcome to MediAI. I'm your AI healthcare assistant. Ask me any general "
            "health-related question, and I'll do my best to help you understand it.")
    cols = st.columns(2)
    for i, q in enumerate(CARDS):
        if cols[i % 2].button(q, key=f"card{i}", use_container_width=True):
            ss.pending = q
            st.rerun()

for i, m in enumerate(ss.messages):
    with st.chat_message(m["role"], avatar="🩺" if m["role"] == "assistant" else None):
        st.markdown(m["content"])
        if m["role"] == "assistant":
            with st.popover("📋 Copy"):
                st.code(m["content"], language=None, wrap_lines=True)  # hover the code box to copy
            # Voice output: only for the newest answer, and only once
            if i == len(ss.messages) - 1 and ss.pop("speak_now", False) and ss.get("tts_on"):
                try:
                    st.audio(speak(m["content"]), format="audio/mp3", autoplay=True)
                except Exception:
                    st.caption("🔇 Audio unavailable right now.")

# ---- Attachments: image, file, voice ----
with st.expander("📎 Attach an image, a file or a voice question (optional)"):
    st.caption("Images and voice are sent to Groq for analysis/transcription; PDF and TXT text is extracted locally. Attachments are not saved by MediAI. "
               "Do not upload anything showing your name, phone number or address. Max 5 MB each. "
               "The attachment is used for the next message only.")
    img = st.file_uploader("🖼️ Image (PNG, JPG, WEBP)", type=["png", "jpg", "jpeg", "webp"], key=f"img{ss.upk}")
    doc = st.file_uploader("📄 File (PDF or TXT)", type=["pdf", "txt"], key=f"doc{ss.upk}")
    voice = st.audio_input("🎤 Voice question", key=f"voice{ss.upk}")

atts, names = [], []
for f in (img, doc, voice):
    if f is None:
        continue
    data = f.getvalue()
    if len(data) > MAX_MB * 1024 * 1024:
        st.error(f"'{f.name}' is larger than {MAX_MB} MB. Please remove it and choose a smaller file.")
        st.stop()
    ext = f.name.rsplit(".", 1)[-1].lower() if "." in f.name else "wav"
    atts.append((data, MIMES.get(ext) or getattr(f, "type", None) or "application/octet-stream"))
    names.append(f.name)

if atts and not prompt:
    if st.button("📨 Send attachment now", type="primary"):
        prompt = ("Please help me understand the attached item(s). "
                  "If there is a voice recording, answer the question spoken in it.")

generating = bool(prompt) or regen
if not generating and ss.messages and ss.messages[-1]["role"] == "assistant":
    if st.button("🔄 Regenerate response"):
        ss.regen = True
        st.rerun()
    for j, q in enumerate(ss.followups):
        if st.button(f"💬 {q}", key=f"fu{j}"):
            ss.pending = q
            st.rerun()

if prompt:
    err = validate_input(prompt)
    if err:
        st.warning(err)
        st.stop()
    if ss.chat_id is None:
        ss.chat_id = db.new_chat(ss.sid, prompt.strip()[:40])
    shown = prompt + (f"\n\n📎 Attached: {', '.join(names)}" if names else "")
    ss.last_atts = atts
    ss.messages.append({"role": "user", "content": shown})
    db.add_msg(ss.chat_id, "user", shown)
    with st.chat_message("user"):
        st.markdown(shown)

if generating and ss.messages:
    last_user = next(m["content"] for m in reversed(ss.messages) if m["role"] == "user")
    emergency = is_emergency(last_user)
    blocked = rate_limit_message(ss.times, db.usage_today())
    if blocked:
        st.warning(blocked)
        if emergency:
            st.error(EMERGENCY_NOTICE)
    else:
        with st.chat_message("assistant", avatar="🩺"):
            try:
                with st.spinner("MediAI is thinking…"):
                    raw = generate_reply(ss.messages, ss.last_atts)
                db.bump_usage()
            except AIError as e:
                raw = None
                st.error(str(e))
                if emergency:
                    st.error(EMERGENCY_NOTICE)
        if raw:
            text, ss.followups = split_followups(raw)
            if emergency:
                text = EMERGENCY_NOTICE + "\n\n" + text
            ss.messages.append({"role": "assistant", "content": text})
            ss.speak_now = True   # tells the display loop to read this new answer aloud once
            db.add_msg(ss.chat_id, "assistant", text)
            if prompt and atts:
                ss.upk += 1   # clears the attach boxes after a successful send
            st.rerun()

st.caption("MediAI provides general health education, not diagnosis or treatment. "
           "In an emergency call 999. Always consult a qualified healthcare professional.")
with st.sidebar:
    with st.expander("💊 Medication Reminder"):
        render_reminders()