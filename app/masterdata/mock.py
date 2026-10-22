"""Synthetic references for local workflow demonstrations only."""

import io

from openpyxl import Workbook


def mock_master_bytes():
    workbook = Workbook()
    causes = workbook.active
    causes.title = "ศูนย์เหตุ"
    causes["A7"] = "เหตุจำลอง"
    causes["B7"] = "Synthetic incident"
    causes["D8"] = 1
    causes["E8"] = "รอขบวนจำลอง"
    causes["F8"] = "Synthetic wait"
    trains = workbook.create_sheet("ขบวนรถ")
    for row, number in enumerate((37, 45, 630), start=3):
        trains[f"A{row}"] = number
        trains[f"B{row}"] = "จำลอง"
    stations = workbook.create_sheet("จอรหัสสถานี")
    stations["A3"] = "จล."
    stations["B3"] = "สถานีจำลอง"
    stations["C3"] = "0001"
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()
