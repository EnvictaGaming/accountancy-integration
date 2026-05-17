import logging

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from accountancy_integration.config import settings
from accountancy_integration.db.session import get_engine
from accountancy_integration.services.transaction_push import TransactionPushService

logger = logging.getLogger(__name__)
_scheduler: BackgroundScheduler | None = None


async def _run_scheduled_sync_async() -> None:
    from sqlalchemy.orm import sessionmaker

    SessionLocal = sessionmaker(bind=get_engine())
    db: Session = SessionLocal()
    try:
        service = TransactionPushService()
        summaries = await service.push_all_active_merchants(db)
        logger.info("Scheduled sync completed for %d connections", len(summaries))
    except Exception:
        logger.exception("Scheduled transaction sync failed")
    finally:
        db.close()


def start_scheduler() -> BackgroundScheduler | None:
    global _scheduler
    if not settings.scheduler_enabled:
        return None
    if _scheduler is not None:
        return _scheduler

    _scheduler = BackgroundScheduler()

    def job() -> None:
        import asyncio

        asyncio.run(_run_scheduled_sync_async())

    _scheduler.add_job(
        job,
        "interval",
        minutes=settings.scheduler_cron_minutes,
        id="transaction_push_all",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info(
        "Transaction sync scheduler started (every %s minutes)",
        settings.scheduler_cron_minutes,
    )
    return _scheduler


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
