import json
import logging
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import integrations
from app.assistant import AssistantIntegrationError, handle_message
from app.config import get_settings
from app.database import Base, SessionLocal, engine, get_db
from app.models import (
    Conversation,
    Message,
    PendingAction,
    RevokedToken,
    Ticket,
    User,
)
from app.rate_limit import InMemoryRateLimiter
from app.schemas import (
    ActionConfirm,
    AssistantReply,
    ConversationCreate,
    ConversationOut,
    Credentials,
    MessageCreate,
    MessageOut,
    OrderOut,
    TokenOut,
    TicketOut,
    UserOut,
)
from app.security import create_access_token, decode_access_token, hash_password, verify_password

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("intelligentassist")
bearer = HTTPBearer(auto_error=False)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.auto_create_tables:
        Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        demo_user = db.scalar(
            select(User).where(User.email == settings.demo_account_email.lower())
        )
        if demo_user is not None:
            integrations.seed_demo_orders(db, demo_user.id)
            db.commit()
    logger.info("application_started")
    yield
    logger.info("application_stopped")


app = FastAPI(
    title=settings.app_name,
    description="Secure assistant prototype with private conversations, document retrieval, and confirmed actions.",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(InMemoryRateLimiter, limit=settings.rate_limit_per_minute)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


@dataclass(frozen=True)
class AuthenticatedSession:
    user: User
    token_id: str
    expires_at: datetime


def current_session(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> AuthenticatedSession:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        claims = decode_access_token(credentials.credentials)
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token") from exc
    if db.get(RevokedToken, claims.token_id) is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has been revoked")
    user = db.get(User, claims.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    return AuthenticatedSession(user, claims.token_id, claims.expires_at)


def current_user(session: AuthenticatedSession = Depends(current_session)) -> User:
    return session.user


@app.exception_handler(Exception)
async def unexpected_error_handler(_, exc: Exception):
    logger.error("unhandled_error", exc_info=(type(exc), exc, exc.__traceback__))
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected error occurred."},
    )


@app.get("/health", tags=["health"])
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "service": settings.app_name}


@app.post("/api/auth/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED, tags=["auth"])
def register(payload: Credentials, db: Session = Depends(get_db)):
    user = User(email=payload.email.lower(), password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.flush()
        if user.email == settings.demo_account_email.lower():
            integrations.seed_demo_orders(db, user.id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.") from exc
    db.refresh(user)
    token, expires_in = create_access_token(user.id)
    logger.info("user_registered user_id=%s", user.id)
    return {"access_token": token, "expires_in": expires_in, "user": user}


@app.post("/api/auth/login", response_model=TokenOut, tags=["auth"])
def login(payload: Credentials, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    token, expires_in = create_access_token(user.id)
    return {"access_token": token, "expires_in": expires_in, "user": user}


@app.get("/api/auth/me", response_model=UserOut, tags=["auth"])
def me(user: User = Depends(current_user)):
    return user


@app.post("/api/auth/logout", tags=["auth"])
def logout(
    session: AuthenticatedSession = Depends(current_session),
    db: Session = Depends(get_db),
):
    db.add(
        RevokedToken(
            token_id=session.token_id,
            user_id=session.user.id,
            expires_at=session.expires_at,
        )
    )
    db.commit()
    return {"status": "logged_out"}


@app.post(
    "/api/conversations",
    response_model=ConversationOut,
    status_code=status.HTTP_201_CREATED,
    tags=["conversations"],
)
def create_conversation(
    payload: ConversationCreate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    conversation = Conversation(user_id=user.id, title=payload.title)
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


@app.get("/api/conversations", response_model=list[ConversationOut], tags=["conversations"])
def list_conversations(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return list(
        db.scalars(
            select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.created_at.desc())
        )
    )


@app.get("/api/orders", response_model=list[OrderOut], tags=["orders"])
def list_orders(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return integrations.list_orders(db, user.id)


@app.get("/api/tickets", response_model=list[TicketOut], tags=["tickets"])
def list_tickets(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return list(
        db.scalars(
            select(Ticket)
            .where(Ticket.user_id == user.id)
            .order_by(Ticket.created_at.desc())
        )
    )


@app.get(
    "/api/conversations/{conversation_id}/messages",
    response_model=list[MessageOut],
    tags=["conversations"],
)
def list_messages(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    conversation = _owned_conversation(db, str(conversation_id), user.id)
    return list(db.scalars(select(Message).where(Message.conversation_id == conversation.id).order_by(Message.created_at)))


@app.post(
    "/api/conversations/{conversation_id}/messages",
    response_model=AssistantReply,
    tags=["assistant"],
)
def send_message(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    conversation = _owned_conversation(db, str(conversation_id), user.id)
    try:
        return handle_message(db, conversation, user.id, payload.content)
    except AssistantIntegrationError as exc:
        db.rollback()
        logger.warning("integration_unavailable user_id=%s", user.id)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@app.post("/api/actions/{action_id}/confirm", tags=["actions"])
def confirm_action(
    action_id: uuid.UUID,
    payload: ActionConfirm,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    pending = db.get(PendingAction, str(action_id))
    if pending is None or pending.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Action not found.")
    if pending.status != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Action is no longer pending.")
    created_at = pending.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) - created_at > timedelta(minutes=15):
        pending.status = "expired"
        db.commit()
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Action confirmation has expired.")
    if not payload.confirm:
        pending.status = "cancelled"
        db.commit()
        return {"status": "cancelled"}
    if pending.action_type != "create_ticket":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported action.")

    result = db.execute(
        update(PendingAction)
        .where(
            PendingAction.id == str(action_id),
            PendingAction.status == "pending",
        )
        .values(status="confirmed")
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Action is no longer pending.")

    ticket = Ticket(
        ticket_id=f"TKT-{uuid.uuid4().hex.upper()}",
        user_id=user.id,
        conversation_id=pending.conversation_id,
        summary=json.loads(pending.payload)["summary"],
    )
    db.add(ticket)
    db.commit()
    logger.info("sensitive_action_confirmed user_id=%s action=%s", user.id, pending.action_type)
    return {
        "status": "completed",
        "result": {
            "ticket_id": ticket.ticket_id,
            "summary": ticket.summary,
            "status": ticket.status,
        },
    }


def _owned_conversation(db: Session, conversation_id: str, user_id: str) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None or conversation.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return conversation
