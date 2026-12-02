import json
from unittest.mock import Mock

import pytest

from app.translation import offline
from app.translation.services import translate


@pytest.mark.django_db
@pytest.mark.parametrize("text,engine,number", [
    ("ขบวนรถพิเศษโดยสาร ที่ 744", "offline", "744"),
    ("ขบวนรถพิเศษโดยสารที่๗๔๕", "local", "745"),
])
def test_numbered_special_passenger_fragment_uses_no_without_model(monkeypatch, text, engine, number):
    monkeypatch.setattr(offline, "translate_sentence", Mock(side_effect=AssertionError("No model needed for a complete known phrase")))
    draft = translate(text, engine)
    assert draft.text == f"The special passenger train No. {number}"
    assert draft.copy_allowed


@pytest.mark.django_db
def test_special_train_phrase_survives_both_model_passes_and_keeps_location_time(monkeypatch):
    model = Mock()
    model.tokenize.return_value = [1]
    def complete(**kwargs):
        if model.create_chat_completion.call_count == 1:
            payload = json.loads(kwargs["messages"][1]["content"].removesuffix("\n/no_think"))
            assert "ขบวนรถพิเศษโดยสาร" not in payload["text"]
            assert "TRAIN_A" in payload["text"] and "STATION_A" in payload["text"]
        return {"choices": [{"finish_reason": "stop", "message": {"content": "TRAIN_A will arrive at STATION_A at 10:30."}}]}
    model.create_chat_completion.side_effect = complete
    monkeypatch.setattr(offline, "available", lambda: True)
    monkeypatch.setattr(offline, "_engine", lambda: model)
    offline._generate.cache_clear()
    try:
        draft = translate("ขบวนรถพิเศษโดยสาร ที่ 744 จะถึงสถานีสวี เวลา 10:30 น.", "offline")
        assert draft.text == "The special passenger train No. 744 will arrive at Sawi at 10:30."
        assert draft.copy_allowed
        assert model.create_chat_completion.call_count == 2
    finally:
        offline._generate.cache_clear()


@pytest.mark.django_db
def test_wrong_at_before_train_number_is_flagged(monkeypatch):
    monkeypatch.setattr("app.translation.services._call_openai", lambda text, terms: ("The special passenger train at 744 will arrive at Sawi at 10:30.", []))
    draft = translate("ขบวนรถพิเศษโดยสาร ที่ 744 จะถึงสถานีสวี เวลา 10:30 น.", "ai")
    assert not draft.copy_allowed
    assert any("No. ไม่ใช่ at" in note for note in draft.warnings)
