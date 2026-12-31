"""The `clean` command must call the cleaner with arguments it accepts. Nothing is deleted here."""

import sys
from types import SimpleNamespace
from unittest.mock import create_autospec, patch

import pytest

from c_drive_savior.core.engine.cleaner import PrecisionCleaner
from c_drive_savior.server import cli


@pytest.mark.parametrize(
    ("path", "is_temp"),
    [(r"X:\cache\uv", False), (r"X:\Users\me\AppData\Local\Temp", True)],
)
def test_clean_command_matches_cleaner_signature(path, is_temp, capsys):
    # autospec rejects any keyword the real clean_target does not define
    fake = create_autospec(
        PrecisionCleaner.clean_target,
        return_value=SimpleNamespace(status="completed", message="ok"),
    )
    with (
        patch.object(cli.PrecisionCleaner, "clean_target", fake),
        patch.object(sys, "argv", ["c_drive_savior", "clean", path]),
    ):
        cli.main()
    fake.assert_called_once_with(path, is_temp_dir=is_temp)
    assert "completed" in capsys.readouterr().out
