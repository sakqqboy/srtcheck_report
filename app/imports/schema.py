"""Versioned source layouts; historical snapshots retain their original meaning."""

PID_COLUMNS = "ABCDEFGH"
GOOGLE_IMPORT_COLUMNS = "ABCDEFGHLMNO"
GOOGLE_READ_COLUMNS = "ABCDEFGHIJKLMNO"
LEGACY_COLUMNS = "ABCDEFGHIJKLMNOPQRST"
PID_HEADERS = {
    "A": "ชื่อ", "B": "วัน/เดือน/ปี", "C": "จำนวนประกาศ", "D": "เลขขบวน",
    "E": "PID", "F": "เวลาแจ้งประกาศ", "G": "G", "H": "สาย",
}
TTS_HEADERS = {"L": "จำนวนเหตุ", "M": "TTS", "N": "เวลาแจ้งเหตุT", "O": "ช้า\n (นาที)"}


def channel_config(channel, columns=LEGACY_COLUMNS):
    if channel == "PID":
        return {"sequence": "C", "text": "E", "time": "F", "delay": None,
                "presence": "CDEF", "content": "ABCDEFGHIJK"}
    if channel != "TTS":
        raise ValueError("Unsupported channel")
    if columns == GOOGLE_IMPORT_COLUMNS:
        return {"sequence": "L", "text": "M", "time": "N", "delay": "O", "presence": "LMNO", "content": "ABLMNO"}
    return {"sequence": "M", "text": "N", "time": "O", "delay": "P", "presence": "MNOP", "content": "ABMNOPQK"}


def snapshot_columns(snapshot):
    return snapshot.batch.coverage.get("columns", LEGACY_COLUMNS)
