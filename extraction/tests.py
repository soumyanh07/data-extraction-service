from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from rest_framework.test import APITestCase

from . import client, services
from .models import Job

TOKEN = {"api_token": "test-token-123456"}
PAGE = {"results": [{"id": "1", "properties": {"email": "a@example.com"}}]}


class SeededTests(APITestCase):
    def setUp(self):
        call_command("seed_data", stdout=StringIO())
        self.jobs = {j.status: j for j in Job.objects.all()}

    def url(self, action, status):
        return f"/api/v1/scan/{action}/{self.jobs[status].id}"

    def test_results_are_paginated(self):
        data = self.client.get(self.url("result", "completed") + "?limit=10").json()
        self.assertEqual((data["count"], len(data["results"])), (120, 10))

    def test_state_rules(self):
        self.assertEqual(self.client.get(self.url("result", "pending")).status_code, 409)
        self.assertEqual(self.client.post(self.url("cancel", "completed")).status_code, 409)
        self.assertEqual(self.client.delete(self.url("remove", "pending")).status_code, 409)
        self.assertEqual(self.client.post(self.url("cancel", "pending")).json()["status"], "cancelled")

    def test_remove_and_unknown_ids(self):
        self.assertEqual(self.client.delete(self.url("remove", "completed")).status_code, 204)
        self.assertEqual(self.client.get(self.url("status", "completed")).status_code, 404)
        self.assertEqual(self.client.get("/api/v1/scan/status/' OR 1=1").status_code, 404)

    def test_list_statistics_health(self):
        self.assertEqual(self.client.get("/api/v1/jobs/jobs").json()["count"], 3)
        stats = self.client.get("/api/v1/jobs/statistics").json()
        self.assertEqual((stats["total_jobs"], stats["completed_jobs"]), (3, 1))
        self.assertEqual(self.client.get("/api/v1/health").json(), {"status": "ok"})


@patch.object(services, "launch")
@patch.object(client, "fetch_page", return_value=PAGE)
class ExtractionTests(APITestCase):
    def start(self, body=TOKEN):
        return self.client.post("/api/v1/scan/start", body, format="json")

    def test_start_extract_and_duplicate(self, fetch, launch):
        response = self.start()
        self.assertEqual(response.status_code, 202)
        self.assertEqual(self.start().status_code, 409)
        services.run_extraction(response.json()["job_id"], TOKEN["api_token"])
        job = Job.objects.get()
        self.assertEqual((job.status, job.record_count), ("completed", 1))

    def test_bad_tokens(self, fetch, launch):
        self.assertEqual(self.start({}).status_code, 400)
        fetch.side_effect = client.InvalidToken("Invalid or unauthorized API token.")
        self.assertEqual(self.start().status_code, 401)

    def test_provider_outage_fails_job(self, fetch, launch):
        fetch.side_effect = client.ServiceError("Could not reach the service provider.")
        job_id = self.start().json()["job_id"]
        with self.assertLogs("extraction.services", "ERROR"):
            services.run_extraction(job_id, TOKEN["api_token"])
        self.assertEqual(Job.objects.get().status, "failed")
