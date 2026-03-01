#!/usr/bin/env python3
import os
import io
import logging
import tempfile
import base64

import telebot
import speech_recognition as sr
from gtts import gTTS
from pydub import AudioSegment
import g4f
from g4f.client import Client as G4FClient
from g4f.client import ClientFactory

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
G4F_CLIENT = G4FClient()
# G4F_IMAGE_CLIENT = ClientFactory.create_client('default')

# g4f model to use (change as needed)
G4F_MODEL   = g4f.models.gpt_4
# Text-to-Image model
IMAGE_MODEL = "flux"
# Vision model
VISION_MODEL = "gpt-4o"
# Speech recognition language (BCP-47)
SPEECH_LANG = "en-US"
# TTS language
TTS_LANG    = "en"
# Whether the bot also replies with a voice message
REPLY_VOICE = True
# Whether the bot also replies with text
REPLY_TEXT  = True

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger(__name__)

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="Markdown")

# Per-user conversation history for multi-turn dialogue
user_histories: dict = {}

def ogg_to_wav(ogg_bytes: bytes) -> bytes:
    """Convert Telegram's OGG/OPUS voice bytes to PCM WAV bytes."""
    audio = AudioSegment.from_file(io.BytesIO(ogg_bytes), format="ogg")
    wav_io = io.BytesIO()
    audio.export(wav_io, format="wav")
    return wav_io.getvalue()


def transcribe(wav_bytes: bytes, language: str = SPEECH_LANG) -> str:
    """Convert WAV audio bytes to text using Google Speech Recognition (free tier)."""
    recognizer = sr.Recognizer()
    with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
        audio = recognizer.record(source)
    try:
        return recognizer.recognize_google(audio, language=language)
    except sr.UnknownValueError:
        return ""
    except sr.RequestError as e:
        log.error("Speech recognition error: %s", e)
        return ""


def ask_gpt(user_id: int, user_message: str) -> str:
    """Send message to g4f and return the AI response, keeping conversation history."""
    history = user_histories.setdefault(user_id, [
        {
            "role": "system",
            "content": (
                "You are a helpful, friendly voice assistant inside Telegram. "
                "Keep answers concise and natural-sounding since they will be "
                "read aloud. Avoid markdown, bullet lists, or special characters."
            ),
        }
    ])
    history.append({"role": "user", "content": user_message})

    try:
        response = g4f.ChatCompletion.create(
            model=G4F_MODEL,
            messages=history,
        )
        reply = response if isinstance(response, str) else str(response)
    except Exception as e:
        log.error("g4f error: %s", e)
        reply = "Sorry, I could not reach the AI service right now. Please try again."

    history.append({"role": "assistant", "content": reply})

    # Trim history to last 20 turns to avoid token overflow
    if len(history) > 21:  # system prompt + 20 messages
        user_histories[user_id] = [history[0]] + history[-20:]

    return reply


def text_to_voice_bytes(text: str, lang: str = TTS_LANG) -> bytes:
    """Convert text to OGG voice bytes via gTTS."""
    tts = gTTS(text=text, lang=lang)
    mp3_io = io.BytesIO()
    tts.write_to_fp(mp3_io)
    mp3_io.seek(0)
    # Convert MP3 to OGG/OPUS so Telegram shows it as a voice note
    audio = AudioSegment.from_file(mp3_io, format="mp3")
    ogg_io = io.BytesIO()
    audio.export(ogg_io, format="ogg", codec="libopus")
    return ogg_io.getvalue()


def send_reply(chat_id: int, reply_text: str):
    """Send the AI reply as text and/or voice based on config."""
    # if REPLY_TEXT:
        # bot.send_message(chat_id, reply_text)

    if REPLY_VOICE:
        try:
            voice_bytes = text_to_voice_bytes(reply_text)
            bot.send_voice(chat_id, voice_bytes, caption=reply_text)
        except Exception as e:
            log.error("TTS error: %s", e)
            if not REPLY_TEXT:
                bot.send_message(chat_id, reply_text)

def generate_image(prompt: str) -> bytes | None:
    """
    Generate an image from a text prompt via g4f Flux.
    Returns raw image bytes, or None on failure.
    """
    try:
        response = G4F_CLIENT.images.generate(
            model=IMAGE_MODEL,
            prompt=prompt,
            response_format="b64_json",
        )
        b64_data = response.data[0].b64_json
        return base64.b64decode(b64_data)
    except Exception as e:
        log.error("Image generation error: %s", e)
        return None


def generate_image_caption(prompt: str) -> str:
    """Ask GPT-4 to write a vivid, short caption for the generated image."""
    try:
        messages = [
            {
                "role": "system",
                "content": (
                    "You write short, vivid, engaging captions for AI-generated artwork. "
                    "Max 2 sentences. Be creative and poetic."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Write a caption for an AI-generated image created from this prompt:\n\"{prompt}\""
                ),
            },
        ]
        response = g4f.ChatCompletion.create(model=G4F_MODEL, messages=messages)
        return response if isinstance(response, str) else str(response)
    except Exception as e:
        log.error("Caption generation error: %s", e)
        return prompt  # Fallback: use the original prompt

