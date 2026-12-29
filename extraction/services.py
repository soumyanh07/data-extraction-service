import logging
import threading

from django.db import connection, transaction
from django.utils import timezone

from . import client
from .models import Job, Record

logger = logging.getLogger(__name__)


def run_extraction(job_id, token):
    jobs = Job.objects.filter(pk=job_id)
    started = jobs.filter(status=Job.Status.PENDING).update(
        status=Job.Status.IN_PROGRESS, start_time=timezone.now())
    if not started:
        return
    running = jobs.filter(status=Job.Status.IN_PROGRESS)
    try:
        after = None
        while True:
            page = client.fetch_page(token, after)
            with transaction.atomic():
                job = running.select_for_update().first()
                if job is None:  # cancelled while fetching
                    return
                rows = []
                for item in page.get("results", []):
                    props = item.get("properties", {})
                    rows.append(Record(
                        job=job,
                        id_from_service=item["id"],
                        email=props.get("email") or "",
                        first_name=props.get("firstname") or "",
                        last_name=props.get("lastname") or "",
                    ))
                Record.objects.bulk_create(rows)
                job.record_count += len(rows)
                job.save(update_fields=["record_count"])
            after = page.get("paging", {}).get("next", {}).get("after")
            if not after:
                break
        running.update(status=Job.Status.COMPLETED, end_time=timezone.now())
    except Exception as exc:
        logger.exception("Extraction %s failed", job_id)
        message = str(exc) if isinstance(exc, client.ServiceError) else "Unexpected extraction error."
        running.update(status=Job.Status.FAILED, error=message, end_time=timezone.now())


def launch(job_id, token):
    def target():
        try:
            run_extraction(job_id, token)
        finally:
            connection.close()

    threading.Thread(target=target, daemon=True).start()
