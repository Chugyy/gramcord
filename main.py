#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Discord Auto-Corrector Bot
Automatically corrects grammar and spelling in your Discord messages using OpenAI
"""

import os
import json
import discum
import requests
from openai import OpenAI
from dotenv import load_dotenv
from datetime import datetime

# Load environment variables
load_dotenv()

DISCORD_TOKEN = os.getenv('TOKEN_DISCORD')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
CHAT_HISTORY_FILE = "history.json"
MAX_HISTORY_MESSAGES = 10

def load_chat_history():
    """Load chat history from JSON file"""
    try:
        if os.path.exists(CHAT_HISTORY_FILE):
            with open(CHAT_HISTORY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    except Exception as e:
        print(f"⚠️ Error loading chat history: {e}")
        return {}

def save_chat_history(history):
    """Save chat history to JSON file"""
    try:
        with open(CHAT_HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"⚠️ Error saving chat history: {e}")

def add_message_to_history(history, channel_id, content, timestamp):
    """Add a message to channel history, keeping only last MAX_HISTORY_MESSAGES"""
    if channel_id not in history:
        history[channel_id] = []

    history[channel_id].append({
        "content": content,
        "timestamp": timestamp
    })

    # Keep only last MAX_HISTORY_MESSAGES messages
    if len(history[channel_id]) > MAX_HISTORY_MESSAGES:
        history[channel_id] = history[channel_id][-MAX_HISTORY_MESSAGES:]

    return history

def get_user_id(token):
    """Get user ID from Discord API"""
    try:
        headers = {
            'Authorization': token,
            'Content-Type': 'application/json'
        }
        response = requests.get('https://discord.com/api/v9/users/@me', headers=headers)

        if response.status_code == 200:
            user_data = response.json()
            return user_data['id'], user_data['username']
        else:
            print(f"❌ API Error: {response.status_code}")
            return None, None
    except Exception as e:
        print(f"❌ Error: {e}")
        return None, None

def correct_text(text, chat_context=None):
    """Correct text using OpenAI API with optional chat context"""
    try:
        client = OpenAI(api_key=OPENAI_API_KEY)

        # Build system prompt with context instructions
        system_prompt = "Tu es un correcteur orthographique et grammatical. Corrige les fautes d'orthographe et de grammaire sans changer le fond ni la forme du message. Retourne uniquement le texte corrigé, sans commentaire. Fait en sorte que les acronymes évidents soit rallongés (Dcp = Ducoup, dacc = D'accord, mrc = merci, stp = s'il te plaît, etc.)"

        if chat_context and len(chat_context) > 0:
            system_prompt += "\n\nTu as accès au contexte des derniers messages de cette conversation pour mieux comprendre le contexte et fournir une correction appropriée."

        # Build messages array
        messages = [{"role": "system", "content": system_prompt}]

        # Add chat context if available
        if chat_context and len(chat_context) > 0:
            context_text = "Contexte des messages précédents dans cette conversation:\n"
            for msg in chat_context:
                context_text += f"- {msg['content']}\n"
            messages.append({"role": "user", "content": context_text})

        # Add current message to correct
        messages.append({
            "role": "user",
            "content": f"Message à corriger: {text}"
        })

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            temperature=0.3,
            max_tokens=500
        )

        corrected = response.choices[0].message.content.strip()
        return corrected
    except Exception as e:
        print(f"⚠️ OpenAI Error: {e}")
        return None

def main():
    print("╔═══════════════════════════════════════╗")
    print("║   Discord Auto-Corrector (OpenAI)    ║")
    print("╚═══════════════════════════════════════╝\n")

    # Check tokens
    if not DISCORD_TOKEN or DISCORD_TOKEN == "your_discord_token_here":
        print("❌ ERROR: Configure DISCORD_TOKEN in .env file")
        return

    if not OPENAI_API_KEY or OPENAI_API_KEY == "your_openai_api_key_here":
        print("❌ ERROR: Configure OPENAI_API_KEY in .env file")
        return

    # Get user info
    print("🔄 Fetching user info...")
    user_id, username = get_user_id(DISCORD_TOKEN)

    if not user_id:
        print("❌ Invalid Discord token")
        return

    print(f"✅ Connected as {username}")
    print(f"🤖 Auto-correction enabled\n")
    print("=" * 50)

    # Initialize Discord bot
    bot = discum.Client(token=DISCORD_TOKEN, log=False)
    correction_count = 0

    # Load chat history
    chat_history = load_chat_history()
    print("📚 Chat history loaded\n")

    @bot.gateway.command
    def auto_correct(resp):
        nonlocal correction_count, chat_history

        if resp.event.message:
            try:
                m = resp.parsed.auto()
                author_id = m['author']['id']

                # Only correct YOUR messages
                if author_id == user_id:
                    content = m.get('content', '').strip()

                    # Skip empty messages or commands
                    if not content or content.startswith('/'):
                        return

                    message_id = m['id']
                    channel_id = m['channel_id']
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                    # Get chat context for this channel
                    context = chat_history.get(channel_id, [])

                    # Correct text with context
                    corrected = correct_text(content, chat_context=context)

                    if corrected and corrected != content:
                        correction_count += 1

                        # Edit message on Discord
                        try:
                            edit_url = f"https://discord.com/api/v9/channels/{channel_id}/messages/{message_id}"
                            headers = {
                                'Authorization': DISCORD_TOKEN,
                                'Content-Type': 'application/json'
                            }
                            payload = {'content': corrected}

                            edit_response = requests.patch(edit_url, headers=headers, json=payload)

                            if edit_response.status_code == 200:
                                display_time = datetime.now().strftime("%H:%M:%S")
                                print(f"\n✏️  [{display_time}] Correction #{correction_count}")
                                print(f"❌ Before: {content[:80]}{'...' if len(content) > 80 else ''}")
                                print(f"✅ After:  {corrected[:80]}{'...' if len(corrected) > 80 else ''}")
                                print("-" * 50)

                                # Add corrected message to history
                                chat_history = add_message_to_history(chat_history, channel_id, corrected, timestamp)
                                save_chat_history(chat_history)
                            else:
                                print(f"⚠️ Edit failed: {edit_response.status_code}")

                        except Exception as e:
                            print(f"⚠️ Edit error: {e}")
                    else:
                        # No correction needed, but still add to history for context
                        if corrected:
                            chat_history = add_message_to_history(chat_history, channel_id, content, timestamp)
                            save_chat_history(chat_history)

            except Exception as e:
                print(f"⚠️ Processing error: {e}")

    # Run bot
    print("🚀 Bot running... Send a message to test!")
    print("=" * 50 + "\n")

    try:
        bot.gateway.run(auto_reconnect=True)
    except KeyboardInterrupt:
        print(f"\n\n🛑 Bot stopped")
        print(f"📊 Total corrections: {correction_count}")

if __name__ == "__main__":
    main()
