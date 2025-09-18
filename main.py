#!/usr/bin/env python3
"""
Runner script for the message reader CLI tool.
Make sure to set your Telegram API credentials in environment variables or .env file.
"""

import sys
import os

# Add src to path so we can import our modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from message_reader import main
import asyncio

if __name__ == "__main__":
    asyncio.run(main())