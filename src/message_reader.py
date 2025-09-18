import asyncio
import argparse
from datetime import datetime, timedelta
from typing import List, Tuple
from telethon.tl.custom.message import Message
from telethon.tl.custom.dialog import Dialog
from telethon.tl.types import PeerUser, PeerChat, PeerChannel, ChannelParticipantAdmin, ChannelParticipantCreator
from telethon.tl.types import User, Chat, Channel


from telegram_client import TGClient


async def get_all_dialogs(tg_client: TGClient) -> List[Dialog]:
    """Get all dialogs (chats) the user has participated in."""
    dialogs = []
    async for dialog in tg_client.client.iter_dialogs():
        dialogs.append(dialog)
    return dialogs


async def is_owned_channel(tg_client: TGClient, dialog: Dialog) -> bool:
    """Check if a dialog is a channel owned by the user."""
    try:
        # Only check for channels
        if not isinstance(dialog.entity, PeerChannel):
            return False

        # Get the channel entity
        channel = await tg_client.client.get_entity(dialog.entity)

        # Simple check: try to get admin rights by attempting to get participants
        # If we can get participants, we likely have admin rights
        try:
            # Try to get a small number of participants - this often requires admin rights
            participants = await tg_client.client.get_participants(channel, limit=1)
            # If we get here without an exception, we likely have admin rights
            return True
        except Exception as e:
            # If we get an exception, we probably don't have admin rights
            if "rights" in str(e).lower() or "permission" in str(e).lower() or "forbidden" in str(e).lower():
                return False
            # For other errors, assume we don't have rights to be safe
            return False

    except Exception as e:
        # If we can't check permissions, assume it's not owned to be safe
        print(f"Could not check ownership for {dialog.name}: {e}")
        return False


async def is_admin_in_chat(tg_client: TGClient, entity) -> bool:
    """Check if the user has admin rights in the chat/channel."""
    try:
        # Use the simpler get_participant method which works for both channels and chats
        participant = await tg_client.client.get_participant(entity, 'me')
        # Check if the user is an admin or creator
        return isinstance(participant.participant, (ChannelParticipantAdmin, ChannelParticipantCreator))

    except Exception as e:
        # If we can't check, assume no admin rights
        return False


async def iter_user_messages_last_45_days(tg_client: TGClient) -> List[Message]:
    """Iterate over all messages sent by the user in the last 45 days across all chats."""
    dialogs = await get_all_dialogs(tg_client)
    user_messages = []
    cutoff_date = datetime.now() - timedelta(days=45)

    for dialog in dialogs:
        try:
            # Get messages from this chat
            async for message in tg_client.client.iter_messages(
                dialog.entity,
                from_user='me',  # Only messages from the current user
                offset_date=cutoff_date
            ):
                if message.date >= cutoff_date:
                    user_messages.append(message)
                else:
                    break  # Messages are in reverse chronological order
        except Exception as e:
            print(f"Error processing dialog {dialog.name}: {e}")
            continue

    # Sort messages by date (oldest first)
    user_messages.sort(key=lambda m: m.date)
    return user_messages


async def print_message_summary(message: Message, include_text: bool = False):
    """Print a summary of a message."""
    try:
        chat = await message.get_chat()
        if chat:
            chat_name = getattr(chat, 'username', None) or getattr(chat, 'title', None) or f"Chat ID: {getattr(chat, 'id', 'unknown')}"
        else:
            chat_name = "Unknown Chat"

        print(f"Date: {message.date}")
        print(f"Chat: {chat_name}")
        print(f"Message ID: {message.id}")

        if include_text and message.message:
            print(f"Text: {message.message[:200]}{'...' if len(message.message) > 200 else ''}")

        link = await TGClient.resolve_message_link(message)
        if link:
            print(f"Link: {link}")

        print("-" * 50)
    except Exception as e:
        print(f"Error processing message {message.id}: {e}")


