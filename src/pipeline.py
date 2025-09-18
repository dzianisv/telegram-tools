import asyncio
import os
from typing import List
from telethon.tl.custom.message import Message

from telegram_client import TGClient
from classifier import to_classified_listing
from db_airtable import upsert_listing
from utils import parse_sources

async def run_pipeline():
    sources = parse_sources(os.getenv("SOURCE_USERNAMES", ""))
    limit = int(os.getenv("SOURCE_LIMIT", "200"))
    if not sources:
        raise RuntimeError("No SOURCE_USERNAMES configured")

    tg = TGClient()
    await tg.connect_and_login()

    async for m in tg.iter_recent_messages(sources, limit_per_chat=limit):
        if not (m.message and m.message.strip()):
            continue

        link = await TGClient.resolve_message_link(m)
        author = await TGClient.resolve_author_tme(m)

        chat = await m.get_chat()
        source_chat = f"@{getattr(chat, 'username', '')}" if getattr(chat, "username", None) else getattr(chat, "title", None)

        classified = to_classified_listing(
            raw_text=m.message,
            message_link=link,
            author_tme=author,
            source_chat=source_chat,
            source_mid=m.id
        )
        # Convert to Airtable row format (flat dict)
        row = classified.model_dump()
        upsert_listing(row)

    await tg.client.disconnect()