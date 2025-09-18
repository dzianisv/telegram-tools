from pydantic import BaseModel, Field
from typing import Optional

class ClassifiedListing(BaseModel):
    country: Optional[str] = Field(None, description="Country name in English, e.g., 'USA'")
    city: Optional[str] = Field(None, description="City or neighborhood, e.g., 'San Mateo'")
    lease_or_rest: Optional[str] = Field(None, description="One of: lease | rest | mixed | unknown")
    start_date: Optional[str] = Field(None, description="ISO 8601 YYYY-MM-DD if start is known")
    end_date: Optional[str] = Field(None, description="ISO 8601 YYYY-MM-DD if end is known")
    rooms: Optional[str] = Field(None, description="Free text or number, e.g., '1 room', '2 bed'")
    price: Optional[str] = Field(None, description="Free text with currency if present")
    message_link: Optional[str] = Field(None, description="t.me/<channel>/<message_id> if resolvable")
    author_tme: Optional[str] = Field(None, description="t.me/<nick> if resolvable")
    raw_excerpt: str = Field(..., description="Short excerpt of the original message")
    source_chat: Optional[str] = Field(None, description="@username of source chat")
    source_message_id: Optional[int] = None