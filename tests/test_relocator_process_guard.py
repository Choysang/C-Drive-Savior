"""Relocation must stop while an owning program runs. Copy, swap and delete are all patched."""

from types import SimpleNamespace
from unittest.mock import patch

import pytest

from c_drive_savior.core.engine import relocator
from c_drive_savior.core.native import process_lock


@pytest.fixture
def move(tmp_path, monkeypatch):
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    source = tmp_path / "home" / ".codex"
    source.mkdir(parents=True)
    dest = tmp_path / "moved"

    def run(**lookup):
        engine = relocator.TransactionalRelocator(str(tmp_path / "root"))
        with (
            patch.object(process_lock, "get_running_process_names", **lookup),
            patch.object(relocator.subprocess, "run", return_value=SimpleNamespace(returncode=1)) as copy,
            patch.object(relocator.os, "replace") as swap,
            patch.object(relocator, "create_junction"),
            patch.object(relocator, "is_junction", side_effect=lambda p: swap.called),
            patch.object(relocator.shutil, "rmtree") as rmtree,
        ):
            return engine.execute_relocation(str(source), str(dest)), copy, swap, rmtree

    return run


def test_running_owner_blocks_before_copying(move):
    res, copy, swap, rmtree = move(return_value={"codex", "codex.exe"})
    assert res.status == "skipped" and "codex" in res.message
    for step in (copy, swap, rmtree):
        step.assert_not_called()


def test_owner_started_during_copy_keeps_original(move):
    res, copy, swap, rmtree = move(side_effect=[{"explorer.exe"}, {"codex.exe"}])
    assert res.status == "skipped" and "original is untouched" in res.message
    copy.assert_called_once()
    swap.assert_not_called()
    rmtree.assert_not_called()


def test_unverifiable_process_list_moves_nothing(move):
    res, copy, swap, rmtree = move(side_effect=OSError("no memory"))
    assert res.status == "skipped" and "Could not verify" in res.message
    for step in (copy, swap, rmtree):
        step.assert_not_called()


def test_relocation_proceeds_when_owner_is_closed(move):
    res, copy, swap, _ = move(return_value={"explorer.exe"})
    assert res.status == "completed"
    copy.assert_called_once()
    swap.assert_called_once()
