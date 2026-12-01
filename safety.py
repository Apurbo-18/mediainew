"""Input validation, rate limiting and emergency detection (a safety net on top of the AI prompt)."""
import time
import config as cfg

EMERGENCY_TERMS = [
    "chest pain", "can't breathe", "cannot breathe", "difficulty breathing", "shortness of breath",
    "unconscious", "seizure", "stroke", "heart attack", "overdose", "suicide", "kill myself",
    "severe bleeding", "poison", "anaphylaxis", "swollen throat", "coughing blood",
    "বুকে ব্যথা", "শ্বাস নিতে পারছি না", "শ্বাসকষ্ট", "অজ্ঞান", "খিঁচুনি", "আত্মহত্যা",
    "বিষ খেয়ে", "অতিরিক্ত রক্তপাত", "স্ট্রোক", "হার্ট অ্যাটাক", "রক্তবমি",
]

EMERGENCY_NOTICE = (
    "🚨 **This may be a medical emergency.** If you or someone near you is in danger, call **999** "
    "now or go to the nearest hospital emergency department. Do not wait for an online answer.\n\n"
    "🚨 **এটি জরুরি অবস্থা হতে পারে।** এখনই **৯৯৯**-এ কল করুন বা নিকটস্থ হাসপাতালের ইমার্জেন্সিতে যান।"
)


def is_emergency(text):
    t = text.lower()
    return any(term in t for term in EMERGENCY_TERMS)


def validate_input(text):
    if not text.strip():
        return "Please type a question."
    if len(text) > cfg.MAX_INPUT_CHARS:
        return f"Your message is too long. Keep it under {cfg.MAX_INPUT_CHARS} characters."
    return None


def rate_limit_message(times, used_today):
    """Return a message if the request must be blocked, else None. Records the request time."""
    now = time.time()
    times[:] = [t for t in times if now - t < cfg.SESSION_WINDOW_SEC]
    if used_today >= cfg.MAX_DAILY_REQUESTS:
        return "MediAI has reached its daily usage limit. Please try again tomorrow."
    if len(times) >= cfg.SESSION_LIMIT:
        return "You are sending messages too quickly. Please wait a few minutes and try again."
    times.append(now)
    return None
