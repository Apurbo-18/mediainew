import io
import re
from gtts import gTTS


def speak(text: str) -> bytes:
    # মার্কডাউন চিহ্ন সরিয়ে ফেলি, নাহলে "স্টার স্টার" পড়ে ফেলবে
    clean = re.sub(r"[*#_`>|]", "", text)
    # বাংলা অক্ষর থাকলে বাংলায়, নাহলে ইংরেজিতে
    lang = "bn" if re.search(r"[\u0980-\u09FF]", clean) else "en"
    buf = io.BytesIO()
    gTTS(clean[:1000], lang=lang).write_to_fp(buf)
    return buf.getvalue()