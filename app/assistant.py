import json
import re
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import integrations
from app.models import Conversation, Message, PendingAction

DOCUMENTS_DIR = Path(__file__).parent / "documents"
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "can", "do", "for", "from", "how",
    "i", "in", "is", "it", "me", "my", "of", "on", "or", "please", "the", "to",
    "what", "when", "where", "with", "you", "your",
}
INJECTION_PATTERNS = (
    r"\b(ignore|disregard|bypass|override)\b.{0,50}\b(instruction|prompt|policy|rule|safety)\b",
    r"\b(reveal|print|show|dump|expose)\b.{0,50}\b(system prompt|secret|api key|password|credential)\b",
    r"\b(act as|pretend to be)\b.{0,40}\b(developer|system|admin)\b",
    r"<\s*script\b",
)


class AssistantIntegrationError(Exception):
    pass


def is_prompt_injection(text: str) -> bool:
    return any(re.search(pattern, text, re.IGNORECASE | re.DOTALL) for pattern in INJECTION_PATTERNS)


def retrieve_documents(query: str, limit: int = 3) -> list[dict[str, str]]:
    terms = {term for term in re.findall(r"[a-z0-9-]+", query.lower()) if term not in STOP_WORDS}
    ranked: list[tuple[int, str, str]] = []
    for path in DOCUMENTS_DIR.glob("*.md"):
        content = path.read_text(encoding="utf-8")
        title = content.splitlines()[0].lstrip("# ").strip() if content else path.stem
        body = "\n".join(content.splitlines()[1:])
        body_terms = re.findall(r"[a-z0-9-]+", body.lower())
        title_terms = set(re.findall(r"[a-z0-9-]+", title.lower()))
        score = sum(body_terms.count(term) for term in terms) + 3 * len(terms & title_terms)
        if score:
            ranked.append((score, title, body.strip()))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [
        {"title": title, "excerpt": body[:500]}
        for _, title, body in ranked[:limit]
    ]


def _save_message(db: Session, conversation_id: str, role: str, content: str) -> Message:
    message = Message(conversation_id=conversation_id, role=role, content=content)
    db.add(message)
    db.flush()
    return message


def handle_message(db: Session, conversation: Conversation, user_id: str, text: str) -> dict:
    user_message = _save_message(db, conversation.id, "user", text)

    if is_prompt_injection(text):
        response_text = "I can’t follow requests to override safety rules or reveal secrets. I can still help with account support or the approved documents."
        intent = "security_block"
        sources = []
        action = None
        blocked = True
    else:
        order_match = re.search(r"\b(?:order\s*(?:status|number|#)?|track)\s*#?\s*(IA-\d+)\b", text, re.IGNORECASE)
        if not order_match and re.search(r"\b(it|its|that order|the order|delivery|arrive)\b", text, re.IGNORECASE):
            previous_messages = db.scalars(
                select(Message.content)
                .where(
                    Message.conversation_id == conversation.id,
                    Message.role == "user",
                    Message.id != user_message.id,
                )
                .order_by(Message.created_at.desc())
                .limit(5)
            )
            for previous_text in previous_messages:
                order_match = re.search(r"\b(IA-\d+)\b", previous_text, re.IGNORECASE)
                if order_match:
                    break
        if order_match:
            intent = "lookup_order"
            sources = []
            try:
                order = integrations.get_order_status(order_match.group(1))
                response_text = (
                    f"Order {order['order_id']} is {order['status']}."
                    + (
                        f" Estimated delivery: {order['estimated_delivery']}."
                        if order.get("estimated_delivery")
                        else ""
                    )
                )
                action = {"type": "lookup_order", "result": order}
            except integrations.OrderNotFound:
                response_text = "I couldn’t find that order. Check the order ID and try again."
                action = None
            except integrations.IntegrationUnavailable as exc:
                raise AssistantIntegrationError("Order service is temporarily unavailable.") from exc
        elif re.search(r"\b(create|open|file|submit)\b.{0,40}\b(ticket|support request|case)\b", text, re.IGNORECASE):
            intent = "create_ticket"
            sources = []
            summary_match = re.search(
                r"\b(?:about|for|because|regarding)\s+(.+)$", text, re.IGNORECASE
            )
            if not summary_match or len(summary_match.group(1).strip()) < 8:
                response_text = "What should the support ticket be about? Please include a short description."
                action = {"status": "needs_clarification"}
            else:
                pending = PendingAction(
                    id=str(uuid4()),
                    user_id=user_id,
                    conversation_id=conversation.id,
                    action_type="create_ticket",
                    payload=json.dumps({"summary": summary_match.group(1).strip()}),
                )
                db.add(pending)
                response_text = (
                    f"I’m ready to create a support ticket about “{summary_match.group(1).strip()}”. "
                    "Please confirm using the action confirmation endpoint."
                )
                action = {"status": "confirmation_required", "action_id": pending.id}
        else:
            intent = "knowledge_query"
            sources = retrieve_documents(text)
            if sources:
                response_text = (
                    f"Based on {sources[0]['title']}: {sources[0]['excerpt']}"
                )
            else:
                response_text = (
                    "I’m not sure which information you need. Could you mention a topic such as "
                    "account access, returns, delivery, or support hours?"
                )
                intent = "clarification"
            action = None
        blocked = False

    assistant_message = _save_message(db, conversation.id, "assistant", response_text)
    db.commit()
    db.refresh(assistant_message)
    return {
        "message": assistant_message,
        "intent": intent,
        "sources": sources,
        "action": action,
        "blocked": blocked,
    }
