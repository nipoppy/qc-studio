"""Coverage for opt-in, identifier-free QC workflow events."""

from unittest.mock import patch

from utils import event_log
from utils.export import save_qc_results_to_csv


def test_events_are_quiet_by_default(monkeypatch):
    monkeypatch.delenv("QC_STUDIO_LOG_EVENTS", raising=False)
    with patch.object(event_log._logger, "info") as info:
        event_log.log_event("navigation_next", to_page=2)
    info.assert_not_called()


def test_events_emit_counts_but_no_free_form_values(monkeypatch):
    monkeypatch.setenv("QC_STUDIO_LOG_EVENTS", "1")
    with patch.object(event_log._logger, "info") as info:
        event_log.log_event("navigation_next", to_page=2, blocked=False, participant_id=12345, path="/private/data")
        event_log.log_event("sub-secret", to_page=2)

    info.assert_called_once()
    _, event, fields = info.call_args.args
    assert event == "navigation_next"
    assert "to_page=2" in fields
    assert "blocked=False" in fields
    assert "sub-secret" not in fields
    assert "participant_id" not in fields
    assert "12345" not in fields
    assert "/private/data" not in fields


def test_export_event_reports_merge_counts_without_identifiers(tmp_path, qc_record_sample):
    target = tmp_path / "private-subject-name.tsv"
    with patch("utils.export.log_event") as emit:
        save_qc_results_to_csv(target, [qc_record_sample])
        save_qc_results_to_csv(target, [qc_record_sample])

    assert emit.call_count == 2
    assert emit.call_args.args == ("export_written",)
    assert emit.call_args.kwargs == {"new_rows": 1, "existing_rows": 1, "written_rows": 1, "deduplicated": 1}
