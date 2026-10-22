"""Run queued local report jobs once; useful after an interrupted request."""

from django.core.management.base import BaseCommand

from app.reports.models import ReportJob
from app.reports.services import process_report_job


class Command(BaseCommand):
    help = "Process queued local DOCX report jobs"

    def handle(self, *args, **options):
        ids = list(ReportJob.objects.filter(status="queued").values_list("id", flat=True))
        for job_id in ids:
            process_report_job(job_id)
        self.stdout.write(f"Processed {len(ids)} queued report jobs")
