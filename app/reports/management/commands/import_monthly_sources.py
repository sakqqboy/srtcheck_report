"""Import owner-authorized, read-only monthly CSV captures into the local dashboard."""
import json
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from app.cause_patterns.baseline import MONTH_TABS, SPREADSHEET_ID
from app.reports.monthly import capture_source


class Command(BaseCommand):
    help = "Import the owner's Jan–Nov 2026 monthly captures; never changes Sheets or review acceptances"

    def add_arguments(self, parser):
        parser.add_argument("--directory", required=True)

    def handle(self, *args, **options):
        if settings.APP_ENV != "dev":
            raise CommandError("This capture importer is local-only")
        directory = Path(options["directory"])
        for number, (title, gid) in enumerate((*MONTH_TABS, ("พ.ย. 69", 1883953716)), 1):
            payload = json.loads((directory / f"{gid}.json").read_text(encoding="utf-8"))
            if payload["spreadsheet_id"] != SPREADSHEET_ID or payload["sheet_id"] != gid:
                raise CommandError("Capture source does not match the owner-selected tab")
            capture = capture_source(payload, date(2026, number, 1))
            self.stdout.write(json.dumps({"month": capture.month.isoformat(), "title": title, "rows": len(capture.rows),
                                         "quality": capture.quality, "capture": str(capture.id)}, ensure_ascii=False))
