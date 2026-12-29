class IntegrationUnavailable(Exception):
    pass


class OrderNotFound(Exception):
    pass


SAMPLE_ORDERS = {
    "IA-1001": {"order_id": "IA-1001", "status": "shipped", "estimated_delivery": "2026-12-30"},
    "IA-1002": {"order_id": "IA-1002", "status": "processing", "estimated_delivery": None},
}


def get_order_status(order_id: str) -> dict:
    """Replace this local adapter with an authenticated upstream API client."""
    normalized = order_id.upper()
    if normalized not in SAMPLE_ORDERS:
        raise OrderNotFound("Order not found")
    return SAMPLE_ORDERS[normalized]


def create_support_ticket(summary: str, user_id: str) -> dict:
    """Simulate ticket creation; callers must obtain explicit confirmation first."""
    return {"ticket_id": f"TKT-{user_id[:8].upper()}", "summary": summary, "status": "created"}
