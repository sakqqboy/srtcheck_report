from django.urls import path

from app.imports import views
from app.employees import views as employee_views
from app.masterdata import views as master_views
from app.validation import views as validation_views
from app.reviews import views as review_views
from app.reports import views as report_views
from app.cause_patterns import views as cause_views

urlpatterns = [
    path("", views.home, name="home"),
    path("user/select", views.select_user, name="select_user"),
    path("user/change/", views.change_user, name="change_user"),
    path("user/logout", views.logout, name="logout"),
    path("mock/import", views.import_mock, name="import_mock"),
    path("sources/tabs", views.source_tabs, name="source_tabs"),
    path("sources/", views.sources_page, name="sources_page"),
    path("sources/my-records/", views.my_records, name="my_records"),
    path("sources/settings/", views.import_settings, name="import_settings"),
    path("sources/set-url", views.save_source_url, name="save_source_url"),
    path("sources/today/", views.today_page, name="today_page"),
    path("sources/today/<int:row_number>/save", views.save_today, name="save_today"),
    path("sources/today/save-all", views.save_today_all, name="save_today_all"),
    path("sources/import", views.import_google, name="import_google"),
    path("master/", master_views.index, name="master_index"),
    path("master/trains/", master_views.train_catalog, name="train_catalog"),
    path("master/upload", master_views.upload, name="master_upload"),
    path("master/mock", master_views.load_mock, name="master_mock"),
    path("master/<uuid:version_id>/activate", master_views.activate, name="master_activate"),
    path("employees/", employee_views.index, name="employees_index"),
    path("employees/add", employee_views.add, name="employees_add"),
    path("employees/mock", employee_views.load_mock, name="employees_mock"),
    path("employees/<uuid:employee_id>/", employee_views.edit, name="employees_edit"),
    path("employees/<uuid:employee_id>/archive", employee_views.archive, name="employees_archive"),
    path("employees/<uuid:employee_id>/restore", employee_views.restore, name="employees_restore"),
    path("review/", validation_views.queue, name="review_queue"),
    path("review/validate", validation_views.validate_latest_batch, name="review_validate_batch"),
    path("review/<uuid:revision_id>/", validation_views.detail, name="revision_detail"),
    path("review/<uuid:revision_id>/validate", validation_views.validate_one, name="revision_validate"),
    path("issues/<uuid:issue_id>/decision", review_views.issue_decision, name="issue_decision"),
    path("review/<uuid:revision_id>/accept", review_views.accept, name="revision_accept"),
    path("review/<uuid:revision_id>/revoke", review_views.revoke, name="revision_revoke"),
    path("reports/", report_views.index, name="reports_index"),
    path("cause-patterns/", cause_views.index, name="cause_patterns_index"),
    path("cause-patterns/collect", cause_views.collect, name="cause_patterns_collect"),
    path("reports/generate", report_views.generate, name="reports_generate"),
    path("reports/<uuid:job_id>/download", report_views.download, name="reports_download"),
    path("health/live", views.live, name="health_live"),
    path("health/ready", views.ready, name="health_ready"),
]
