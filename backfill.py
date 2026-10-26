"""
backfill.py — One-time historical channel data import.

Uses the Telegram *Client* API (Telethon) to iterate over every post in
the channel and populate the same SQLite database that main.py uses.

Run once:
    py backfill.py

The script is interactive on first run — Telethon will ask for your phone
number and a login code sent to your Telegram app.  After that it caches
the session locally (backfill.session) so you won't be prompted again.

It is safe to re-run: existing rows are updated via UPSERT, never
duplicated.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.tl.types import (
    MessageMediaDocument,
    MessageMediaGeo,
    MessageMediaContact,
    MessageMediaPhoto,
    MessageMediaPoll,
    MessageMediaWebPage,
)

import database as db

# ── Logging ──────────────────────────────────────────────────────────────────

logging.basicConfig(
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ── Configuration ────────────────────────────────────────────────────────────

load_dotenv()

API_ID: int = int(os.environ["API_ID"])
API_HASH: str = os.environ["API_HASH"]
CHANNEL_USERNAME: str = os.environ["CHANNEL_USERNAME"]

# Telethon session file (stores login credentials locally).
SESSION_NAME = "backfill"


# ── Helpers ──────────────────────────────────────────────────────────────────

def _detect_media_type(message) -> str:
    """Map a Telethon Message's media to a type string matching main.py."""
    media = message.media
    if media is None:
        return "text"
    if isinstance(media, MessageMediaPhoto):
        return "photo"
    if isinstance(media, MessageMediaDocument):
        doc = media.document
        if doc:
            for attr in doc.attributes:
                cls_name = type(attr).__name__
                if cls_name == "DocumentAttributeVideo":
                    # Distinguish GIFs (animated) from regular videos.
                    if getattr(attr, "round_message", False):
                        return "video_note"
                    return "video"
                if cls_name == "DocumentAttributeAnimated":
                    return "animation"
                if cls_name == "DocumentAttributeAudio":
                    if getattr(attr, "voice", False):
                        return "voice"
                    return "audio"
                if cls_name == "DocumentAttributeSticker":
                    return "sticker"
        return "document"
    if isinstance(media, MessageMediaPoll):
        return "poll"
    if isinstance(media, MessageMediaGeo):
        return "location"
    if isinstance(media, MessageMediaContact):
        return "contact"
    if isinstance(media, MessageMediaWebPage):
        # A URL preview is still a text post.
        return "text"
    return "other"


def _sum_reactions(message) -> int:
    """Return the total reaction count from a Telethon Message."""
    if not message.reactions or not message.reactions.results:
        return 0
    return sum(r.count for r in message.reactions.results)


# ── Main backfill logic ─────────────────────────────────────────────────────

async def backfill() -> None:
    """Iterate over the entire channel history and populate the database."""
    db.init_db()

    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.start()

    entity = await client.get_entity(CHANNEL_USERNAME)
    logger.info("Connected to channel: %s (ID: %s)", entity.title, entity.id)

    count = 0
    async for message in client.iter_messages(entity):
        # Skip service messages (joins, pins, etc.) that have no content.
        if message.action is not None:
            continue

        post_type = _detect_media_type(message)
        views = message.views or 0
        reactions = _sum_reactions(message)
        date = message.date

        db.upsert_post(
            message_id=message.id,
            date=date,
            post_type=post_type,
            views=views,
            reactions=reactions,
        )
        count += 1

        if count % 100 == 0:
            logger.info("  … processed %s posts so far", count)

    await client.disconnect()
    logger.info("Backfill complete — %s posts imported.", count)


# ── Entry point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    asyncio.run(backfill())
