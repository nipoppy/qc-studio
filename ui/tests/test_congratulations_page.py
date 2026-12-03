"""Tests for congratulations page export path helpers and export behavior."""

from unittest.mock import patch

import pytest
import streamlit as st

from models import QCRecord
from views.congratulations_page import (
    _default_congrats_export_path,
    _resolve_congrats_export_file_path,
    _export_qc_results,
    _require_overwrite_confirmation,
)

pytestmark = pytest.mark.unit


def test_default_congrats_export_path_uses_out_dir_and_rater_id(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = _default_congrats_export_path("relative/run", "Rater42")
    assert path.endswith("rater42_qc_all_tasks_qc_status.tsv")
    assert path == str((tmp_path / "relative" / "run" / "rater42_qc_all_tasks_qc_status.tsv").resolve())


def test_default_congrats_export_path_normalizes_task_slug_case(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = _default_congrats_export_path("relative/run", "Rater42", qc_pipeline="fmriprep", qc_task="Anat_WF_QC")
    assert path.endswith("rater42_fmriprep_anat_wf_qc_qc_status.tsv")


def test_require_overwrite_confirmation_prompts_before_overwriting_existing_file(tmp_path):
    existing = tmp_path / "existing.tsv"
    existing.write_text("already here")
    state = {}

    with patch.object(st, "session_state", state):
        assert _require_overwrite_confirmation(existing, "Exported QC results") is False
        assert state["_pending_overwrite_path"] == str(existing)


def test_require_overwrite_confirmation_allows_confirmed_overwrite(tmp_path):
    existing = tmp_path / "existing.tsv"
    existing.write_text("already here")
    state = {"_pending_overwrite_path": str(existing)}

    with patch.object(st, "session_state", state):
        assert _require_overwrite_confirmation(existing, "Exported QC results") is True
        assert "_pending_overwrite_path" not in state


def test_overwrite_confirm_button_resets_pending_state_after_export(tmp_path):
    existing = tmp_path / "existing.tsv"
    existing.write_text("already here")
    state = {"_pending_overwrite_path": str(existing)}

    with patch.object(st, "session_state", state):
        assert _require_overwrite_confirmation(existing, "Exported QC results") is True
        assert "_pending_overwrite_path" not in state


def test_resolve_congrats_export_file_path_honors_custom_file_path(tmp_path):
    custom_file = tmp_path / "custom" / "QC_status.csv"
    resolved = _resolve_congrats_export_file_path(str(tmp_path), "rater42", str(custom_file))
    assert resolved == custom_file


def test_resolve_congrats_export_file_path_directory_uses_active_pipeline_and_task(tmp_path):
    custom_dir = tmp_path / "custom"
    resolved = _resolve_congrats_export_file_path(
        str(tmp_path),
        "rater42",
        str(custom_dir),
        qc_pipeline="fmriprep",
        qc_task="anat_wf_qc",
    )
    assert resolved == custom_dir / "rater42_fmriprep_anat_wf_qc_qc_status.tsv"


def test_export_qc_results_uses_custom_path_and_sets_success_message(tmp_path):
    state = {}
    record = QCRecord(
        participant_id="sub-CMH0001",
        session_id="ses-01",
        qc_task="anat_wf_qc",
        pipeline="fmriprep",
        timestamp="2026-09-03 12:00:00",
        rater_id="rater42",
        rater_experience="Expert (>5 years)",
        rater_fatigue="Not at all",
        final_qc="PASS",
        notes="",
    )
    custom_file = tmp_path / "saved" / "QC_status.csv"

    with patch.object(st, "session_state", state):
        _export_qc_results(
            "rater42",
            str(tmp_path),
            [record],
            True,
            save_file_path=str(custom_file),
        )

    assert custom_file.exists()
    kind, msg = state["_pending_export_msg"]
    assert kind == "success"
    assert str(custom_file) in msg


class TestSessionSummarySubjectCounts:
    """Subject-level stats table on the congratulations page."""

    @staticmethod
    def _subject_counts(records):
        from unittest.mock import MagicMock

        from views import congratulations_page

        fake_st = MagicMock()
        fake_st.columns.return_value = (MagicMock(), MagicMock())
        with patch.object(congratulations_page, "st", fake_st):
            congratulations_page._display_session_summary("r1", "task", records)
        table = fake_st.table.call_args_list[0].args[0]
        return table.iloc[0].to_dict()

    def test_single_scale_missing_counts_as_all_missing(self):
        records = [
            {"final_qc": "MISSING", "ratings": None},
            {"final_qc": "missing", "ratings": None},
            {"final_qc": "PASS", "ratings": None},
            {"final_qc": "", "ratings": None},
        ]
        assert self._subject_counts(records) == {"PASS": 1, "All-Missing": 2, "Unrated": 1}

    def test_multifacet_all_missing_shares_the_bucket(self):
        records = [
            {"final_qc": "", "ratings": {"a": "MISSING", "b": "MISSING"}},
            {"final_qc": "MISSING", "ratings": None},
        ]
        assert self._subject_counts(records) == {"All-Missing": 2}
