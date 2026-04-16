# backend/routers/discord.py
"""
Helper endpoints the web app uses to integrate with Discord:

  - GET /discord/install-url           → one-click bot install URL
  - GET /discord/guilds                → guilds the bot is in
  - GET /discord/guilds/{id}/channels  → text channels in a guild
  - POST /discord/channels/{id}/send   → post a message as the bot (internal)

All calls to Discord's REST API use the bot token from config.
"""
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException

from config import settings

router = APIRouter(prefix="/discord", tags=["discord"])

DISCORD_API = "https://discord.com/api/v10"

# Permissions bitmask needed for slash-command + embed flow.
#   Send Messages (0x800)         = 2048
#   Embed Links (0x4000)          = 16384
#   Read Message History (0x10000)= 65536
#   Add Reactions (0x40)          = 64
#   Create Public Threads (0x800000000)
#   Send Messages In Threads (0x4000000000)
# We union to a single integer that Discord understands.
BOT_PERMISSIONS = 2048 + 16384 + 65536 + 64 + 34359738368 + 274877906944


def _auth_headers() -> dict[str, str]:
    if not settings.DISCORD_BOT_TOKEN:
        raise HTTPException(
            status_code=500,
            detail="DISCORD_BOT_TOKEN not configured on the backend",
        )
    return {
        "Authorization": f"Bot {settings.DISCORD_BOT_TOKEN}",
        "Content-Type": "application/json",
    }


@router.get("/install-url")
async def install_url():
    """
    Returns the one-click URL the web app shows as 'Install HiveMind bot in
    your server'. Discord then walks the user through server-owner approval.
    """
    if not settings.DISCORD_CLIENT_ID:
        raise HTTPException(
            status_code=500, detail="DISCORD_CLIENT_ID not configured"
        )
    params = {
        "client_id": settings.DISCORD_CLIENT_ID,
        "scope": "bot applications.commands",
        "permissions": str(BOT_PERMISSIONS),
    }
    return {"url": f"https://discord.com/oauth2/authorize?{urlencode(params)}"}


@router.get("/guilds")
async def list_bot_guilds() -> list[dict[str, Any]]:
    """List guilds (servers) the bot is currently a member of."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(f"{DISCORD_API}/users/@me/guilds", headers=_auth_headers())
    if r.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Discord API: {r.text}")
    guilds = r.json()
    return [
        {
            "id": g["id"],
            "name": g["name"],
            "icon": g.get("icon"),
        }
        for g in guilds
    ]


@router.get("/guilds/{guild_id}/channels")
async def list_guild_channels(guild_id: str) -> list[dict[str, Any]]:
    """
    List text channels in a guild. Returns id, name, and whether the channel
    already has an active conversation binding (populated by the conversations
    router when it calls this — here we just return Discord's view).
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(
            f"{DISCORD_API}/guilds/{guild_id}/channels", headers=_auth_headers()
        )
    if r.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Discord API: {r.text}")
    channels = r.json()
    # type 0 = GUILD_TEXT, type 5 = GUILD_ANNOUNCEMENT — keep only those
    return [
        {
            "id": c["id"],
            "name": c["name"],
            "position": c.get("position", 0),
            "parent_id": c.get("parent_id"),
        }
        for c in channels
        if c.get("type") in (0, 5)
    ]


async def post_message(channel_id: str, content: str) -> dict:
    """
    Post a plain message into a channel via Discord's REST API using the bot
    token. Used by the binding flow to send a welcome message.
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.post(
            f"{DISCORD_API}/channels/{channel_id}/messages",
            headers=_auth_headers(),
            json={"content": content},
        )
    if r.status_code not in (200, 201):
        raise HTTPException(
            status_code=502,
            detail=f"Failed to post welcome message: {r.text}",
        )
    return r.json()
