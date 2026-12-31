"""Cleaning must stop while an owning program runs. rmtree is patched, so nothing is deleted."""

from unittest.mock import patch

import pytest

from c_drive_savior.core.engine import cleaner
from c_drive_savior.core.native import process_lock
from c_drive_savior.core.rules.catalog import get_owning_processes


@pytest.fixture
def chrome(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    cache = tmp_path / "Google" / "Chrome" / "User Data" / "Default" / "Cache"
    (cache / "Cache_Data").mkdir(parents=True)
    (tmp_path / "uv").mkdir()
    return tmp_path, cache


def clean(path, running, **kwargs):
    with (
        patch.object(process_lock, "get_running_process_names", **running) as names,
        patch.object(cleaner.shutil, "rmtree") as rmtree,
    ):
        return cleaner.PrecisionCleaner.clean_target(str(path), **kwargs), rmtree, names


def test_owners_found_for_exact_child_and_parent_paths(chrome):
    root, cache = chrome
    for path in (cache, cache / "Cache_Data", cache.parent, cache.parent.parent):
        assert "chrome" in get_owning_processes(path)
    assert get_owning_processes(root / "uv") == []


def test_running_owner_blocks_clean_without_caller_help(chrome):
    _, cache = chrome
    res, rmtree, _ = clean(cache, {"return_value": {"chrome", "chrome.exe"}})
    assert res.status == "skipped" and "chrome" in res.message
    rmtree.assert_not_called()


def test_clean_proceeds_when_owner_is_closed(chrome):
    _, cache = chrome
    res, rmtree, _ = clean(cache, {"return_value": {"explorer.exe"}})
    assert res.status == "completed"
    rmtree.assert_called_once()


def test_unverifiable_process_list_deletes_nothing(chrome):
    _, cache = chrome
    res, rmtree, _ = clean(cache, {"side_effect": OSError("no memory")})
    assert res.status == "skipped" and "nothing was deleted" in res.message
    rmtree.assert_not_called()


def test_strict_lookup_raises_instead_of_reporting_nothing_running(monkeypatch):
    monkeypatch.setattr(process_lock.sys, "platform", "win32")
    with patch.object(process_lock.subprocess, "check_output", side_effect=OSError("boom")):
        assert process_lock.get_running_process_names() == set()
        with pytest.raises(OSError):
            process_lock.get_running_process_names(strict=True)


def test_caller_supplied_owner_is_still_checked(chrome):
    root, _ = chrome
    res, rmtree, _ = clean(root / "uv", {"return_value": {"uv.exe"}}, owning_processes=["uv"])
    assert res.status == "skipped"
    rmtree.assert_not_called()
