"""Test payments through LiqPay (sandbox) with a built-in mock mode.

Why LiqPay: the whole protocol is two strings. `data` = base64(JSON), `signature` = base64(sha1(private + data + private)).
The same signature protects the callback, so the order is marked paid ONLY by a request we can verify.

PAYMENTS_MODE=mock    no keys needed; the site shows its own test checkout, which produces a correctly signed
                      callback and sends it through the SAME verification code as a real LiqPay callback.
PAYMENTS_MODE=liqpay  real LiqPay checkout, always with "sandbox": 1 (test cards only, no real money).
"""
import base64
import hashlib
import hmac
import json
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Order, OrderStatus, Payment
from app.services import DomainError, Invalid, NotFound, audit, change_order_status

LIQPAY_CHECKOUT_URL = "https://www.liqpay.ua/api/3/checkout"
PAID_STATUSES = {"success", "sandbox"}  # "sandbox" = successful payment in LiqPay test mode
FAILED_STATUSES = {"failure", "error", "reversed"}


def private_key() -> str:
    if settings.payments_mode == "liqpay":
        return settings.liqpay_private_key
    return "mock-" + settings.api_secret_key  # mock mode: still signed, with a key derived from our own secret


def sign(data: str) -> str:
    raw = (private_key() + data + private_key()).encode()
    return base64.b64encode(hashlib.sha1(raw).digest()).decode()  # noqa: S324 (sha1 is what LiqPay specifies)


def encode(payload: dict) -> str:
    return base64.b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode()


def payment_ref(payment: Payment) -> str:
    return f"ord{payment.order_id}-pay{payment.id}"


def parse_ref(ref: str) -> int:
    try:
        return int(ref.split("-pay", 1)[1])
    except (IndexError, ValueError) as exc:
        raise Invalid("Unknown payment reference") from exc


def create_payment(session: Session, order: Order, total: Decimal) -> Payment:
    payment = Payment(order=order, provider=settings.payments_mode, amount=total, currency="UAH")
    session.add(payment)
    session.flush()
    return payment


def checkout_info(payment: Payment, order_token: str) -> dict:
    """What the browser needs to start paying. Contains no secret (the private key never leaves the server)."""
    if settings.payments_mode == "liqpay":
        data = encode({
            "public_key": settings.liqpay_public_key,
            "version": 3,
            "action": "pay",
            "amount": float(payment.amount),
            "currency": payment.currency,
            "description": f"Order #{payment.order_id} (concept demo, test payment)",
            "order_id": payment_ref(payment),
            "result_url": f"{settings.site_url}/order/{payment.order_id}?t={order_token}",
            "server_url": f"{settings.public_base_url}/api/webhooks/liqpay",
            "sandbox": 1,  # test mode only
        })
        return {"mode": "liqpay", "url": LIQPAY_CHECKOUT_URL, "data": data, "signature": sign(data)}
    return {"mode": "mock", "url": f"/pay/{payment.id}?t={order_token}"}


def process_callback(session: Session, data: str, signature: str) -> Payment:
    """Verify the signature, then apply the result. Used by the real webhook AND the mock checkout."""
    if not hmac.compare_digest(sign(data).encode(), signature.encode()):
        raise PermissionDenied("Invalid signature")
    try:
        payload = json.loads(base64.b64decode(data, validate=True))
        payment_id = parse_ref(str(payload["order_id"]))
        status = str(payload["status"])
        amount = Decimal(str(payload["amount"]))
        currency = str(payload["currency"])
    except (ValueError, KeyError, TypeError) as exc:
        raise Invalid("Malformed callback") from exc

    payment = session.get(Payment, payment_id, with_for_update=True)
    if payment is None:
        raise NotFound("Payment not found")
    # Never trust the amount from outside: it must equal what we asked for
    if amount != payment.amount or currency != payment.currency:
        audit(session, "payment.amount_mismatch", {"payment_id": payment.id, "got": str(amount)}, actor="webhook")
        session.commit()
        raise Invalid("Amount or currency mismatch")
    if payment.status != "pending":
        return payment  # callbacks are retried by providers: processing is idempotent

    if status in PAID_STATUSES:
        payment.status = "paid"
        payment.paid_at = datetime.now(UTC)
        order = session.get(Order, payment.order_id, with_for_update=True)
        if order is not None and order.status == OrderStatus.new:
            change_order_status(session, order.id, OrderStatus.confirmed)  # paid -> confirmed
        elif order is not None and order.status == OrderStatus.cancelled:
            # paid after the order was cancelled/expired: keep the money visible, never silently confirm
            payment.status = "refund_needed"
            audit(session, "payment.paid_after_cancel", {"payment_id": payment.id, "order_id": order.id},
                  actor="webhook:" + payment.provider)
        audit(session, "payment.paid", {"payment_id": payment.id, "order_id": payment.order_id, "provider": payment.provider},
              actor="webhook:" + payment.provider)
    elif status in FAILED_STATUSES:
        payment.status = "failed"
        audit(session, "payment.failed", {"payment_id": payment.id, "status": status}, actor="webhook:" + payment.provider)
    # any other status (e.g. "processing", "wait_accept") keeps the payment pending
    session.commit()
    return payment


def mock_callback(payment: Payment, outcome: str) -> tuple[str, str]:
    """Build the same signed (data, signature) pair LiqPay would send. Only allowed in mock mode."""
    data = encode({
        "order_id": payment_ref(payment),
        "status": "success" if outcome == "success" else "failure",
        "amount": float(payment.amount),
        "currency": payment.currency,
        "sandbox": 1,
    })
    return data, sign(data)


class PermissionDenied(DomainError):
    status_code = 403
