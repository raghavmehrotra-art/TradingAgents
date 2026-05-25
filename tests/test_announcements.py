"""
Tests for cli/announcements.py
Exercises the `requests` library usage (upgraded 2.32.4 → 2.32.5).
"""
import pytest
from unittest.mock import patch, MagicMock
from rich.console import Console

from cli.announcements import fetch_announcements, display_announcements
from cli.config import CLI_CONFIG


# ---------------------------------------------------------------------------
# fetch_announcements
# ---------------------------------------------------------------------------

class TestFetchAnnouncements:
    """Tests for fetch_announcements() which uses requests.get."""

    def _make_response(self, json_data, status_code=200):
        mock_resp = MagicMock()
        mock_resp.status_code = status_code
        mock_resp.json.return_value = json_data
        mock_resp.raise_for_status = MagicMock()
        return mock_resp

    # --- happy path ---

    @patch("cli.announcements.requests.get")
    def test_returns_announcements_from_endpoint(self, mock_get):
        payload = {"announcements": ["Hello world"], "require_attention": False}
        mock_get.return_value = self._make_response(payload)

        result = fetch_announcements(url="https://example.com/ann", timeout=1.0)

        assert result["announcements"] == ["Hello world"]
        assert result["require_attention"] is False
        mock_get.assert_called_once_with("https://example.com/ann", timeout=1.0)

    @patch("cli.announcements.requests.get")
    def test_require_attention_true_propagated(self, mock_get):
        payload = {"announcements": ["Urgent!"], "require_attention": True}
        mock_get.return_value = self._make_response(payload)

        result = fetch_announcements(url="https://example.com/ann", timeout=2.0)

        assert result["require_attention"] is True

    @patch("cli.announcements.requests.get")
    def test_uses_cli_config_defaults_when_no_args(self, mock_get):
        payload = {"announcements": ["Default"], "require_attention": False}
        mock_get.return_value = self._make_response(payload)

        fetch_announcements()

        mock_get.assert_called_once_with(
            CLI_CONFIG["announcements_url"],
            timeout=CLI_CONFIG["announcements_timeout"],
        )

    @patch("cli.announcements.requests.get")
    def test_missing_announcements_key_uses_fallback(self, mock_get):
        payload = {}  # no 'announcements' key
        mock_get.return_value = self._make_response(payload)

        result = fetch_announcements(url="https://example.com/ann", timeout=1.0)

        assert result["announcements"] == [CLI_CONFIG["announcements_fallback"]]

    @patch("cli.announcements.requests.get")
    def test_missing_require_attention_defaults_false(self, mock_get):
        payload = {"announcements": ["Hi"]}
        mock_get.return_value = self._make_response(payload)

        result = fetch_announcements(url="https://x.com", timeout=1.0)

        assert result["require_attention"] is False

    # --- error / edge cases ---

    @patch("cli.announcements.requests.get")
    def test_network_error_returns_fallback(self, mock_get):
        import requests as req_lib
        mock_get.side_effect = req_lib.exceptions.ConnectionError("no network")

        result = fetch_announcements(url="https://example.com/ann", timeout=1.0)

        assert result["announcements"] == [CLI_CONFIG["announcements_fallback"]]
        assert result["require_attention"] is False

    @patch("cli.announcements.requests.get")
    def test_timeout_error_returns_fallback(self, mock_get):
        import requests as req_lib
        mock_get.side_effect = req_lib.exceptions.Timeout("timed out")

        result = fetch_announcements(url="https://example.com/ann", timeout=0.001)

        assert result["announcements"] == [CLI_CONFIG["announcements_fallback"]]
        assert result["require_attention"] is False

    @patch("cli.announcements.requests.get")
    def test_http_error_returns_fallback(self, mock_get):
        import requests as req_lib
        mock_resp = MagicMock()
        mock_resp.raise_for_status.side_effect = req_lib.exceptions.HTTPError("500")
        mock_get.return_value = mock_resp

        result = fetch_announcements(url="https://example.com/ann", timeout=1.0)

        assert result["announcements"] == [CLI_CONFIG["announcements_fallback"]]

    @patch("cli.announcements.requests.get")
    def test_json_decode_error_returns_fallback(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.side_effect = ValueError("bad json")
        mock_get.return_value = mock_resp

        result = fetch_announcements(url="https://example.com/ann", timeout=1.0)

        assert result["announcements"] == [CLI_CONFIG["announcements_fallback"]]

    @patch("cli.announcements.requests.get")
    def test_multiple_announcements_returned(self, mock_get):
        msgs = ["Line 1", "Line 2", "Line 3"]
        payload = {"announcements": msgs, "require_attention": False}
        mock_get.return_value = self._make_response(payload)

        result = fetch_announcements(url="https://x.com", timeout=1.0)

        assert result["announcements"] == msgs

    @patch("cli.announcements.requests.get")
    def test_raise_for_status_called(self, mock_get):
        """Ensures raise_for_status() is always called (security: catches 4xx/5xx)."""
        payload = {"announcements": ["ok"], "require_attention": False}
        mock_resp = self._make_response(payload)
        mock_get.return_value = mock_resp

        fetch_announcements(url="https://x.com", timeout=1.0)

        mock_resp.raise_for_status.assert_called_once()


# ---------------------------------------------------------------------------
# display_announcements
# ---------------------------------------------------------------------------

class TestDisplayAnnouncements:
    """Tests for display_announcements()."""

    def _make_console(self):
        console = MagicMock(spec=Console)
        return console

    def test_prints_panel_with_announcements(self):
        console = self._make_console()
        data = {"announcements": ["Hello", "World"], "require_attention": False}

        display_announcements(console, data)

        console.print.assert_called()  # at least one call

    def test_empty_announcements_does_nothing(self):
        console = self._make_console()
        data = {"announcements": [], "require_attention": False}

        display_announcements(console, data)

        console.print.assert_not_called()

    def test_missing_announcements_key_does_nothing(self):
        console = self._make_console()
        data = {}

        display_announcements(console, data)

        console.print.assert_not_called()

    @patch("cli.announcements.getpass.getpass")
    def test_require_attention_prompts_enter(self, mock_getpass):
        console = self._make_console()
        data = {"announcements": ["URGENT"], "require_attention": True}

        display_announcements(console, data)

        mock_getpass.assert_called_once()

    @patch("cli.announcements.getpass.getpass")
    def test_no_require_attention_does_not_prompt(self, mock_getpass):
        console = self._make_console()
        data = {"announcements": ["Normal"], "require_attention": False}

        display_announcements(console, data)

        mock_getpass.assert_not_called()

    def test_single_announcement_displayed(self):
        console = self._make_console()
        data = {"announcements": ["Only one"], "require_attention": False}

        display_announcements(console, data)

        # console.print should have been called (for Panel and trailing newline)
        assert console.print.call_count >= 1
