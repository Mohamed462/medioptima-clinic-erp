from __future__ import annotations

import os
import signal
from unittest.mock import Mock

import pytest

import setup_and_run


def test_browser_can_be_disabled_for_automated_smoke_checks(monkeypatch, capsys):
    browser_open = Mock()
    monkeypatch.setattr(setup_and_run.webbrowser, "open", browser_open)
    monkeypatch.setenv("BROWSER", "none")

    setup_and_run.open_browser("http://127.0.0.1:3000")

    browser_open.assert_not_called()
    assert "متوقف" in capsys.readouterr().out


def test_browser_opens_by_default(monkeypatch):
    browser_open = Mock()
    monkeypatch.setattr(setup_and_run.webbrowser, "open", browser_open)
    monkeypatch.delenv("BROWSER", raising=False)

    setup_and_run.open_browser("http://127.0.0.1:3000")

    browser_open.assert_called_once_with("http://127.0.0.1:3000")


@pytest.mark.skipif(os.name == "nt", reason="POSIX process groups are not used on Windows")
def test_shutdown_terminates_the_service_process_group(monkeypatch):
    process = Mock(pid=12345)
    process.poll.return_value = None
    process.wait.return_value = 0
    kill_group = Mock()
    monkeypatch.setattr(setup_and_run.os, "killpg", kill_group)
    monkeypatch.setattr(setup_and_run, "processes", [process])

    setup_and_run.stop_processes()

    kill_group.assert_called_once_with(process.pid, signal.SIGTERM)
    process.wait.assert_called_once_with(timeout=5)
