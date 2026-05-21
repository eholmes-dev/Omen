"""Local job scheduler (APScheduler).

Runs the Phase 1 refresh jobs on the cadence from the project spec. This is the
*local* scheduler; in the Azure deployment phase each job's ``run()`` is instead
wired to an Azure Functions Timer trigger (see ``infrastructure/README.md``).
The job functions themselves are scheduler-agnostic and unchanged either way.

Run directly (blocks until interrupted)::

    python -m backend.jobs.scheduler
"""

from __future__ import annotations

from apscheduler.schedulers.blocking import BlockingScheduler

from backend.jobs import refresh_indicators, refresh_quotes
from backend.utils.config import get_settings
from backend.utils.logging import configure_logging, get_logger

logger = get_logger(__name__)

# Phase 1 cadence (minutes). Earnings/news/Claude jobs arrive in later phases.
QUOTES_INTERVAL_MINUTES = 5
INDICATORS_INTERVAL_MINUTES = 15


def build_scheduler() -> BlockingScheduler:
    """Construct a scheduler with the Phase 1 refresh jobs registered."""
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(
        _safe(refresh_quotes.run),
        trigger="interval",
        minutes=QUOTES_INTERVAL_MINUTES,
        id="refresh_quotes",
        next_run_time=_now(),  # run once immediately on startup
    )
    scheduler.add_job(
        _safe(refresh_indicators.run),
        trigger="interval",
        minutes=INDICATORS_INTERVAL_MINUTES,
        id="refresh_indicators",
        next_run_time=_now(),
    )
    return scheduler


def _now():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc)


def _safe(job):
    """Wrap a job so an exception logs instead of killing the scheduler thread."""

    def wrapper() -> None:
        try:
            job()
        except Exception:  # noqa: BLE001 - keep the scheduler alive
            logger.exception("Scheduled job %s failed", getattr(job, "__module__", job))

    return wrapper


def main() -> None:  # pragma: no cover - long-running entrypoint
    configure_logging(get_settings().log_level)
    logger.info(
        "Starting local scheduler (quotes every %dm, indicators every %dm). Ctrl+C to stop.",
        QUOTES_INTERVAL_MINUTES,
        INDICATORS_INTERVAL_MINUTES,
    )
    scheduler = build_scheduler()
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped.")


if __name__ == "__main__":  # pragma: no cover
    main()
