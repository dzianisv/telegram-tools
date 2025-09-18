import os
from typing import Iterable, Optional, List
from telethon import TelegramClient
from telethon.tl.custom.message import Message
from telethon.tl.types import PeerChannel, PeerChat, PeerUser

API_ID = int(os.getenv("TELEGRAM_API_ID", "0"))
API_HASH = os.getenv("TELEGRAM_API_HASH")
PHONE = os.getenv("TELEGRAM_PHONE")
SESSION_FILE = os.getenv("TELEGRAM_SESSION_FILE", "./tg.session")

class TGClient:
    def __init__(self):
        if not API_ID or not API_HASH:
            raise RuntimeError("TELEGRAM_API_ID / TELEGRAM_API_HASH are required")
        self.client = TelegramClient(SESSION_FILE, API_ID, API_HASH)

    async def connect_and_login(self):
        await self.client.connect()
        if not await self.client.is_user_authorized():
            if not PHONE:
                raise RuntimeError("First login requires TELEGRAM_PHONE set for code prompt")
            await self.client.send_code_request(PHONE)
            code = input("Enter the login code you received: ").strip()
            try:
                await self.client.sign_in(PHONE, code)
            except Exception as e:
                if "SessionPasswordNeededError" in str(e.__class__.__name__):
                    # Two-factor authentication is enabled
                    import getpass
                    password = getpass.getpass("Two-factor authentication is enabled. Enter your password: ")
                    await self.client.sign_in(password=password)
                else:
                    raise
        return self

    async def iter_recent_messages(
        self, usernames: Iterable[str], limit_per_chat: int = 200
    ) -> Iterable[Message]:
        for u in usernames:
            uname = u.strip()
            if not uname:
                continue
            entity = await self.client.get_entity(uname)
            async for m in self.client.iter_messages(entity, limit=limit_per_chat):
                yield m

    @staticmethod
    async def resolve_message_link(msg: Message) -> Optional[str]:
        # Only works if chat has a public @username
        try:
            chat = await msg.get_chat()
            username = getattr(chat, "username", None)
            if username:
                return f"https://t.me/{username}/{msg.id}"
            # For private groups, try to get the chat ID link
            chat_id = getattr(chat, "id", None)
            if chat_id:
                # Return a descriptive link even if not clickable
                return f"private_group:{chat_id}/message:{msg.id}"
            return None
        except Exception:
            return None

    @staticmethod
    async def resolve_author_tme(msg: Message) -> Optional[str]:
        try:
            sender = await msg.get_sender()
            username = getattr(sender, "username", None)
            if username:
                return f"https://t.me/{username}"
            return None
        except Exception:
            return None