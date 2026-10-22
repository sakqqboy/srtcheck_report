from app.validation.translation_check import inspect_pid_translation, split_pid


THAI = "ข.38/46 ล่าช้า 20 นาที คาดการณ์ถึงสถานีคลองขนาน เวลา 00:28 น. เนื่องจากเหตุรอหลีกขบวนรถ"
GOOD = "Train 38/46 delayed 20 min, expected at Khlong Khanan around 00:28 due to waiting for another train to pass."


def test_supported_translation_checks_facts_without_rewriting_correct_english():
    result = inspect_pid_translation(f"{THAI}\n\n{GOOD}")
    assert result["status"] == "checked_facts"
    assert result["thai"] == THAI
    assert result["english"] == GOOD
    assert result["suggestion"] is None


def test_wrong_translation_is_flagged_and_gets_an_independent_draft():
    wrong = "Train 37 delayed 30 min, expected at Phetchaburi around 00:29 due to passing through a construction zone."
    result = inspect_pid_translation(f"{THAI}\n\n{wrong}")
    assert result["status"] == "mismatch"
    assert len(result["issues"]) == 5
    assert result["english"] == wrong
    assert result["suggestion"] == (
        "Train 38/46 is delayed by 20 minutes and is expected to arrive at Khlong Khanan "
        "at 00:28 due to waiting for another train to pass."
    )


def test_missing_translation_and_unsupported_prose_keep_uncertainty():
    missing = inspect_pid_translation(THAI)
    assert missing["status"] == "mismatch"
    assert missing["suggestion"]
    unsupported = inspect_pid_translation("แจ้งเหตุ 07:23 น. ขบวนรถธรรมดา ที่ 202 รถจักรขัดข้อง\n\nTrain 202 has a locomotive malfunction.")
    assert unsupported["status"] == "unknown"
    assert unsupported["suggestion"] is None
    assert split_pid("") == ("", "")
