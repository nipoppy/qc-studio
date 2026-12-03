"""Tests for the landing page's resume-file list: checkpoint ordering and labels."""

import os
from datetime import datetime

import pytest

from views.landing_page import _checkpoint_stamp, _list_resume_files, _resume_file_label

pytestmark = pytest.mark.unit


def _touch(path, when: datetime):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("participant_id\n")
    ts = when.timestamp()
    os.utime(path, (ts, ts))
    return path


@pytest.fixture
def out_dir(tmp_path):
    """Checkpoints whose modification times run opposite to the timestamps in their names."""
    ckpt = tmp_path / "checkpoints"
    files = {
        "status": _touch(tmp_path / "r1_task_qc_status.tsv", datetime(2026, 1, 1)),
        "oct10": _touch(ckpt / "r1_task_checkpoint_20261010T100000Z.tsv", datetime(2026, 12, 3)),
        "oct11_derived": _touch(ckpt / "r1_task_checkpoint_20261011T100000Z_transformed.tsv", datetime(2026, 12, 2)),
        "oct12": _touch(ckpt / "r1_task_checkpoint_20261012T100000Z.tsv", datetime(2026, 12, 1)),
        "no_stamp": _touch(ckpt / "old_backup.tsv", datetime(2026, 10, 9)),
    }
    return tmp_path, files


class TestCheckpointStamp:
    @pytest.mark.parametrize(
        "name, expected",
        [
            ("r1_checkpoint_20261012T143005Z.tsv", datetime(2026, 10, 12, 14, 30, 5)),
            ("r1_checkpoint_20261012T143005.tsv", datetime(2026, 10, 12, 14, 30, 5)),
            ("r1_checkpoint_20261012T143005Z_transformed.tsv", datetime(2026, 10, 12, 14, 30, 5)),
            ("r1_checkpoint_20261399T999999Z.tsv", None),
            ("old_backup.tsv", None),
        ],
    )
    def test_parses_filename_timestamp(self, tmp_path, name, expected):
        assert _checkpoint_stamp(tmp_path / name) == expected


class TestListResumeFiles:
    def test_status_first_then_checkpoints_by_filename_timestamp(self, out_dir):
        base, files = out_dir
        _, listed = _list_resume_files(str(base))
        order = [files[k] for k in ("status", "oct12", "oct11_derived", "oct10", "no_stamp")]
        assert listed == [p.resolve() for p in order]

    def test_missing_out_dir_lists_nothing(self, tmp_path):
        assert _list_resume_files(str(tmp_path / "absent"))[1] == []


class TestResumeFileLabel:
    def test_checkpoint_label_leads_with_filename_timestamp(self, out_dir):
        base, files = out_dir
        label = _resume_file_label(base.resolve(), files["oct12"].resolve())
        assert label == "2026-10-12 10:00:00 · checkpoints/r1_task_checkpoint_20261012T100000Z.tsv"

    def test_other_files_lead_with_modification_time(self, out_dir):
        base, files = out_dir
        assert _resume_file_label(base.resolve(), files["status"].resolve()) == "2026-01-01 00:00:00 · r1_task_qc_status.tsv"
        assert _resume_file_label(base.resolve(), files["no_stamp"].resolve()) == "2026-10-09 00:00:00 · checkpoints/old_backup.tsv"