async def can_delete_message(message: Message, tg_client: TGClient = None) -> Tuple[bool, str]:
    """Check if a message can be deleted and return reason if not."""
    try:
        chat = await message.get_chat()
        if not chat:
            return False, "Cannot determine chat type"

        # For private chats, we can always delete our own messages
        if isinstance(chat, User):
            return True, ""

        # For groups and channels, deletion depends on admin status and message age
        if isinstance(chat, (Chat, Channel)):
            # Check if user has admin rights (no time limit for admins)
            try:
                if tg_client and await is_admin_in_chat(tg_client, chat):
                    return True, "Can delete as admin (no time limit)"
            except Exception:
                pass  # Fall back to time-based check

            # Check if message is too old (Telegram's 48-hour limit for non-admins)
            if message.date:
                message_date = message.date.replace(tzinfo=None) if message.date.tzinfo else message.date
                time_diff = datetime.now() - message_date
                if time_diff.total_seconds() > 48 * 3600:  # 48 hours
                    return False, "Message is older than 48 hours (need admin rights or recent message)"
            else:
                return False, "Message has no date"

            # For non-admins, we attempt deletion within 48 hours
            return True, "Will attempt deletion (message within 48 hours)"

        return False, "Unknown chat type"

    except Exception as e:
        return False, f"Error checking deletion capability: {e}"


async def delete_message(tg_client: TGClient, message: Message, revoke: bool = True) -> Tuple[bool, str]:
    """Delete a message. Returns (success, error_message)."""
    try:
        chat = await message.get_chat()
        if not chat:
            return False, "Cannot determine chat"

        # Use telethon's delete_messages method
        await tg_client.client.delete_messages(chat, [message.id], revoke=revoke)
        return True, ""

    except Exception as e:
        error_msg = str(e)
        if "MESSAGE_DELETE_FORBIDDEN" in error_msg:
            return False, "Cannot delete this message (permission denied)"
        elif "MESSAGE_TOO_OLD" in error_msg:
            return False, "Message is too old to delete"
        else:
            return False, f"Deletion failed: {error_msg}"


async def confirm_deletion(message_count: int, cutoff_date: datetime, end_date: datetime) -> bool:
    """Ask user to confirm deletion of messages."""
    print(f"\n⚠️  WARNING: You are about to delete {message_count} messages from {cutoff_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')}!")
    print("This action cannot be undone.")
    print("Messages will be deleted for both you and the recipients where possible.")

    while True:
        response = input("\nAre you sure you want to proceed? (yes/no): ").strip().lower()
        if response in ['yes', 'y']:
            return True
        elif response in ['no', 'n']:
            return False
        else:
            print("Please answer 'yes' or 'no'.")


async def delete_messages_batch(tg_client: TGClient, messages: List[Message], revoke: bool = True) -> Tuple[int, int]:
    """Delete a batch of messages. Returns (successful_deletions, failed_deletions)."""
    successful = 0
    failed = 0

    print(f"\nStarting deletion of {len(messages)} messages...")

    for i, message in enumerate(messages, 1):
            try:
                chat = await message.get_chat()
                chat_name = getattr(chat, 'username', None) or getattr(chat, 'title', None) or f"Chat ID: {getattr(chat, 'id', 'unknown')}"

                print(f"[{i}/{len(messages)}] Deleting message from {chat_name} (ID: {message.id})")

                # Print message content before deleting
                if message.message:
                    content_preview = message.message[:100] + "..." if len(message.message) > 100 else message.message
                    print(f"  📝 Content: {content_preview}")
                else:
                    print("  📝 Content: [No text content]")

                success, error_msg = await delete_message(tg_client, message, revoke)

                if success:
                    print("  ✅ Deleted successfully")
                    successful += 1
                else:
                    print(f"  ❌ Failed: {error_msg}")
                    failed += 1

                # Small delay to avoid rate limiting
                await asyncio.sleep(0.5)

            except Exception as e:
                print(f"  ❌ Unexpected error: {e}")
                failed += 1

    return successful, failed


