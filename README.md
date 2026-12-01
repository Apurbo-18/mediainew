# MediAI – Your Intelligent Healthcare Assistant

Groq-powered healthcare education chatbot (Python + Streamlit + SQLite). Bengali and English.
**Educational only – not diagnosis or treatment.**

## AI provider

This project uses **Groq** only; the old Gemini integration has been removed.

- Text chat: `openai/gpt-oss-20b`
- Image understanding: `qwen/qwen3.8-27b`
- Voice transcription: `whisper-large-v3-turbo`

The model IDs can be changed in `.env` or Streamlit Secrets. The image model is separate because the regular chat model is not used for image input.

## Run on Windows (VS Code)

1. Install Python 3.11+ and VS Code for the desktop app.
2. Create a Groq API key from <https://console.groq.com/keys>.
3. Open the project folder in VS Code → Terminal → New Terminal (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

If PowerShell blocks activation, run:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

4. Open the `.env` file in the project root and replace `your_groq_api_key_here` with your real Groq API key:

```env
GROQ_API_KEY=gsk_your_actual_key_goes_here
GROQ_MODEL=openai/gpt-oss-20b
GROQ_VISION_MODEL=qwen/qwen3.8-27b
GROQ_AUDIO_MODEL=whisper-large-v3-turbo
```

5. Save `.env`, then run:

```powershell
streamlit run app.py
```

The app opens at <http://localhost:8501>. Restart Streamlit after changing `.env`.

## Where exactly to put the Groq API key

**For your laptop/local project:** paste the key only after `GROQ_API_KEY=` in the `.env` file, which is in the same folder as `app.py`.

**For Streamlit Community Cloud:** open your app → Settings → Secrets, then add:

```toml
GROQ_API_KEY = "gsk_your_actual_key_goes_here"
GROQ_MODEL = "openai/gpt-oss-20b"
GROQ_VISION_MODEL = "qwen/qwen3.8-27b"
GROQ_AUDIO_MODEL = "whisper-large-v3-turbo"
MAX_DAILY_REQUESTS = "300"
```

Never paste the key into `app.py`, `ai_service.py`, GitHub, screenshots, or chat messages. `.env` is ignored by Git.

## Attachments and voice

- Images are sent to the Groq vision model.
- Voice questions are transcribed with Groq Whisper, then the transcript is sent to the text model.
- PDF and TXT attachments are processed locally; only extracted text is sent to Groq. PDFs that contain only scanned images need to be uploaded as page images instead.
- TTS (reading answers aloud) continues to use the existing `gTTS` package.


### Optional desktop hands-free robot mode

`robot.py` uses your own computer microphone and speaker. It is not suitable for Streamlit Community Cloud, because the cloud server cannot access a visitor's local microphone or speakers. The hosted app instead supports voice questions through the built-in **Voice question** uploader.

To enable hands-free mode on a local Windows desktop only:

1. Use Python 3.11 or 3.12.
2. Install the optional packages with `pip install -r requirements-robot.txt`.
3. Set `ENABLE_LOCAL_ROBOT=true` in your local `.env` file.
4. Restart Streamlit.

Do not add `ENABLE_LOCAL_ROBOT=true` to Streamlit Cloud Secrets.

## Deploy publicly (Streamlit Community Cloud)

1. Push the project to GitHub (`.env` and `*.db` are git-ignored; never upload your API key).
2. Go to <https://share.streamlit.io> → New app → select your repo, branch, and `app.py`.
3. Add the Streamlit Secrets shown above, then deploy.
4. Keep an eye on your Groq usage and rate limits in the Groq Console.

## Cost, abuse and privacy controls

- The API key stays server-side in `.env` or Streamlit Secrets; the browser never receives it.
- Limits: 10 messages / 10 min per session, `MAX_DAILY_REQUESTS` for the whole site, 1500 characters per message.
- Set usage/spend limits where available in your Groq Console account. Session limits are basic; a determined attacker can open new sessions.
- No user accounts. Chats use an anonymous ID and are auto-deleted after `RETENTION_DAYS`. Users can delete chats.
- Chat history is per browser session: refreshing the page starts a new anonymous session.

## Testing checklist

- [ ] App starts and the welcome page appears
- [ ] English question gets an English answer; Bengali question gets a Bengali answer
- [ ] Follow-up question uses earlier context
- [ ] Image upload uses the vision model
- [ ] TXT/PDF upload works (selectable text in PDF)
- [ ] Voice question is transcribed and answered
- [ ] Chest pain / breathing difficulty shows the 999 warning
- [ ] Wrong/missing key shows a friendly error (no crash, no key shown)
- [ ] Send 11 messages quickly → rate-limit message
- [ ] Phone browser layout; dark/light via Streamlit settings
- [ ] Search the repo/page source for your API key: it must appear nowhere except `.env`/Secrets
