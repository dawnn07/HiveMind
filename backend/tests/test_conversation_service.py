# backend/tests/test_conversation_service.py
import uuid
from unittest.mock import AsyncMock, MagicMock, patch
import pytest


@pytest.mark.asyncio
async def test_upsert_conversation_returns_existing_if_found(mock_db):
    from services.conversation_service import upsert_conversation

    existing_conv = MagicMock()
    existing_conv.id = uuid.uuid4()
    mock_db.execute.return_value.scalar_one_or_none.return_value = existing_conv

    result = await upsert_conversation(mock_db, "channel-1", uuid.uuid4())

    assert result is existing_conv
    mock_db.add.assert_not_called()


@pytest.mark.asyncio
async def test_upsert_conversation_creates_new_if_not_found(mock_db):
    from services.conversation_service import upsert_conversation

    mock_db.execute.return_value.scalar_one_or_none.return_value = None

    result = await upsert_conversation(mock_db, "channel-1", uuid.uuid4())

    mock_db.add.assert_called_once()
    assert result is not None


@pytest.mark.asyncio
async def test_save_message_adds_to_db(mock_db):
    from services.conversation_service import save_message

    conv_id = uuid.uuid4()
    await save_message(
        db=mock_db,
        conversation_id=conv_id,
        content="Hello",
        sender_type="user",
        discord_user_id="user-123",
    )

    mock_db.add.assert_called_once()
    saved_msg = mock_db.add.call_args[0][0]
    assert saved_msg.content == "Hello"
    assert saved_msg.sender_type == "user"


@pytest.mark.asyncio
async def test_get_history_returns_list_of_dicts(mock_db):
    from services.conversation_service import get_history

    msg1 = MagicMock()
    msg1.sender_type = "user"
    msg1.discord_user_id = "user-123"
    msg1.content = "hi"
    msg1.metadata_ = {}

    mock_db.execute.return_value.scalars.return_value.all.return_value = [msg1]

    result = await get_history(mock_db, uuid.uuid4(), limit=20)

    assert len(result) == 1
    assert result[0]["content"] == "hi"
    assert result[0]["role"] == "user"
