# Data Extraction Service

Django REST backend that extracts contacts from HubSpot as background jobs.

## Setup
```bash
python -m venv venv
venv\Scripts\activate            # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env           # macOS/Linux: cp .env.example .env
python manage.py migrate
python manage.py seed_data       # optional sample jobs
python manage.py runserver
```
Swagger UI: http://127.0.0.1:8000/api/docs/ (schema at `/api/schema/`)

## Endpoints (prefix `/api/v1`)
| Method | Path | Purpose |
|---|---|---|
| POST | `/scan/start` | Body `{"api_token": "..."}`; returns 202 and `job_id` |
| GET | `/scan/status/<job_id>` | Job status and errors |
| GET | `/scan/result/<job_id>?limit=&offset=` | Records of a completed job |
| POST | `/scan/cancel/<job_id>` | Cancel a pending or running job |
| DELETE | `/scan/remove/<job_id>` | Delete a finished job and its data |
| GET | `/jobs/jobs?status=` | List jobs |
| GET | `/jobs/statistics` | Totals and average duration |
| GET | `/health` | Health check |

Errors: 400 invalid input, 401 bad token, 404 unknown job, 409 wrong state or duplicate.

## Real extraction
Create a HubSpot private app with `crm.objects.contacts.read` in a test account and send its token to `/scan/start`.

## Tests
`python manage.py test` (the HubSpot API is mocked).

## Limitations
- The API has no user authentication, so run it locally only.
- Jobs run in threads; after a server restart, cancel any unfinished job. Use Celery in production.
