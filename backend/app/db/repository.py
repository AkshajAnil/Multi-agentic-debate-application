from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import DebateRun, User
from app.schemas import DebateResponse


def upsert_user(db: Session, *, email: str, name: str, hashed_password: str) -> User:
    normalized_email = email.lower()
    user = db.scalar(select(User).where(User.email == normalized_email))

    if user is None:
        user = User(id=normalized_email, email=normalized_email, name=name.strip(), hashed_password=hashed_password)
        db.add(user)
    else:
        user.name = name.strip() or user.name
        user.hashed_password = hashed_password

    db.commit()
    db.refresh(user)
    return user


def save_debate_run(
    db: Session,
    *,
    user_email: str,
    result: DebateResponse,
) -> DebateRun:
    verdict_str = f"Winner: {result.verdict.winner.upper()}\nReasoning: {result.verdict.reasoning}"
    run = DebateRun(
        user_email=user_email.lower(),
        session_id=result.session_id,
        topic=result.topic,
        verdict=verdict_str,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def list_active_sessions(db: Session, *, user_email: str, limit: int = 10) -> list[dict[str, str]]:
    rows = db.scalars(
        select(DebateRun)
        .where(DebateRun.user_email == user_email.lower())
        .order_by(DebateRun.created_at.desc())
        .limit(limit)
    ).all()

    seen: set[str] = set()
    sessions: list[dict[str, str]] = []
    for row in rows:
        if row.session_id in seen:
            continue
        seen.add(row.session_id)
        sessions.append(
            {
                "session_id": row.session_id,
                "topic": row.topic,
                "created_at": row.created_at.isoformat(),
            }
        )

    return sessions
