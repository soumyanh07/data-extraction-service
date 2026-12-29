from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from extraction.models import Job, Record


class Command(BaseCommand):
    help = "Create sample pending, completed and cancelled jobs."

    def handle(self, *args, **options):
        now = timezone.now()
        for status, count in [("pending", 0), ("completed", 120), ("cancelled", 0)]:
            job, created = Job.objects.get_or_create(
                token_hash=f"seed-{status}",
                defaults={"status": status, "record_count": count,
                          "start_time": now - timedelta(seconds=30), "end_time": now},
            )
            if created:
                Record.objects.bulk_create([
                    Record(job=job, id_from_service=str(i), email=f"user{i}@example.com",
                           first_name="Test", last_name=f"User{i}")
                    for i in range(count)
                ])
            self.stdout.write(f"{status}: {job.id}")
