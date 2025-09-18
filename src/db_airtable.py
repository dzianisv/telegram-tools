import os
from typing import Dict, Any
from pyairtable import Table
from tenacity import retry, stop_after_attempt, wait_exponential

AIRTABLE_TOKEN = os.getenv("AIRTABLE_TOKEN")
AIRTABLE_BASE_ID = os.getenv("AIRTABLE_BASE_ID")
AIRTABLE_TABLE_NAME = os.getenv("AIRTABLE_TABLE_NAME", "Listings")

def _table() -> Table:
    if not (AIRTABLE_TOKEN and AIRTABLE_BASE_ID and AIRTABLE_TABLE_NAME):
        raise RuntimeError("Airtable env vars missing")
    return Table(AIRTABLE_TOKEN, AIRTABLE_BASE_ID, AIRTABLE_TABLE_NAME)

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
def upsert_listing(item: Dict[str, Any]) -> str:
    """
    Idempotent upsert by (source_chat, source_message_id).
    Creates a computed 'Key' = f"{source_chat}#{source_message_id}".
    """
    tbl = _table()
    key = f"{item.get('source_chat')}#{item.get('source_message_id')}"
    item["Key"] = key

    matches = tbl.all(formula=f"{{Key}} = '{key}'")
    if matches:
        rec_id = matches[0]["id"]
        tbl.update(rec_id, item)
        return rec_id
    rec = tbl.create(item)
    return rec["id"]