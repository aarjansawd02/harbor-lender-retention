import json
from io import BytesIO
from types import SimpleNamespace

import pytest

from retention import wording
from retention.db import connect
from retention.facts import facts


@pytest.fixture
def case(monkeypatch):
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    row = SimpleNamespace(apr=15.32, months_left=12, tenure=55, late=1, complaints=3, contacts=2,
                          customer_id=123456, full_name="Private Name")
    labels = facts(row)
    reasons = [{"key": key, "fact": labels[key], "impact": value}
               for key, value in [("complaints", .57), ("apr", .24), ("late", -.1)]]
    return row, reasons


def valid_response(allowed):
    return {key: options[-1] for key, options in allowed.items()}


@pytest.mark.parametrize("backend", ["qwen", "ollama"])
def test_request_and_fact_check(monkeypatch, case, backend):
    row, reasons = case
    if backend == "ollama":
        monkeypatch.setenv("OLLAMA_MODEL", "tiny-local")

    def respond(req, timeout):
        assert timeout <= 35
        body = json.loads(req.data)
        assert "Private Name" not in str(body) and "123456" not in str(body)
        assert "impact" not in str(body) and "0.57" not in str(body)
        assert body["stream"] is False
        message = {"content": json.dumps(valid_response(wording.choices(row, reasons)))}
        if backend == "ollama":
            assert req.full_url.endswith("/api/chat")
            assert body["format"]["additionalProperties"] is False
            payload = {"message": message}
        else:
            assert req.full_url.endswith("/v1/chat/completions")
            assert body["response_format"]["type"] == "json_schema"
            payload = {"choices": [{"message": message}]}
        return BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr(wording.request, "build_opener", lambda *args: SimpleNamespace(open=respond))
    result = wording.reword(row, reasons)
    assert result.source == wording.provider()[0] and not result.warning
    assert "15.32%" in result.text and "1 late payment" in result.text
    assert "lower risk" in result.text and "higher risk" in result.text


@pytest.mark.parametrize("defect", ["number", "direction", "extra", "missing", "advice", "invalid"])
def test_rejects_bad_model_output(monkeypatch, case, defect):
    row, reasons = case
    answer = valid_response(wording.choices(row, reasons))
    if defect == "number":
        answer["higher"] = answer["higher"].replace("15.32", "18.60")
    elif defect == "direction":
        answer["higher"] = answer["higher"].replace("higher", "lower")
    elif defect == "extra":
        answer["action"] = "Approve"
    elif defect == "missing":
        del answer["lower"]
    elif defect == "advice":
        answer["lower"] += " Approve the offer."
    else:
        answer = None
    monkeypatch.setattr(wording, "_generate", lambda *args: answer)
    result = wording.reword(row, reasons)
    assert result.warning and result.source == "Template"
    assert "15.32%" in result.text and "Approve" not in result.text


@pytest.mark.parametrize("error", [TimeoutError(), OSError(), ValueError(), KeyError()])
def test_faults_have_labeled_fallback(monkeypatch, case, error):
    def fail(*args):
        raise error
    monkeypatch.setattr(wording, "_generate", fail)
    result = wording.reword(*case)
    assert result.source == "Template" and result.text and result.warning


def test_mismatch_stops_before_generation(monkeypatch, case):
    row, reasons = case
    row.apr = 12.01
    monkeypatch.setattr(wording, "_generate", lambda *args: pytest.fail("No call expected"))
    assert wording.reword(row, reasons).source == "Unavailable"


def test_combined_factors_share_the_correct_time_window(case):
    row, reasons = case
    reasons[-1]["impact"] = .1
    variants = wording.choices(row, reasons)["higher"]
    assert all("15.32%" in line and ", plus 3 complaints and 1 late payment" in line
               and line.count("90 days") == 1 for line in variants)


def test_lookup_rechecks_consent_and_score():
    with connect() as db, db.transaction(force_rollback=True):
        cid, reasons = db.execute("""
            SELECT customer_id, reasons FROM clean.scores JOIN clean.customers ON id=customer_id
            WHERE cohort='Review' AND consent ORDER BY rank LIMIT 1
        """).fetchone()
        row = wording.verified_snapshot(db, cid, reasons)
        assert wording.choices(row, reasons)
        assert wording.verified_snapshot(db, cid, reasons[::-1]) is None
        db.execute("UPDATE clean.customers SET consent=false WHERE id=%s", (cid,))
        assert wording.verified_snapshot(db, cid, reasons) is None
