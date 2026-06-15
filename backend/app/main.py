import json
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=BASE_DIR / ".env", override=True)
load_dotenv(dotenv_path=BASE_DIR / "secrets/.env.local", override=True)

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.auth import authenticate_user, create_access_token, get_current_user, get_password_hash
from app.config import settings
from app.db.repository import list_active_sessions, save_debate_run, upsert_user
from app.db.session import create_tables, get_db
from app.graph import run_debate_stream
from app.schemas import (
    DebateRequest,
    DebateResponse,
    HomeResponse,
    LoginRequest,
    LoginResponse,
    SignupRequest,
    ResearchBrief,
    Argument,
    Critique,
    DebateRound,
    Verdict,
)
from app.services.cache import cache

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.frontend_origin,
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    create_tables()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "app": settings.app_name}


@app.post("/api/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    user = authenticate_user(db, payload.email, payload.password)
    if not user:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )
    token = create_access_token(user["email"])
    return LoginResponse(access_token=token, user=user)


@app.post("/api/signup", response_model=LoginResponse)
def signup(payload: SignupRequest, db: Session = Depends(get_db)) -> LoginResponse:
    hashed_password = get_password_hash(payload.password)
    stored_user = upsert_user(db, email=payload.email, name=payload.name, hashed_password=hashed_password)
    user = {"id": stored_user.id, "email": stored_user.email, "name": stored_user.name}
    token = create_access_token(stored_user.email)
    return LoginResponse(access_token=token, user=user)


@app.get("/api/home", response_model=HomeResponse)
def home(
    user: dict[str, str] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> HomeResponse:
    return HomeResponse(
        app_name=settings.app_name,
        user=user,
        active_sessions=list_active_sessions(db, user_email=user["email"]),
    )


@app.post("/api/debate")
def debate(
    payload: DebateRequest,
    user: dict[str, str] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    def event_generator():
        resolved_session_id = None
        context_source = "mock_local"
        context = []
        research = None
        rounds = []
        
        current_pro = None
        current_con = None
        
        pro = None
        con = None
        critic = None
        verdict = None
        
        for data in run_debate_stream(
            topic=payload.topic,
            session_id=payload.session_id,
            force_refresh=payload.force_refresh,
        ):
            event_type = data["event"]
            if event_type == "context_retrieved":
                resolved_session_id = data["session_id"]
                context_source = data["context_source"]
                context = data["context"]
            elif event_type == "research_completed":
                research = ResearchBrief(**data["research"])
            elif event_type == "round_pro_completed":
                current_pro = Argument(**data["pro"])
                pro = current_pro
            elif event_type == "round_con_completed":
                current_con = Argument(**data["con"])
                con = current_con
            elif event_type == "round_critic_completed":
                critic = Critique(**data["critique"])
                rounds.append(
                    DebateRound(
                        round_number=data["round_number"],
                        pro=current_pro,
                        con=current_con,
                        critique=critic,
                    )
                )
            elif event_type == "verdict_completed":
                verdict = Verdict(**data["verdict"])
                
            yield json.dumps(data) + "\n"
            
        if resolved_session_id and research and verdict:
            result = DebateResponse(
                session_id=resolved_session_id,
                topic=payload.topic,
                context_source=context_source,
                context=context,
                research=research,
                rounds=rounds,
                critic=critic,
                pro=pro,
                con=con,
                verdict=verdict,
            )
            cache.set_json(
                f"chat:context:{resolved_session_id}",
                {"context": context},
                60 * 60 * 24,
            )
            save_debate_run(db, user_email=user["email"], result=result)

    return StreamingResponse(event_generator(), media_type="application/x-ndjson")
