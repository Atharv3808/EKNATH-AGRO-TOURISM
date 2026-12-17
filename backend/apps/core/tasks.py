import logging
import os
import subprocess
from datetime import timedelta
from pathlib import Path

from celery import shared_task
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(name="apps.core.tasks.health_ping")
def health_ping() -> dict:
    """Simple Celery worker verification task."""
    return {"status": "ok", "timestamp": timezone.now().isoformat()}


def cleanup_old_backups(backup_dir: Path, retention_days: int) -> int:
    """Delete .sql.gz backup files older than `retention_days` and return count deleted."""
    if not backup_dir.exists():
        return 0
    cutoff = timezone.now().timestamp() - (retention_days * 86400)
    removed = 0
    for item in backup_dir.glob("*.sql.gz"):
        if item.is_file() and item.stat().st_mtime < cutoff:
            item.unlink()
            removed += 1
    return removed


@shared_task(name="apps.core.tasks.scheduled_daily_backup")
def scheduled_daily_backup() -> dict:
    """
    Execute daily PostgreSQL backup with configurable retention policy.
    """
    from apps.core.models import BusinessSettings

    biz_settings = BusinessSettings.objects.first()
    if biz_settings and not biz_settings.backup_enabled:
        return {"status": "skipped", "reason": "backup_disabled"}

    retention_days = biz_settings.backup_retention_days if biz_settings else 30
    backup_dir = Path(os.environ.get("BACKUP_DIR", str(settings.BASE_DIR.parent / "backups")))
    backup_dir.mkdir(parents=True, exist_ok=True)

    db_cfg = settings.DATABASES["default"]
    if "postgresql" not in db_cfg.get("ENGINE", ""):
        removed = cleanup_old_backups(backup_dir, retention_days)
        return {"status": "skipped_non_postgres", "cleaned": removed}

    timestamp = timezone.now().strftime("%Y%m%d_%H%M%S")
    out_file = backup_dir / f"{db_cfg['NAME']}_{timestamp}.sql.gz"

    env = os.environ.copy()
    env["PGPASSWORD"] = db_cfg.get("PASSWORD", "")
    cmd = (
        f"pg_dump -h {db_cfg['HOST']} -p {db_cfg['PORT']} -U {db_cfg['USER']} "
        f"-d {db_cfg['NAME']} --format=plain --no-owner --no-acl | gzip -9 > {out_file}"
    )
    subprocess.run(cmd, shell=True, check=True, env=env)
    removed = cleanup_old_backups(backup_dir, retention_days)

    logger.info("Daily backup created at %s (cleaned %d old files)", out_file, removed)
    return {
        "status": "completed",
        "file": str(out_file),
        "cleaned_old_backups": removed,
        "timestamp": timezone.now().isoformat(),
    }
