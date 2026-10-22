"""Validated, versioned URL for the currently selected monthly Google Sheet."""

import re
from urllib.parse import parse_qs, urlparse

from django.db import transaction

from .models import ImportSourceSetting


class SourceSettingConflict(ValueError):
    pass


def parse_sheet_url(value):
    value = (value or "").strip()
    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.netloc != "docs.google.com" or parsed.username or parsed.password:
        raise ValueError("กรุณาใช้ URL ของ Google Sheets ที่ขึ้นต้นด้วย https://docs.google.com/spreadsheets/d/")
    match = re.fullmatch(r"/spreadsheets/d/([A-Za-z0-9_-]+)(?:/edit)?/?", parsed.path)
    if not match:
        raise ValueError("URL ของ Google Sheets ไม่ถูกต้อง")
    query_gids = parse_qs(parsed.query).get("gid", [])
    fragment_gids = parse_qs(parsed.fragment).get("gid", [])
    gids = query_gids + fragment_gids
    if not gids or any(not gid.isdecimal() for gid in gids) or len(set(gids)) != 1:
        raise ValueError("URL ต้องมี gid ของแท็บเดียวกัน")
    sheet_id = int(gids[0])
    if sheet_id > 2_147_483_647:
        raise ValueError("gid ไม่ถูกต้อง")
    spreadsheet_id = match.group(1)
    canonical = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit?gid={sheet_id}#gid={sheet_id}"
    return canonical, spreadsheet_id, sheet_id


def current_source():
    return ImportSourceSetting.objects.filter(pk=1).first()


@transaction.atomic
def set_source_url(value, expected_version):
    url, spreadsheet_id, sheet_id = parse_sheet_url(value)
    setting = ImportSourceSetting.objects.select_for_update().filter(pk=1).first()
    if setting is None:
        if str(expected_version) not in ("", "0", "None"):
            raise SourceSettingConflict("ข้อมูลตั้งค่าเปลี่ยนแล้ว กรุณาโหลดหน้าใหม่")
        return ImportSourceSetting.objects.create(url=url, spreadsheet_id=spreadsheet_id, sheet_id=sheet_id)
    if str(setting.lock_version) != str(expected_version):
        raise SourceSettingConflict("ข้อมูลตั้งค่าเปลี่ยนแล้ว กรุณาโหลดหน้าใหม่")
    if (setting.spreadsheet_id, setting.sheet_id) == (spreadsheet_id, sheet_id):
        return setting
    setting.url = url
    setting.spreadsheet_id = spreadsheet_id
    setting.sheet_id = sheet_id
    setting.lock_version += 1
    setting.save(update_fields=["url", "spreadsheet_id", "sheet_id", "lock_version", "updated_at"])
    return setting
