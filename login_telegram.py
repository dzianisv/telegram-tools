#!/usr/bin/env python
"""
Interactive login script for Telegram.
Run this first to create the session file.
"""
import asyncio
import os
import sys
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# Add src to path
sys.path.insert(0, 'src')

from telethon import TelegramClient
import getpass

API_ID = int(os.getenv("TELEGRAM_API_ID", "0"))
API_HASH = os.getenv("TELEGRAM_API_HASH")
PHONE = os.getenv("TELEGRAM_PHONE")
SESSION_FILE = os.getenv("TELEGRAM_SESSION_FILE", "./tg.session")

async def login():
    """Interactive login to create session file"""
    
    print("=" * 60)
    print("Telegram Login")
    print("=" * 60)
    
    if not API_ID or not API_HASH:
        print("❌ Missing TELEGRAM_API_ID or TELEGRAM_API_HASH in .env")
        return
    
    print(f"API ID: {API_ID}")
    print(f"API Hash: {API_HASH[:10]}...")
    print(f"Session file: {SESSION_FILE}")
    
    client = TelegramClient(SESSION_FILE, API_ID, API_HASH)
    
    await client.connect()
    
    if await client.is_user_authorized():
        print("\n✅ Already logged in!")
        me = await client.get_me()
        print(f"Logged in as: {me.first_name} {me.last_name or ''}")
        print(f"Username: @{me.username}" if me.username else "No username")
        print(f"Phone: {me.phone}")
    else:
        print("\n📱 Need to login...")
        
        if not PHONE:
            phone = input("Enter your phone number (with country code, e.g., +1234567890): ").strip()
        else:
            phone = PHONE
            print(f"Using phone: {phone}")
        
        await client.send_code_request(phone)
        
        print("\n📨 Code sent to your Telegram app!")
        code = input("Enter the login code: ").strip()
        
        try:
            await client.sign_in(phone, code)
            print("✅ Logged in successfully!")
        except Exception as e:
            if "SessionPasswordNeededError" in str(e.__class__.__name__):
                print("\n🔒 Two-factor authentication is enabled")
                
                # Allow multiple password attempts
                max_attempts = 3
                for attempt in range(max_attempts):
                    password = getpass.getpass(f"Enter your 2FA password (attempt {attempt + 1}/{max_attempts}): ")
                    try:
                        await client.sign_in(password=password)
                        print("✅ Logged in successfully with 2FA!")
                        break
                    except Exception as pass_error:
                        if "PasswordHashInvalidError" in str(pass_error.__class__.__name__):
                            if attempt < max_attempts - 1:
                                print("❌ Incorrect password. Please try again.")
                            else:
                                print("❌ Too many incorrect attempts.")
                                raise
                        else:
                            print(f"❌ Error: {pass_error}")
                            raise
            else:
                print(f"❌ Login failed: {e}")
                raise
        
        me = await client.get_me()
        print(f"\nLogged in as: {me.first_name} {me.last_name or ''}")
        print(f"Username: @{me.username}" if me.username else "No username")
    
    await client.disconnect()
    print("\n✅ Session saved to:", SESSION_FILE)
    print("You can now run test_telegram_group.py without logging in again!")

if __name__ == "__main__":
    asyncio.run(login())