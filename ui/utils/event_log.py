"""Opt-in, identifier-free runtime events for local QC workflow debugging."""

import logging
import os


_logger = logging.getLogger("qc_studio.events")
_EVENTS = frozenset(
    {
        "run_context_resolved",
        "navigation_previous",
        "navigation_next",
        "qc_records_saved",
        "cohort_complete",
        "export_written",
        "montage_missing",
    }
)
_FIELDS = frozenset(
    {
        "pages",
        "tasks",
        "resumed",
        "page",
        "from_page",
        "to_page",
        "blocked",
        "records",
        "files",
        "new_rows",
        "existing_rows",
        "written_rows",
        "deduplicated",
    }
)
_logger.propagate = False
_logger.setLevel(logging.INFO)
if not _logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("QC-Studio %(levelname)s: %(message)s"))
    _logger.addHandler(handler)


def log_event(event: str, **fields: int | bool) -> None:
    """Write an event when QC_STUDIO_LOG_EVENTS=1.

    Only approved numeric and boolean fields are emitted, so callers cannot
    accidentally include participant IDs, paths, notes, or other user content.
    """
    if os.environ.get("QC_STUDIO_LOG_EVENTS") != "1" or event not in _EVENTS:
        return

    safe_fields = " ".join(f"{key}={value}" for key, value in fields.items() if isinstance(value, (int, bool)) and key in _FIELDS)
    _logger.info("%s%s", event, f" {safe_fields}" if safe_fields else "")
