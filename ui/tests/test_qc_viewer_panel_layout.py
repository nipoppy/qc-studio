"""Tests for display_qc_viewers' panel-layout branch selection.

Kept separate from test_qc_viewer.py, which currently fails to collect
(pre-existing, unrelated: missing AUTOPLAY_ADVANCE_GRACE_SECONDS import).
"""

from unittest.mock import MagicMock, patch

import pytest
import streamlit
from packaging.version import Version
from streamlit.runtime.state.safe_session_state import SafeSessionState
from streamlit.testing.v1 import AppTest

from components import qc_viewer
from managers.session_manager import SessionManager

pytestmark = pytest.mark.unit


@pytest.fixture
def patched_layout(monkeypatch):
    """Stub every collaborator display_qc_viewers calls into, so only the
    branch-selection logic itself is under test."""
    monkeypatch.setattr(qc_viewer, "parse_qc_config", lambda *a, **k: {"display_name": "Task", "base_mri_image_path": None})
    monkeypatch.setattr(qc_viewer, "_display_montage_panel", MagicMock())
    monkeypatch.setattr(qc_viewer, "display_iqm_distribution_panel", MagicMock())
    monkeypatch.setattr(qc_viewer, "_display_niivue_with_secondary_panel", MagicMock())
    monkeypatch.setattr(qc_viewer, "_display_niivue_full_width", MagicMock())
    monkeypatch.setattr(qc_viewer, "_display_qc_rating_for_task", MagicMock())
    monkeypatch.setattr(qc_viewer, "_render_autoplay_countdown_main_banner", MagicMock())
    monkeypatch.setattr(qc_viewer.st, "subheader", MagicMock())
    monkeypatch.setattr(qc_viewer.st, "divider", MagicMock())
    return qc_viewer


def _call(selected_panels):
    with patch.object(SessionManager, "get_selected_panels", return_value=selected_panels):
        qc_viewer.display_qc_viewers(
            dataset_dir="sample_data",
            qc_config_path="qc.json",
            substitution_values={},
            participant_id="sub-CMH0001",
            session_id="ses-01",
            qc_pipeline="mriqc",
            qc_task="dwi_iqm_qc",
        )


def test_qc_page_no_longer_repeats_sidebar_context_on_main_page(patched_layout):
    """The main QC page should not duplicate the sidebar metadata now that it lives in the sidebar."""
    _call({"niivue": False, "montage": True, "iqm": False})

    patched_layout.st.subheader.assert_not_called()


def test_niivue_secondary_panel_renders_panel_caption():
    """The side-by-side Niivue panel should include its own visible title caption."""
    mock_st = MagicMock()
    mock_st.columns.return_value = (MagicMock(), MagicMock())

    with (
        patch.object(qc_viewer, "st", mock_st),
        patch.object(qc_viewer, "_display_niivue_with_controls"),
    ):
        qc_viewer._display_niivue_with_secondary_panel(
            dataset_dir="/data",
            selected_panels={"montage": True, "iqm": False},
            qc_config={"base_mri_image_path": "/tmp/base.nii.gz", "overlay_mri_image_path": None},
            participant_id="sub-CMH0001",
            session_id="ses-01",
            task_suffix="",
            qc_config_path="/tmp/qc.json",
        )

    assert any(call.args[0] == "3D MRI (Niivue)" for call in mock_st.caption.call_args_list)


@pytest.mark.parametrize("with_montage", [False, True])
def test_niivue_setting_updates_viewer_in_its_own_fragment(with_montage):
    def app(with_montage):
        import streamlit as st
        from components import qc_viewer

        st.session_state.page_runs = st.session_state.get("page_runs", 0) + 1
        config = {"overlay_mri_image_path": "mask.nii.gz"}
        if with_montage:
            qc_viewer._display_niivue_with_secondary_panel(".", {"montage": True}, config)
        else:
            qc_viewer._display_niivue_full_width(".", config)

    with (
        patch.object(qc_viewer, "_display_montage_panel"),
        patch.object(qc_viewer.NiivueViewerManager, "render_viewer") as viewer,
        patch.object(SafeSessionState, "register_widget", autospec=True, side_effect=SafeSessionState.register_widget) as register_widget,
    ):
        at = AppTest.from_function(app, args=(with_montage,)).run()
        assert not at.exception
        assert viewer.call_args.args[2].show_overlay

        mode = at.selectbox(key="niivue_ctrl_view_mode_default")
        # Even when AppTest only supports full reruns, Streamlit registers the
        # fragment that owns each widget. A page-level widget has no fragment ID.
        metadata = next(call.args[1] for call in register_widget.call_args_list if call.args[1].id == mode.id)
        assert metadata.fragment_id

        mode.select("axial").run()
        assert not at.exception
        assert viewer.call_args.args[2].view_mode == "axial"
        # Older AppTest versions always run the full script on widget changes.
        if Version(streamlit.__version__) >= Version("1.68"):
            assert at.session_state.page_runs == 1


def test_montage_and_iqm_both_render_when_no_niivue_image(patched_layout):
    """A task with no base_mri_image_path (so task_has_niivue is False) and
    both Montage and IQM panels selected should render both, not just Montage.

    Regression test: the elif-chain used to only have single-panel branches
    for the no-niivue case, so Montage (checked by default) always won and IQM
    silently never rendered even when its checkbox was also checked."""
    _call({"niivue": False, "montage": True, "iqm": True})

    patched_layout._display_montage_panel.assert_called_once()
    patched_layout.display_iqm_distribution_panel.assert_called_once()


def test_montage_only_renders_montage_when_no_niivue_image(patched_layout):
    _call({"niivue": False, "montage": True, "iqm": False})

    patched_layout._display_montage_panel.assert_called_once()
    patched_layout.display_iqm_distribution_panel.assert_not_called()


def test_iqm_only_renders_iqm_when_no_niivue_image(patched_layout):
    _call({"niivue": False, "montage": False, "iqm": True})

    patched_layout._display_montage_panel.assert_not_called()
    patched_layout.display_iqm_distribution_panel.assert_called_once()


def test_neither_renders_when_no_niivue_image_and_nothing_selected(patched_layout):
    _call({"niivue": False, "montage": False, "iqm": False})

    patched_layout._display_montage_panel.assert_not_called()
    patched_layout.display_iqm_distribution_panel.assert_not_called()
