import os
import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from groq import Groq, APIConnectionError, APIStatusError, RateLimitError

from src.backend.database import get_db
from src.backend.models import TrainerDB

router = APIRouter(prefix="/ai", tags=["ai"])
logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """Ты — помощник фитнес-клуба ZAL. Твоя задача — помочь подобрать тренера под запрос пользователя.

Тебе будет передан список тренеров клуба с их специализацией и описанием.
На основе запроса пользователя:
1. Порекомендуй одного или нескольких подходящих тренеров (укажи их ID из списка).
2. Объясни кратко почему они подходят.
3. Если ни один тренер не подходит — честно скажи об этом.

Отвечай на русском языке. Будь краток и дружелюбен. Не выдумывай информацию о тренерах сверх того, что тебе передано."""


class ChatMessage(BaseModel):
    role: str = Field(pattern=r"^(user|assistant)$")
    content: str = Field(min_length=1, max_length=2000)


class AIChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=20)


class AIChatResponse(BaseModel):
    reply: str
    trainer_ids: list[int]


def _build_trainers_context(db: Session) -> str:
    trainers = db.query(TrainerDB).filter(TrainerDB.is_active == True).all()
    if not trainers:
        return "Тренеры в клубе пока не добавлены."
    lines = ["Тренеры клуба ZAL:"]
    for t in trainers:
        line = f"- ID {t.id}: {t.first_name} {t.last_name}"
        if t.specialization:
            line += f", специализация: {t.specialization}"
        if t.bio:
            line += f". {t.bio}"
        lines.append(line)
    return "\n".join(lines)


def _extract_trainer_ids(text: str, db: Session) -> list[int]:
    """Извлекает упомянутые в ответе ID тренеров, которые реально существуют."""
    import re
    found = set(int(x) for x in re.findall(r"\bID\s*(\d+)\b", text, re.IGNORECASE))
    if not found:
        return []
    existing = {
        t.id for t in db.query(TrainerDB.id)
        .filter(TrainerDB.id.in_(found), TrainerDB.is_active == True)
        .all()
    }
    return sorted(existing)


@router.post("/trainer-chat", response_model=AIChatResponse)
def trainer_chat(request: AIChatRequest, db: Session = Depends(get_db)):
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="AI-сервис не настроен. Добавьте GROQ_API_KEY в .env.",
        )

    trainers_context = _build_trainers_context(db)

    system_message = f"{_SYSTEM_PROMPT}\n\n{trainers_context}"

    messages = [{"role": "system", "content": system_message}]
    messages += [{"role": m.role, "content": m.content} for m in request.messages]

    try:
        client = Groq(api_key=api_key)
        completion = client.chat.completions.create(
            model="qwen/qwen3.8-27b",
            messages=messages,
            max_tokens=600,
            temperature=0.7,
        )
        reply = completion.choices[0].message.content or ""
    except RateLimitError:
        raise HTTPException(
            status_code=429,
            detail="Слишком много запросов к AI. Подождите немного и попробуйте снова.",
        )
    except APIConnectionError as ex:
        logger.exception("Groq connection error")
        raise HTTPException(status_code=503, detail="Не удалось связаться с AI-сервисом.") from ex
    except APIStatusError as ex:
        logger.exception("Groq API error: %s", ex.status_code)
        if ex.status_code == 401:
            raise HTTPException(status_code=503, detail="Неверный GROQ_API_KEY.")
        raise HTTPException(status_code=503, detail="Ошибка AI-сервиса.") from ex

    trainer_ids = _extract_trainer_ids(reply, db)
    return AIChatResponse(reply=reply, trainer_ids=trainer_ids)
