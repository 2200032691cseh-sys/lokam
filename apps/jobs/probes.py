from apps.jobs.services import active_lease


def staging_probe(job):
    if job.owner_id is not None or not active_lease(job.pk, job.lease_token).exists():
        raise ValueError("Worker probe lease unavailable.")
