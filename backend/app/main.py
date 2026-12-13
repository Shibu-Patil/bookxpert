import logging
import time
import uuid
from contextlib import asynccontextmanager
from decimal import Decimal
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")
from .config import settings
from .database import Base, SessionLocal, engine
from .models import Customer, Product, Role, User
from .routers import auth, customers, dashboard, orders, products
from .security import hash_password

@asynccontextmanager
async def lifespan(_app: FastAPI):
    seed()
    from .email_worker import start_email_worker
    start_email_worker()
    yield
    engine.dispose()


# Swagger/OpenAPI UI is a dev aid — disabled in production.
app = FastAPI(title=settings.APP_NAME, lifespan=lifespan,
              docs_url=None if settings.is_production else "/docs",
              redoc_url=None if settings.is_production else "/redoc",
              openapi_url=None if settings.is_production else "/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                   allow_credentials=True, allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type"])


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        started = time.perf_counter()
        request.state.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        resp = await call_next(request)
        resp.headers["X-Request-ID"] = request.state.request_id
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        if settings.is_production:
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if request.url.path.startswith("/api/v1/auth/"):
            resp.headers.setdefault("Cache-Control", "no-store")
        log.info("%s %s -> %s (%.0fms) rid=%s", request.method, request.url.path, resp.status_code,
                 (time.perf_counter() - started) * 1000, request.state.request_id)
        return resp


app.add_middleware(SecurityHeadersMiddleware)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    log.exception("unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


def _migrate_email_logs():
    """Add outbox columns to a pre-existing email_logs table (create_all won't alter)."""
    from sqlalchemy import inspect, text
    cols = {c["name"] for c in inspect(engine).get_columns("email_logs")}
    adds = {"body": "ADD COLUMN body TEXT NULL",
            "attempts": "ADD COLUMN attempts INT NOT NULL DEFAULT 0",
            "next_attempt_at": "ADD COLUMN next_attempt_at DATETIME NULL",
            "claimed_at": "ADD COLUMN claimed_at DATETIME NULL",
            "updated_at": "ADD COLUMN updated_at DATETIME NULL"}
    with engine.begin() as conn:
        for col, ddl in adds.items():
            if col not in cols:
                conn.execute(text(f"ALTER TABLE email_logs {ddl}"))


def seed():
    Base.metadata.create_all(bind=engine)
    _migrate_email_logs()
    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            db.add_all([
                User(name=settings.MANAGER_NAME, email=settings.MANAGER_EMAIL.lower(),
                     password_hash=hash_password(settings.MANAGER_PASSWORD), role=Role.manager),
                User(name=settings.SALES_EMAIL.split("@")[0].title(), email=settings.SALES_EMAIL.lower(),
                     password_hash=hash_password(settings.SALES_PASSWORD), role=Role.sales),
            ])
            db.commit()
        if db.query(Product).count() == 0:
            db.add_all([
                Product(sku="BK-001", name="The Pragmatic Programmer", price=Decimal("2499"), stock=40, reorder_level=10),
                Product(sku="BK-002", name="Clean Code", price=Decimal("1899"), stock=8, reorder_level=10),
                Product(sku="BK-003", name="Atomic Habits", price=Decimal("899"), stock=120, reorder_level=20),
                Product(sku="BK-004", name="Deep Work", price=Decimal("749"), stock=3, reorder_level=15),
                Product(sku="BK-005", name="Kafka on the Shore (Novel)", price=Decimal("649"), stock=60, reorder_level=10),
            ])
            db.commit()
        if db.query(Customer).count() == 0:
            db.add_all([
                Customer(name="Acme Booksellers", email="orders@acmebooks.com", phone="+91 98000 00000", address="Mumbai"),
                Customer(name="Readers' Hub", email="buy@readershub.com", phone="+91 97000 00000", address="Pune"),
            ])
            db.commit()
    finally:
        db.close()


@app.get("/api/v1/health")
@app.get("/health")
def health():
    return {"status": "ok", "app": settings.APP_NAME, "email_provider": settings.EMAIL_PROVIDER,
            "database": "mysql" if settings.DATABASE_URL.startswith("mysql") else "sqlite (dev fallback)"}


@app.get("/ready")
def ready():
    """Deep readiness: actually touches the DB (use for load-balancer checks, not uptime ping)."""
    from sqlalchemy import text
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        return {"ready": True, "database": "ok"}
    except Exception:
        log.exception("readiness check failed")
        return JSONResponse(status_code=503, content={"ready": False, "database": "unavailable"})
    finally:
        db.close()


for r in (auth, customers, products, orders, dashboard):
    app.include_router(r.router, prefix="/api/v1")
