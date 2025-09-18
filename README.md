# Telegram Message Cleanup Tool

A CLI tool to find and delete your Telegram messages across all chats.

## Quick Setup

1. Install dependencies: `pip install .`
2. Get Telegram API credentials from https://my.telegram.org
3. Create `.env` file:
   ```
   TELEGRAM_API_ID=your_api_id
   TELEGRAM_API_HASH=your_api_hash
   TELEGRAM_PHONE=+your_phone  # optional
   ```

## Usage

### View messages (last 45 days)
```bash
python main.py
```

### Delete messages with keywords
```bash
python main.py --keywords "test,spam" --delete
```

### Custom date range
```bash
python main.py --since 2024-01-01 --until 2024-01-31 --delete
```

### Preview deletion (safe)
```bash
python main.py --dry-run --delete
```

## Options

- `--days N`: Look back N days (default: 45)
- `--since YYYY-MM-DD`: Start date
- `--until YYYY-MM-DD`: End date
- `--keywords "word1,word2"`: Filter by keywords
- `--delete`: Actually delete messages
- `--dry-run`: Show what would be deleted
- `--force`: Skip confirmation (dangerous!)

## ⚠️ Safety

- **Always test with `--dry-run` first**
- **Deletion is permanent**
- **Respects Telegram's 48-hour limit** for non-admins
- **Skips owned channels** automatically
- **Requires confirmation** unless `--force` is used

First run will prompt for phone verification. Session saves automatically.