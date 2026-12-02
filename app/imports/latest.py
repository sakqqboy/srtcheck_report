"""Latest observed value for each source row, across immutable import batches."""

from .models import SourceRowSnapshot


def latest_row_snapshots(spreadsheet_id, sheet_id):
    snapshots = SourceRowSnapshot.objects.select_related("batch__mapping", "batch__source").filter(
        batch__source__spreadsheet_id=spreadsheet_id,
        batch__sheet_id=sheet_id,
        batch__status="staged",
    ).order_by("-batch__completed_at", "-batch__started_at", "-batch_id")
    latest = {}
    for snapshot in snapshots.iterator(chunk_size=500):
        latest.setdefault(snapshot.row_number, snapshot)
    return latest
