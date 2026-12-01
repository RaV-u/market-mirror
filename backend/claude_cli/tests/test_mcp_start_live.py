"""Regression tests for the MCP live-dashboard startup check."""

import importlib.util
import pathlib
import unittest
from unittest.mock import patch


REPO = pathlib.Path(__file__).resolve().parents[3]
MCP = REPO / "plugin" / "skills" / "market-mirror" / "scripts" / "mcp_server.py"
SPEC = importlib.util.spec_from_file_location("market_mirror_mcp_server_test", MCP)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Cannot load MCP server module from {MCP}")
mcp_server = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mcp_server)


class FakeProcess:
    def __init__(self, returncode):
        self.returncode = returncode

    def poll(self):
        return self.returncode


class StartLiveTest(unittest.TestCase):
    def tearDown(self):
        log = mcp_server.LIVE.pop("log", None)
        if log is not None:
            log.close()
        mcp_server.LIVE.pop("proc", None)

    def test_reports_early_exit_and_includes_process_output(self):
        def fail_to_start(*args, **kwargs):
            kwargs["stdout"].write(b"Address already in use: 127.0.0.1:5050")
            return FakeProcess(1)

        with (
            patch.object(mcp_server.subprocess, "Popen", side_effect=fail_to_start) as popen,
            patch.object(mcp_server.time, "sleep") as sleep,
        ):
            with self.assertRaisesRegex(RuntimeError, "Address already in use"):
                mcp_server.start_live(None)

        popen.assert_called_once()
        sleep.assert_called_once_with(1.5)
        self.assertNotIn("proc", mcp_server.LIVE)
        self.assertNotIn("log", mcp_server.LIVE)

    def test_reports_exit_code_when_process_has_no_output(self):
        with (
            patch.object(mcp_server.subprocess, "Popen", return_value=FakeProcess(127)),
            patch.object(mcp_server.time, "sleep"),
        ):
            with self.assertRaisesRegex(RuntimeError, "process exited with status 127"):
                mcp_server.start_live(None)

    def test_keeps_successful_process_and_returns_dashboard_url(self):
        process = FakeProcess(None)
        with (
            patch.object(mcp_server.subprocess, "Popen", return_value=process),
            patch.object(mcp_server.time, "sleep"),
        ):
            result = mcp_server.start_live(None)

        self.assertEqual(result["status"], "started")
        self.assertEqual(result["url"], "http://127.0.0.1:5050/")
        self.assertIs(mcp_server.LIVE["proc"], process)


if __name__ == "__main__":
    unittest.main()
