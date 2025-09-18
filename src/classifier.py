import os
import re
from typing import Optional, Dict, Any
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from datetime import datetime
import dateparser

from schemas import ClassifiedListing

GENAI_MODEL = os.getenv("GENAI_MODEL", "gemini-2.5-flash")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")

class ListingSchema(BaseModel):
    country: Optional[str] = Field(None)
    city: Optional[str] = Field(None)
    lease_or_rest: Optional[str] = Field(None, description="lease | rest | mixed | unknown")
    start_date: Optional[str] = Field(None, description="YYYY-MM-DD")
    end_date: Optional[str] = Field(None, description="YYYY-MM-DD")
    rooms: Optional[str] = Field(None)
    price: Optional[str] = Field(None)

parser = PydanticOutputParser(pydantic_object=ListingSchema)

SYSTEM = """You are an expert housing message normalizer for multilingual texts (Ukrainian, Russian, English).
Today's date is 2025-08-25 for reference.

CRITICAL - Output MUST follow the JSON schema exactly:
- country: Country name in English (e.g., "USA", "Ukraine")
- city: City name in English (e.g., "New York City", "San Francisco", "Kyiv")
- lease_or_rest: One of: "lease" | "rest" | "mixed" | "unknown"
- start_date: ISO format "YYYY-MM-DD" or null
- end_date: ISO format "YYYY-MM-DD" or null  
- rooms: Text description (e.g., "studio", "1 bed", "2 rooms")
- price: Price with currency if mentioned

DATE EXTRACTION RULES:
- "Sept 8" or "September 8" → "2025-09-08" (use current year 2025)
- "For 1 month" starting Sept 8 → start: "2025-09-08", end: "2025-10-08"
- "For 2 weeks" starting Aug 18 → start: "2025-08-18", end: "2025-09-01"
- "August 8-15" → start: "2025-08-08", end: "2025-08-15"
- "з 31 липня до 9 серпня" → start: "2025-07-31", end: "2025-08-09"
- Always calculate end_date when duration is given (1 month, 2 weeks, etc.)

LOCATION NORMALIZATION:
- NYC, New York → "New York City"
- SF, Bay Area → "San Francisco"
- СФ → "San Francisco"
- Київ → "Kyiv"

LEASE VS REST:
- 'lease': long-term, monthly, roommate search (помісячно, довготривало)
- 'rest': temporary, sublet, vacation, specific dates, house-sitting (на тиждень, відпустка)
- If specific dates or duration mentioned (like "Sept 8 for 1 month") → 'rest'

Common terms:
- Ukrainian/Russian: кімната=room, квартира=apartment, будинок=house, місяць=month, тиждень=week
- Months: січень=Jan, лютий=Feb, березень=Mar, квітень=Apr, травень=May, червень=Jun, липень=Jul, серпень=Aug, вересень=Sep, жовтень=Oct, листопад=Nov, грудень=Dec"""

USER_TMPL = """Message:
\"\"\"{text}\"\"\""""

def _default_date_norm(s: Optional[str]) -> Optional[str]:
    if not s:
        return None
    # Handle dates that might include year already
    dt = dateparser.parse(s, languages=["uk","ru","en"], settings={
        'PREFER_DATES_FROM': 'future',
        'RELATIVE_BASE': datetime(2025, 8, 25)
    })
    if not dt:
        return None
    return dt.date().isoformat()

def classify_text(text: str) -> ListingSchema:
    if not GOOGLE_API_KEY:
        # Developer-friendly fallback so tests can run without the key
        return ListingSchema(
            country=None, city=None, lease_or_rest="unknown",
            start_date=None, end_date=None, rooms=None, price=None
        )

    model = ChatGoogleGenerativeAI(model=GENAI_MODEL, api_key=GOOGLE_API_KEY)
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM),
        ("human", USER_TMPL)
    ])
    chain = prompt | model | parser
    result: ListingSchema = chain.invoke({"text": text})

    # Extra safety: normalize dates via dateparser if model returned free text like "Aug 8"
    result.start_date = _default_date_norm(result.start_date) or result.start_date
    result.end_date = _default_date_norm(result.end_date) or result.end_date
    return result

def to_classified_listing(raw_text: str, message_link: Optional[str],
                          author_tme: Optional[str], source_chat: Optional[str],
                          source_mid: Optional[int]) -> ClassifiedListing:
    r = classify_text(raw_text)
    excerpt = raw_text.strip()
    if len(excerpt) > 200:
        excerpt = excerpt[:197] + "…"
    return ClassifiedListing(
        country=r.country,
        city=r.city,
        lease_or_rest=(r.lease_or_rest or "unknown"),
        start_date=r.start_date,
        end_date=r.end_date,
        rooms=r.rooms,
        price=r.price,
        message_link=message_link,
        author_tme=author_tme.replace("https://", "").replace("http://", "") if author_tme else None,
        raw_excerpt=excerpt,
        source_chat=source_chat,
        source_message_id=source_mid,
    )