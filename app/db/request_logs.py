from sqlalchemy import select

from app.db.models import RequestLog, User
from app.db.session import Session


async def save_request_log(telegram_id: int, question: str, status: str, answer: str | None = None, attempts: int = 0) -> int:
    async with Session.begin() as session:
        stmt = select(User.id).where(User.telegram_id == telegram_id)
        user_id = await session.scalar(stmt)
        
        if user_id is None:
            raise ValueError("Пользователь не найден")

        entry = RequestLog(
            user_id=user_id,
            question=question,
            status=status,
            attempts=attempts,
            answer=answer,
        )
        session.add(entry)

    return entry.id

