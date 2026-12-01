"""MediAI Robot (laptop version): microphone -> MediAI (Groq) -> speaker.

Run from the mediai folder:  python robot.py
Stop with Ctrl + C.
"""
import io
import time
import wave
from collections import deque

import numpy as np
import pygame
import sounddevice as sd

from ai_service import generate_reply, split_followups, AIError
from tts import speak

RATE = 16000                    # audio sample rate
BLOCK = int(RATE * 0.1)         # read the mic in 0.1 second pieces
MAX_SECONDS = 15                # longest question we record
SILENCE_END = 1.2               # seconds of silence that end a question
WAIT_FOR_SPEECH = 10            # give up listening after this many seconds of silence

QUESTION = ("Please answer the health question spoken in the attached voice recording. "
            "Reply in the same language the person spoke.")

pygame.mixer.init()


def rms(block) -> float:
    return float(np.sqrt(np.mean(block.astype(np.float32) ** 2)))


def say(text: str):
    """Speak text through the speaker and wait until it finishes."""
    try:
        mp3 = speak(text)
        pygame.mixer.music.load(io.BytesIO(mp3), "mp3")
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            time.sleep(0.1)
    except Exception as e:
        print("(আওয়াজ বানাতে সমস্যা:", e, ")")


def listen():
    """Record one spoken question. Returns WAV bytes, or None if nobody spoke."""
    pre = deque(maxlen=3)       # keeps the last 0.3 sec so the first word is not cut
    frames, started, quiet = [], False, 0
    t0 = time.time()
    with sd.InputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=BLOCK) as stream:
        # measure the room noise for half a second
        noise = np.mean([rms(stream.read(BLOCK)[0]) for _ in range(5)])
        threshold = max(noise * 3, 400)
        while True:
            block, _ = stream.read(BLOCK)
            level = rms(block)
            if not started:
                pre.append(block)
                if level > threshold:
                    started = True
                    frames = list(pre)
                elif time.time() - t0 > WAIT_FOR_SPEECH:
                    return None
            else:
                frames.append(block)
                quiet = quiet + 1 if level < threshold else 0
                if quiet >= SILENCE_END * 10 or len(frames) >= MAX_SECONDS * 10:
                    break
    if len(frames) < 8:         # too short, probably just a noise
        return None
    audio = np.concatenate(frames)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(audio.tobytes())
    return buf.getvalue()


def main():
    messages = []
    print("🤖 MediAI Robot চালু। বন্ধ করতে Ctrl + C চাপুন।")
    say("আমি মেডিএআই। আমি স্বাস্থ্য নিয়ে সাধারণ তথ্য দিই, ডাক্তারের বিকল্প নই। আপনার প্রশ্ন বলুন।")
    while True:
        print("🎤 শুনছি...")
        wav = listen()
        if wav is None:
            continue
        print("🤔 ভাবছি...")
        messages.append({"role": "user", "content": QUESTION})
        try:
            raw = generate_reply(messages, [(wav, "audio/wav")])
        except AIError as e:
            messages.pop()
            print("❌", e)
            say("দুঃখিত, এখন উত্তর দিতে পারছি না। একটু পরে আবার বলুন।")
            continue
        text, _followups = split_followups(raw)
        messages.append({"role": "assistant", "content": text})
        messages = messages[-8:]    # remember only the last few turns
        print("🩺", text)
        say(text)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n👋 বন্ধ করা হলো।")