@bot.message_handler(commands=["start"])
def cmd_start(message):
    name = message.from_user.first_name or "there"
    bot.send_message(
        message.chat.id,
        f"👋 Hello, {name}! I'm your AI voice assistant.\n\n"
        "🎤 Send me a voice message and I'll reply in both text and voice.\n"
        "💬 Or just type your question!\n\n"
        "Commands:\n"
        "/start  — Show this message\n"
        "/reset  — Clear conversation history\n"
        "/help   — Tips and usage\n",
        "/image  – Image Generation"
    )


@bot.message_handler(commands=["reset"])
def cmd_reset(message):
    user_histories.pop(message.from_user.id, None)
    bot.send_message(message.chat.id, "🔄 Conversation history cleared. Fresh start!")


@bot.message_handler(commands=["help"])
def cmd_help(message):
    bot.send_message(
        message.chat.id,
        "🤖 Voice Assistant Help\n\n"
        "• Send a voice message — I transcribe it and reply with voice + text.\n"
        "• Send a text message — I reply with text (and voice if enabled).\n"
        "• I remember the last 10 exchanges for context.\n"
        "• Use /reset to start a fresh conversation.\n"
        "• Use /image to generate images.\n\n"
        "Powered by: g4f (GPT-4) + Google Speech Recognition + gTTS",
    )

@bot.message_handler(commands=["image"])
def cmd_image(message):
    chat_id = message.chat.id
    parts   = message.text.split(maxsplit=1)
    prompt  = parts[1].strip() if len(parts) > 1 else ""

    if not prompt:
        bot.send_message(
            chat_id,
            "✏️ Please provide a prompt after the command.\n"
            "Example: `/image a dragon flying over a castle at sunset`",
        )
        return

    wait_msg = bot.send_message(chat_id, "🎨 Generating your image, please wait…")
    bot.send_chat_action(chat_id, "upload_photo")

    # 1. Generate image bytes
    image_bytes = generate_image(prompt)
    if image_bytes is None:
        bot.edit_message_text(
            "❌ Image generation failed. Please try a different prompt.",
            chat_id,
            wait_msg.message_id,
        )
        return

    # 2. Generate AI caption for the image
    caption     = generate_image_caption(prompt)
    full_caption = f"🎨 *{prompt}*\n\n_{caption}_"

    # 3. Send photo with caption
    bot.delete_message(chat_id, wait_msg.message_id)
    bot.send_photo(
        chat_id,
        photo=io.BytesIO(image_bytes),
        caption=full_caption[:1024],
    )
    log.info("Image sent [prompt: %.60s]", prompt)

# ─────────────────────────────────────────────
#  VOICE MESSAGE HANDLER
# ─────────────────────────────────────────────

@bot.message_handler(content_types=["voice"])
def handle_voice(message):
    chat_id = message.chat.id
    user_id = message.from_user.id

    # 1. Download voice file
    bot.send_chat_action(chat_id, "typing")
    file_info = bot.get_file(message.voice.file_id)
    ogg_bytes = bot.download_file(file_info.file_path)

    # 2. Convert OGG to WAV
    try:
        wav_bytes = ogg_to_wav(ogg_bytes)
    except Exception as e:
        log.error("Audio conversion error: %s", e)
        bot.send_message(chat_id, "❌ Could not process the audio file.")
        return

    # 3. Transcribe
    transcript = transcribe(wav_bytes)
    if not transcript:
        bot.send_message(
            chat_id,
            "🔇 Sorry, I couldn't understand the audio. "
            "Please speak clearly and try again."
        )
        return

    log.info("Transcribed [user %s]: %s", user_id, transcript)
    bot.send_message(chat_id, f"🎤 You said: {transcript}")

    # 4. Get AI reply
    bot.send_chat_action(chat_id, "typing")
    reply = ask_gpt(user_id, transcript)
    log.info("AI reply [user %s]: %s", user_id, reply[:80])

    # 5. Send reply
    send_reply(chat_id, reply)

@bot.message_handler(content_types=["text"])
def handle_text(message):
    chat_id = message.chat.id
    user_id = message.from_user.id
    text    = message.text.strip()

    if not text:
        return

    bot.send_chat_action(chat_id, "record_audio")
    reply = ask_gpt(user_id, text)
    log.info("AI reply [user %s]: %s", user_id, reply[:80])
    send_reply(chat_id, reply)

if __name__ == "__main__":
    if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("⚠️  Set your Telegram bot token in BOT_TOKEN or TELEGRAM_BOT_TOKEN env var!")
    else:
        print("The version: 28.02.2026")
        log.info("🚀 Bot is running... Press Ctrl+C to stop.")
        bot.infinity_polling(timeout=30, long_polling_timeout=30)
