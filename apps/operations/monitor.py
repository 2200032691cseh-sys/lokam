from datetime import timedelta

from django.db.models import Min
from django.utils import timezone

from apps.accounts.models import AuthThrottle
from apps.integrations.models import ProviderSyncState
from apps.jobs.models import BackgroundJob


def snapshot(backup, now):
    pending = BackgroundJob.objects.filter(
        state=BackgroundJob.State.READY, available_at__lte=now
    ).aggregate(oldest=Min("available_at"))["oldest"]
    age = (
        max(0, round(now.timestamp() - backup.stat().st_mtime))
        if backup.is_file()
        else None
    )
    available = BackgroundJob.objects.filter(created_at__gte=now - timedelta(days=1))
    return {
        "oldest_due_seconds": round((now - pending).total_seconds()) if pending else 0,
        "failed_jobs": available.filter(state=BackgroundJob.State.FAILED).count(),
        "expired_leases": BackgroundJob.objects.filter(
            state=BackgroundJob.State.RUNNING, lease_until__lt=now
        ).count(),
        "provider_circuits": ProviderSyncState.objects.filter(
            blocked_until__gt=now
        ).count(),
        "auth_pressure_buckets": AuthThrottle.objects.filter(
            expires_at__gt=now, count__gte=5
        ).count(),
        "backup_file_age_seconds": age,
    }


def conditions(metrics):
    alerts = [
        key
        for key in (
            "failed_jobs",
            "expired_leases",
            "provider_circuits",
            "auth_pressure_buckets",
        )
        if metrics[key]
    ]
    if metrics["oldest_due_seconds"] >= 300:
        alerts.append("job_lag")
    age = metrics["backup_file_age_seconds"]
    if age is None or age >= 86400:
        alerts.append("backup_age")
    return alerts


def sample(backup):
    metrics = snapshot(backup, timezone.now())
    return {"metrics": metrics, "alerts": conditions(metrics)}