async def main():
    parser = argparse.ArgumentParser(description="Read and optionally delete user's messages in custom date ranges (always skips owned channels)")
    parser.add_argument("--include-text", action="store_true", help="Include message text in output")
    parser.add_argument("--days", type=int, default=45, help="Number of days to look back (default: 45)")
    parser.add_argument("--since", type=str, help="Start date in YYYY-MM-DD format (default: 1 month ago)")
    parser.add_argument("--until", type=str, help="End date in YYYY-MM-DD format (default: today)")
    parser.add_argument("--keywords", type=str, help="Comma-separated list of keywords to filter messages (default: cleanup all messages)")
    parser.add_argument("--count-only", action="store_true", help="Only count messages, don't print details")
    parser.add_argument("--delete", action="store_true", help="Delete the found messages")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be deleted without actually deleting")
    parser.add_argument("--force", action="store_true", help="Skip confirmation prompts (use with caution)")
    parser.add_argument("--debug", action="store_true", help="Show detailed debug information")

    args = parser.parse_args()

    # Safety check: don't allow force without explicit delete
    if args.force and not args.delete:
        parser.error("--force can only be used with --delete")

    # Parse keywords if provided (comma-separated)
    if args.keywords:
        keywords = [kw.strip() for kw in args.keywords.split(',') if kw.strip()]
    else:
        keywords = None  # No keyword filtering, delete all messages

    # Parse custom dates if provided (default: 1 month ago to today)
    today = datetime.now().replace(hour=23, minute=59, second=59, microsecond=0, tzinfo=None)
    one_month_ago = (datetime.now() - timedelta(days=30)).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)

    cutoff_date = one_month_ago
    end_date = today

    if args.since:
        try:
            cutoff_date = datetime.strptime(args.since, "%Y-%m-%d").replace(tzinfo=None)
        except ValueError:
            parser.error(f"Invalid date format for --since: {args.since}. Use YYYY-MM-DD format.")

    if args.until:
        try:
            end_date = datetime.strptime(args.until, "%Y-%m-%d").replace(tzinfo=None)
        except ValueError:
            parser.error(f"Invalid date format for --until: {args.until}. Use YYYY-MM-DD format.")

    # Validate date range
    if cutoff_date >= end_date:
        parser.error("--since date must be before --until date")

    tg = TGClient()
    await tg.connect_and_login()

    try:
        if keywords:
            print(f"Fetching messages containing '{', '.join(keywords)}' that you sent from {cutoff_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')}...")
        else:
            print(f"Fetching all messages sent by you from {cutoff_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')}...")

        # Get all dialogs first
        dialogs = await get_all_dialogs(tg)
        print(f"Found {len(dialogs)} chats")

        if args.debug:
            print(f"\n🔍 Debug Information:")
            print(f"  📅 Cutoff date: {cutoff_date}")
            print(f"  📂 Total chats found: {len(dialogs)}")
            print("\n  📋 All chats:")
            for i, dialog in enumerate(dialogs, 1):
                chat_name = getattr(dialog.entity, 'username', None) or getattr(dialog.entity, 'title', None) or f"Chat ID: {getattr(dialog.entity, 'id', 'unknown')}"
                chat_type = type(dialog.entity).__name__
                print(f"    {i}. {chat_name} ({chat_type})")
            print()

        user_messages = []
        skipped_channels = 0
        processed_chats = 0

        for dialog in dialogs:
            try:
                chat_name = getattr(dialog.entity, 'username', None) or getattr(dialog.entity, 'title', None) or f"Chat ID: {getattr(dialog.entity, 'id', 'unknown')}"

                # Always skip owned channels
                if await is_owned_channel(tg, dialog):
                    print(f"⏭️  Skipping owned channel: {chat_name}")
                    skipped_channels += 1
                    continue

                print(f"Processing chat: {chat_name}")
                processed_chats += 1
                messages_found_in_chat = 0
                total_date_filter_messages = 0

                # Get messages from this chat
                async for message in tg.client.iter_messages(
                    dialog.entity,
                    from_user='me',  # Only messages from the current user
                    offset_date=cutoff_date
                ):
                    if message.date:
                        # Make message.date offset-naive for comparison
                        message_date = message.date.replace(tzinfo=None) if message.date.tzinfo else message.date
                        if message_date >= cutoff_date and message_date <= end_date:
                            total_date_filter_messages += 1
                            # Debug: print message content if debug is enabled
                            if args.debug:
                                print(f"      Debug: Message {message.id} text: '{message.message[:100]}...'")
                            # Filter messages containing specific keywords if provided
                            if keywords is None or (message.message and any(kw.lower() in message.message.lower() for kw in keywords)):
                                user_messages.append(message)
                                messages_found_in_chat += 1
                        else:
                            break  # Messages are in reverse chronological order

                if messages_found_in_chat > 0:
                    print(f"  📝 Found {messages_found_in_chat} matching messages in this chat")
                elif total_date_filter_messages > 0:
                    print(f"  📅 Found {total_date_filter_messages} messages since cutoff but none match keywords")
                # If no messages pass date filter, no print statement - keeps output clean

            except Exception as e:
                print(f"❌ Error processing dialog {dialog.name}: {e}")
                continue

        print(f"\n📊 Processing Summary:")
        print(f"  📂 Total chats found: {len(dialogs)}")
        print(f"  ⏭️  Owned channels skipped: {skipped_channels}")
        print(f"  🔍 Chats processed: {processed_chats}")
        print(f"  📝 Total messages found: {len(user_messages)}")

        # Sort messages by date (oldest first)
        user_messages.sort(key=lambda m: m.date.replace(tzinfo=None) if m.date and m.date.tzinfo else (m.date if m.date else datetime.min))

        print(f"\nFound {len(user_messages)} messages sent by you from {cutoff_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')}")

        # Check if the specific chat "Мужской чат" was found
        target_chat = "Мужской чат"
        target_found = any(target_chat in (getattr(dialog.entity, 'username', '') or getattr(dialog.entity, 'title', '') or '')
                          for dialog in dialogs)
        if target_found:
            print(f"✅ Found target chat '{target_chat}' in your dialogs")
        else:
            print(f"❌ Target chat '{target_chat}' not found in your dialogs")

        if not user_messages:
            print("No messages found to process.")
            return

        # Handle deletion logic
        if args.delete or args.dry_run:
            print("\nAnalyzing messages for deletion capability...")

            deletable_messages = []
            non_deletable_messages = []

            for message in user_messages:
                can_delete, reason = await can_delete_message(message, tg)
                if can_delete:
                    deletable_messages.append(message)
                else:
                    non_deletable_messages.append(message)
                    if args.dry_run:
                        print(f"Cannot delete message ID {message.id}: {reason}")

            print(f"\nDeletable messages: {len(deletable_messages)}")
            print(f"Non-deletable messages: {len(non_deletable_messages)}")

            if args.dry_run:
                print("\nDRY RUN - Would delete the following messages:")
                for message in deletable_messages:
                    await print_message_summary(message, include_text=args.include_text)
                return

            if not deletable_messages:
                print("No messages can be deleted.")
                return

            # Confirm deletion only if not explicitly using --delete or --force
            if not (args.delete or args.force):
                if not await confirm_deletion(len(deletable_messages), cutoff_date, end_date):
                    print("Deletion cancelled.")
                    return

            # Perform deletion
            successful, failed = await delete_messages_batch(tg, deletable_messages, revoke=True)

            print("\nDeletion Summary:")
            print(f"  ✅ Successfully deleted: {successful}")
            print(f"  ❌ Failed to delete: {failed}")
            print(f"  📊 Total processed: {successful + failed}")

            if non_deletable_messages:
                print(f"  ⏭️  Skipped (non-deletable): {len(non_deletable_messages)}")

        elif args.count_only:
            return

        else:
            # Print message details
            for message in user_messages:
                await print_message_summary(message, include_text=args.include_text)

    finally:
        tg.client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
