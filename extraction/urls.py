from django.urls import path

from . import views

urlpatterns = [
    path("scan/start", views.start),
    path("scan/status/<str:job_id>", views.job_status),
    path("scan/result/<str:job_id>", views.ResultView.as_view()),
    path("scan/cancel/<str:job_id>", views.cancel),
    path("scan/remove/<str:job_id>", views.remove),
    path("jobs/jobs", views.JobListView.as_view()),
    path("jobs/statistics", views.statistics),
    path("health", views.health),
]
