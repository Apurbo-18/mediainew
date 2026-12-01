"""Central configuration. Secrets come from environment variables or Streamlit secrets only."""
import os

# Always load .env from this project's folder, not the terminal's current folder.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")

def _load_project_env():
    """Load this project's .env reliably, even when another env var is set."""
    try:
        from dotenv import load_dotenv
        load_dotenv(dotenv_path=ENV_PATH, override=True)
        return
    except ImportError:
        # Fallback parser so the app can still read .env if python-dotenv
        # was not installed in the interpreter running Streamlit.
        if not os.path.isfile(ENV_PATH):
            return
        try:
            with open(ENV_PATH, "r", encoding="utf-8-sig") as env_file:
                for raw_line in env_file:
                    line = raw_line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    name, value = line.split("=", 1)
                    name = name.strip()
                    value = value.strip().strip('"').strip("'")
                    if name:
                        os.environ[name] = value
        except OSError:
            # api_key() below will provide the normal configuration message.
            return


_load_project_env()


def _get(name, default=""):
    value = os.getenv(name)
    if value is not None and value.strip():
        return value.strip()
    try:
        import streamlit as st
        secret_value = st.secrets.get(name, default)
        if secret_value is not None and str(secret_value).strip():
            return str(secret_value).strip()
    except Exception:
        pass
    return default


def api_key():
    key = _get("GROQ_API_KEY").strip().strip('"').strip("'").strip()
    if not key or key.lower() in {
        "your_groq_api_key_here",
        "gsk_your_actual_key_here",
        "gsk_your_actual_key_goes_here",
    }:
        return ""
    return key


# Groq model IDs. You can override these in .env or Streamlit Secrets.
MODEL = _get("GROQ_MODEL", "openai/gpt-oss-20b")
VISION_MODEL = _get("GROQ_VISION_MODEL", "qwen/qwen3.8-27b")
AUDIO_MODEL = _get("GROQ_AUDIO_MODEL", "whisper-large-v3-turbo")

# Hands-free microphone/speaker mode is desktop-only and disabled by default.
ENABLE_LOCAL_ROBOT = _get("ENABLE_LOCAL_ROBOT", "false").lower() in {"1", "true", "yes", "on"}

MAX_DAILY_REQUESTS = int(_get("MAX_DAILY_REQUESTS", "500"))  # global cost cap
RETENTION_DAYS = int(_get("RETENTION_DAYS", "30"))           # auto-delete old chats
DB_PATH = _get("DB_PATH", "mediai.db")
MAX_INPUT_CHARS = 1500
SESSION_LIMIT = 10          # messages per session...
SESSION_WINDOW_SEC = 600    # ...per 10 minutes
HISTORY_TURNS = 12          # messages sent to the model for context
MAX_ATTACHMENT_TEXT_CHARS = 30000
