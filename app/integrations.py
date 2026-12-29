from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Order


class IntegrationUnavailable(Exception):
    pass


class OrderNotFound(Exception):
    pass


SAMPLE_ORDERS = {
    "IA-1001": {"status": "shipped", "estimated_delivery": "2026-12-30"},
    "IA-1002": {"status": "processing", "estimated_delivery": None},
}


def seed_demo_orders(db: Session, user_id: str) -> None:
    for order_id, details in SAMPLE_ORDERS.items():
        if db.get(Order, order_id) is None:
            db.add(
                Order(
                    order_id=order_id,
                    user_id=user_id,
                    status=details["status"],
                    estimated_delivery=details["estimated_delivery"],
                )
            )


def list_orders(db: Session, user_id: str) -> list[Order]:
    return list(
        db.scalars(
            select(Order).where(Order.user_id == user_id).order_by(Order.order_id)
        )
    )


def get_order_status(db: Session, user_id: str, order_id: str) -> dict:
    if get_settings().demo_api_failure:
        raise IntegrationUnavailable("Demo order service failure")

    order = db.scalar(
        select(Order).where(Order.order_id == order_id.upper(), Order.user_id == user_id)
    )
    if order is None:
        raise OrderNotFound("Order not found")
    return {
        "order_id": order.order_id,
        "status": order.status,
        "estimated_delivery": order.estimated_delivery,
    }
