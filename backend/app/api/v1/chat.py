"""The chatbot. It answers customers' questions and can't change anything."""

import uuid
from typing import Annotated

from anthropic import AsyncAnthropic
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.seats import Customer
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import enforce_limit
from app.models import City
from app.schemas.suggestions import Answer, ChatStatus, Question
from app.services import chat_memory, chatbot

router = APIRouter(prefix="/chat", tags=["Chatbot"])
Client = Annotated[AsyncAnthropic | None, Depends(chatbot.get_client)]
DAY = 24 * 60 * 60


@router.get("")
async def status(client: Client) -> ChatStatus:
    return ChatStatus(available=client is not None)


@router.post("")
async def ask(
    body: Question, user: Customer, db: Annotated[AsyncSession, Depends(get_db)], client: Client
) -> Answer:
    if client is None:
        raise chatbot.unavailable()
    settings = get_settings()
    who = str(user.id)
    await enforce_limit("chat-minute", who, 6, 60)
    await enforce_limit(
        "chat-day",
        who,
        settings.chat_questions_per_day,
        DAY,
        "You've asked all of today's questions. Please come back tomorrow.",
    )
    await enforce_limit(
        "chat-everyone",
        "all",
        settings.chat_questions_per_day_everyone,
        DAY,
        "The assistant has answered all it can today. Please come back tomorrow.",
    )
    city = await db.get(City, body.city_id) if body.city_id else None
    # The model can take many seconds. Give the database connection back before that.
    await db.commit()

    chat_id = body.conversation_id or uuid.uuid4()
    version = f"{chatbot.VERSION}-{settings.chat_model}"
    key = chat_memory.key_for(user.id, chat_id, version)
    earlier = await chat_memory.load(key)
    if sum(map(chatbot.is_question, earlier)) >= chatbot.MOST_QUESTIONS:
        # Long chats cost more with every question, so this one starts afresh.
        earlier = []
        chat_id = uuid.uuid4()
        key = chat_memory.key_for(user.id, chat_id, version)
    reply = await chatbot.answer(
        client, earlier, body.question, city and city.name, city and city.id
    )
    if reply.messages:
        await chat_memory.save(key, reply.messages)
    return Answer(conversation_id=chat_id, text=reply.text, cards=reply.cards)
