import hashlib
import uuid

from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, F, Sum
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from . import client, services
from .models import Job
from .serializers import JobSerializer, RecordSerializer, StartSerializer


def get_job(job_id):
    try:
        return Job.objects.get(pk=uuid.UUID(job_id))
    except (ValueError, Job.DoesNotExist):
        raise NotFound("Job ID not found.")


def error(message, code, **extra):
    return Response({"detail": message, **extra}, status=code)


@extend_schema(request=StartSerializer, responses={202: JobSerializer})
@api_view(["POST"])
def start(request):
    serializer = StartSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    token = serializer.validated_data["api_token"]
    try:
        client.fetch_page(token, limit=1, retries=0)
    except client.InvalidToken as exc:
        return error(str(exc), 401)
    except client.ServiceError:
        pass  # outages are reported through the job's "failed" status
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    try:
        with transaction.atomic():
            job = Job.objects.create(token_hash=token_hash)
    except IntegrityError:
        existing = Job.objects.filter(token_hash=token_hash, status__in=Job.ACTIVE).first()
        return error("An extraction is already running for this token.", 409,
                     job_id=str(existing.id) if existing else None)
    data = JobSerializer(job).data
    services.launch(job.id, token)
    return Response(data, status=202)


@extend_schema(responses=JobSerializer)
@api_view(["GET"])
def job_status(request, job_id):
    return Response(JobSerializer(get_job(job_id)).data)


class ResultView(generics.ListAPIView):
    serializer_class = RecordSerializer

    def list(self, request, *args, **kwargs):
        job = get_job(kwargs["job_id"])
        if job.status != Job.Status.COMPLETED:
            return error(f"Results unavailable: job is {job.status}, not completed.", 409)
        page = self.paginate_queryset(job.records.all())
        return self.get_paginated_response(self.get_serializer(page, many=True).data)


@extend_schema(request=None, responses=JobSerializer)
@api_view(["POST"])
def cancel(request, job_id):
    job = get_job(job_id)
    updated = Job.objects.filter(pk=job.pk, status__in=Job.ACTIVE).update(
        status=Job.Status.CANCELLED, end_time=timezone.now())
    job.refresh_from_db()
    if not updated:
        return error(f"Job cannot be cancelled: it is {job.status}.", 409)
    return Response(JobSerializer(job).data)


@extend_schema(responses={204: None})
@api_view(["DELETE"])
def remove(request, job_id):
    job = get_job(job_id)
    if job.status in Job.ACTIVE:
        return error("Cancel the job before removing it.", 409)
    job.delete()
    return Response(status=204)


class JobListView(generics.ListAPIView):
    serializer_class = JobSerializer

    def get_queryset(self):
        jobs = Job.objects.all()
        status = self.request.query_params.get("status")
        if status:
            if status not in Job.Status.values:
                raise ValidationError({"status": "Unknown status."})
            jobs = jobs.filter(status=status)
        return jobs


@extend_schema(responses=OpenApiTypes.OBJECT)
@api_view(["GET"])
def statistics(request):
    counts = dict(Job.objects.order_by().values_list("status").annotate(Count("id")))
    totals = Job.objects.aggregate(records=Sum("record_count"))
    average = Job.objects.filter(status=Job.Status.COMPLETED).aggregate(
        value=Avg(F("end_time") - F("start_time")))["value"]
    return Response({
        "total_jobs": sum(counts.values()),
        "by_status": {s: counts.get(s, 0) for s in Job.Status.values},
        "completed_jobs": counts.get(Job.Status.COMPLETED, 0),
        "total_records": totals["records"] or 0,
        "average_extraction_seconds": average.total_seconds() if average else None,
    })


@extend_schema(responses=OpenApiTypes.OBJECT)
@api_view(["GET"])
def health(request):
    return Response({"status": "ok"})
