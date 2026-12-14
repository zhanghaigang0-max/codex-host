from __future__ import annotations
import hmac, os, secrets, sqlite3, time
from decimal import Decimal
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).parent
DB_PATH = Path(os.getenv("PAYMENT_DB_PATH", str(ROOT / "orders.sqlite3")))
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")
app = FastAPI(title="Merchant Order Desk", version="0.2.0")

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS orders (
          id TEXT PRIMARY KEY, description TEXT NOT NULL, amount_cny TEXT NOT NULL,
          channel TEXT NOT NULL, status TEXT NOT NULL, created_at INTEGER NOT NULL,
          customer_note TEXT DEFAULT '', payment_reference TEXT DEFAULT '',
          verified_at INTEGER DEFAULT NULL
        )""")
init_db()

class OrderIn(BaseModel):
    description: str = Field(min_length=1, max_length=120)
    amount_cny: Decimal = Field(gt=Decimal("0"), le=Decimal("50000"), decimal_places=2)
    channel: Literal["wechat", "alipay"]

class EvidenceIn(BaseModel):
    customer_note: str = Field(default="", max_length=300)
    payment_reference: str = Field(default="", max_length=100)

class VerifyIn(BaseModel):
    action: Literal["confirm_paid", "reject"]

def require_admin(authorization: str | None):
    if not ADMIN_TOKEN:
        raise HTTPException(503, "管理员尚未配置 ADMIN_TOKEN；请勿公开部署。")
    supplied = (authorization or "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(supplied, ADMIN_TOKEN):
        raise HTTPException(401, "管理员密钥错误")

def public_order(row):
    return {k: row[k] for k in ("id","description","amount_cny","channel","status","created_at","customer_note","payment_reference","verified_at")}

@app.get("/")
def home():
    return FileResponse(ROOT / "index.html")

@app.get("/api/health")
def health():
    return {"ok": True, "mode": "order-only", "real_payment_enabled": False,
            "admin_configured": bool(ADMIN_TOKEN)}

@app.post("/api/orders")
def create_order(data: OrderIn):
    order_id = "ORD" + time.strftime("%y%m%d%H%M%S") + secrets.token_hex(3).upper()
    with db() as con:
        con.execute("INSERT INTO orders(id,description,amount_cny,channel,status,created_at) VALUES(?,?,?,?,?,?)",
          (order_id, data.description, str(data.amount_cny.quantize(Decimal("0.01"))), data.channel, "UNPAID", int(time.time())))
        row = con.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    return public_order(row)

@app.get("/order/{order_id}", response_class=HTMLResponse)
def customer_order(order_id: str):
    with db() as con:
        row = con.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    if not row:
        raise HTTPException(404, "订单不存在")
    return HTMLResponse("""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>订单详情</title><style>body{font:16px system-ui;background:#0b1220;color:#eef;padding:24px;max-width:600px;margin:auto}.box{background:#172338;border-radius:16px;padding:20px}small{color:#9ab}strong{font-size:30px}p{line-height:1.7}</style>
<div class="box"><h2>订单详情</h2><p>订单号："""+row["id"]+"""</p><h1>"""+row["description"].replace("<","&lt;").replace(">","&gt;")+"""</h1><strong>¥"""+row["amount_cny"]+"""</strong><p>收款方式意向："""+("微信支付" if row["channel"]=="wechat" else "支付宝")+"""</p><p>订单状态："""+row["status"]+"""</p><hr><p>此链接仅用于查看订单。商家尚未开通在线支付，不能在此页面付款。请先联系商家确认合法可用的付款方式。</p></div></html>""")

@app.post("/api/orders/{order_id}/evidence")
def submit_evidence(order_id: str, data: EvidenceIn):
    with db() as con:
        cur = con.execute("UPDATE orders SET customer_note=?, payment_reference=? WHERE id=? AND status='UNPAID'",
          (data.customer_note, data.payment_reference, order_id))
        if cur.rowcount != 1:
            raise HTTPException(404, "订单不存在或已处理")
        row = con.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    return public_order(row)

@app.get("/api/admin/orders")
def admin_orders(authorization: str | None = Header(default=None)):
    require_admin(authorization)
    with db() as con:
        rows = con.execute("SELECT * FROM orders ORDER BY created_at DESC LIMIT 200").fetchall()
    return [public_order(r) for r in rows]

@app.post("/api/admin/orders/{order_id}")
def verify_order(order_id: str, data: VerifyIn, authorization: str | None = Header(default=None)):
    require_admin(authorization)
    status = "PAID_MANUALLY_VERIFIED" if data.action == "confirm_paid" else "REJECTED"
    with db() as con:
        cur = con.execute("UPDATE orders SET status=?, verified_at=? WHERE id=? AND status='UNPAID'",
          (status, int(time.time()) if data.action == "confirm_paid" else None, order_id))
        if cur.rowcount != 1:
            raise HTTPException(409, "订单不存在或已处理")
        row = con.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    return public_order(row)

@app.post("/api/provider/notify")
def provider_notify():
    raise HTTPException(501, "官方支付回调未接入。当前版本不会确认真实支付。")
