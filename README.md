# Telegram-Voice-Helper - Your voice-activated AI assistant right in Telegram 🤖
A Telegram chatbot in the form of a voice assistant, with ChatGPT and Google TTS integration – no keys required. No complicated chat setup required.

## Screenshots
![](images/image.png)

## Features
- Text-generation and audio-transcription by ChatGPT and Google TTS.
- User's audio and text prompt support.
- Image-generation with <code>/image</code> command (powered by flux)
- No-auth required (<a href="https://github.com/xtekky/gpt4free">powered by g4f</a>)

## Prerequisites
- Python 3.12+
- A <a href="https://core.telegram.org/bots#6-botfather">Telegram-bot api</a> (from <code>@BotFather</code>)
- An <code>ffmpeg</code> package (available with <code>apt</code> and <code>homebrew</code>)

## Getting started
### Installing packages and building
1. Clone GitHub repository:
```shell
git clone https://github.com/arven338/Telegram-Voice-Helper.git 
cd Telegram-Voice-Helper
```
2. Install python3-librares from <code>requirements.txt</code>:
```shell
pip install -r requirements.txt
```
   And install <code>ffmpeg</code> from package manager:

   **apt** (Debian & Ubuntu & Mint):
   ```bash
   sudo apt install ffmpeg -y
   ```
   **homebrew** (macOS):
   ```shell
   brew install ffmpeg
   ```
3. Add <code>TELEGRAM_BOT_TOKEN</code> in **.env**:
```shell
export TELEGRAM_BOT_TOKEN=your_bot_token
```
4. Start Telegram-Bot:
   
   **Linux & macOS**
   ```shell
   python3 bot.py
   ```
   **Windows**
   ```shell
   python bot.py
   ```

## Disclamer
This project created **only for personally use!**