from __future__ import annotations
import os, secrets, time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

app = FastAPI(title="Merchant Payment Demo", version="0.1.0")
MODE = os.getenv("PAYMENT_MODE", "mock").lower()
ORDERS: dict[str, dict] = {}

class OrderIn(BaseModel):
    description: str = Field(min_length=1, max_length=120)
    amount_cny: Decimal = Field(gt=Decimal("0"), le=Decimal("50000"), decimal_places=2)
    channel: Literal["wechat", "alipay"]

@app.get("/")
def home():
    return FileResponse(Path(__file__).with_name("index.html"))

@app.get("/api/health")
def health():
    return {"ok": True, "mode": MODE, "live_payments_enabled": False}

@app.post("/api/orders")
def create_order(data: OrderIn):
    if MODE != "mock":
        raise HTTPException(503, "Live payment adapter is not implemented or enabled.")
    order_id = "DEMO" + str(int(time.time())) + secrets.token_hex(3).upper()
    # This is deliberately NOT a real provider prepay URL or payment QR.
    order = {
        "order_id": order_id,
        "description": data.description,
        "amount_cny": str(data.amount_cny.quantize(Decimal("0.01"))),
        "channel": data.channel,
        "status": "PENDING_DEMO",
        "created_at": int(time.time()),
        "expires_in_seconds": 900,
        "demo_payload": f"PAYMENT-DEMO-ONLY:{order_id}"
    }
    ORDERS[order_id] = order
    return order

@app.get("/api/orders/{order_id}")
def get_order(order_id: str):
    order = ORDERS.get(order_id)
    if not order:
        raise HTTPException(404, "Order not found (demo memory store resets on restart).")
    return order

@app.post("/api/provider/notify")
def provider_notify():
    # Intentionally disabled: a real implementation must verify the official
    # provider signature, merchant/app IDs, amount, currency, order mapping,
    # timestamp/nonce and idempotency before updating an order.
    raise HTTPException(501, "Provider callbacks are not enabled in demo mode.")
