from rest_framework import serializers

from .models import Job, Record


class StartSerializer(serializers.Serializer):
    api_token = serializers.RegexField(r"^[A-Za-z0-9._\-]{10,512}$", write_only=True)


class JobSerializer(serializers.ModelSerializer):
    job_id = serializers.UUIDField(source="id")

    class Meta:
        model = Job
        fields = ["job_id", "status", "record_count", "error", "created_at", "start_time", "end_time"]


class RecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = Record
        fields = ["id_from_service", "email", "first_name", "last_name"]
