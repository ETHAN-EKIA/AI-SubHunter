"""
Order/payment API routes — create order, handle callback.
Uses persistent DB-driven orders.
"""
import secrets

from fastapi import APIRouter, Depends

from pydantic import BaseModel

from ..database import _connect as _db_connect
from ..auth import require_admin

router = APIRouter(prefix="/api/orders", tags=["orders"])


class CreateOrderRequest(BaseModel):
    product: str = "pro_buyout"  # pro_buyout | cloud_topup
    cloud_minutes: int = 0
    amount: float = 99.0


class OrderCallbackRequest(BaseModel):
    order_id: str


def _ok(data, message: str = "ok"):
    return {"success": True, "data": data, "message": message}


def _fail(message: str, data=None):
    return {"success": False, "data": data, "message": message}


@router.post("/create")
def create_order(body: CreateOrderRequest):
    """Create a new order; for buyout, generate license key inline."""
    order_id = secrets.token_hex(8).upper()
    conn = _db_connect()

    if body.product == "pro_buyout":
        from ..database import generate_license_key, add_license
        key = generate_license_key()
        add_license(key, notes="线上购买自动生成")
        conn.execute(
            "INSERT INTO orders (order_id, product, license_key, amount) VALUES (?, ?, ?, ?)",
            (order_id, "pro_buyout", key, body.amount),
        )
        conn.commit()
        conn.close()
        return _ok({"order_id": order_id, "license_key": key, "amount": body.amount, "status": "pending"})

    elif body.product == "cloud_topup":
        conn.execute(
            "INSERT INTO orders (order_id, product, cloud_minutes, amount) VALUES (?, ?, ?, ?)",
            (order_id, "cloud_topup", body.cloud_minutes, body.amount),
        )
        conn.commit()
        conn.close()
        return _ok({"order_id": order_id, "amount": body.amount, "status": "pending"})

    conn.close()
    return _fail("未知商品")


@router.post("/callback/{order_id}")
def callback_order(order_id: str, admin=Depends(require_admin)):
    """Mark order as paid and apply product (activate key / top up cloud)."""
    conn = _db_connect()
    row = conn.execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()
    if not row:
        conn.close()
        return _fail("订单不存在")
    if row["status"] == "paid":
        conn.close()
        return _fail("订单已处理", {"order_id": order_id})

    conn.execute(
        "UPDATE orders SET status='paid', paid_at=datetime('now','localtime') WHERE order_id=?",
        (order_id,),
    )

    if row["product"] == "cloud_topup":
        from ..database import top_up_cloud
        minutes = row["cloud_minutes"]
        # No device_id on admin callback — requires client to pass it separately
        # For now, just mark paid; client calls topup separately.

    conn.commit()
    conn.close()
    return _ok({"order_id": order_id, "product": row["product"], "status": "paid"})
