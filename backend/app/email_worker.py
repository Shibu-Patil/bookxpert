"""Background thread: polls the email_logs outbox and dispatches due mail.

Single-instance assumption (true for the Render free tier). For multi-instance
deployments, each row should be claimed with SELECT … FOR UPDATE SKIP LOCKED,
or replaced with a broker (Celery/RQ) — the outbox table shape stays the same.
"""
import logging
import threading
import time
from .config import settings
from .email_service import process_pending_emails

log = logging.getLogger("mail-worker")


def _loop():
    log.info("email outbox worker started (poll every %ss)", settings.EMAIL_POLL_SECONDS)
    while True:
        try:
            process_pending_emails(limit=20)
        except Exception:  # noqa: BLE001 - worker must never die
            log.exception("email worker iteration failed")
        time.sleep(settings.EMAIL_POLL_SECONDS)


def start_email_worker():
    if not settings.EMAIL_WORKER_ENABLED:
        log.info("email worker disabled (EMAIL_WORKER_ENABLED=false)")
        return None
    t = threading.Thread(target=_loop, name="email-outbox-worker", daemon=True)
    t.start()
    return t
