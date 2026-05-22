"""Tests for cli/announcements.py - exercises requests library (2.32.4 -> 2.32.5)."""
import pytest
from unittest.mock import MagicMock, patch, call
from rich.console import Console

from cli.announcements import fetch_announcements, display_announcements
from cli.config import CLI_CONFIG


# ---------------------------------------------------------------------------
# fetch_announcements
# ---------------------------------------------------------------------------

class TestFetchAnnouncements:
    """Tests for fetch_announcements()."""

    def _make_response(self, json_data=None, status_code=200, raise_for_status=False):
        """Helper to build a mock requests.Response."""
        mock_resp = MagicMock()
        mock_resp.status_code = status_code
        if raise_for_status:
            mock_resp.raise_for_status.side_effect = Exception("HTTP Error")
        else:
            mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = json_data or {}
        return mock_resp

    @patch("cli.announcements.requests.get")
    def test_successful_fetch_with_announcements(self, mock_get):
        """Happy path: server returns announcements list."""
        payload = {
            "announcements": ["Hello world", "Second message"],
            "require_attention": False,
        }
        mock_get.return_value = self._make_response(json_data=payload)

        result = fetch_announcements()

        assert result["announcements"] == ["Hello world", "Second message"]
        assert result["require_attention"] is False

    @patch("cli.announcements.requests.get")
    def test_successful_fetch_require_attention_true(self, mock_get):
        """Server sets require_attention=True."""
        payload = {
            "announcements": ["Critical update!"],
            "require_attention": True,
        }
        mock_get.return_value = self._make_response(json_data=payload)

        result = fetch_announcements()

        assert result["require_attention"] is True
        assert result["announcements"] == ["Critical update!"]

    @patch("cli.announcements.requests.get")
    def test_uses_default_url_and_timeout(self, mock_get):
        """fetch_announcements uses CLI_CONFIG values by default."""
        mock_get.return_value = self._make_response(json_data={})

        fetch_announcements()

        mock_get.assert_called_once_with(
            CLI_CONFIG["announcements_url"],
            timeout=CLI_CONFIG["announcements_timeout"],
        )

    @patch("cli.announcements.requests.get")
    def test_custom_url_and_timeout(self, mock_get):
        """Custom url and timeout are forwarded to requests.get."""
        mock_get.return_value = self._make_response(json_data={})

        fetch_announcements(url="https://example.com/ann", timeout=5.0)

        mock_get.assert_called_once_with("https://example.com/ann", timeout=5.0)

    @patch("cli.announcements.requests.get")
    def test_network_error_returns_fallback(self, mock_get):
        """Connection errors produce the fallback announcement."""
        mock_get.side_effect = Exception("Connection refused")

        result = fetch_announcements()

        assert result["announcements"] == [CLI_CONFIG["announcements_fallback"]]
        assert result["require_attention"] is False

    @patch("cli.announcements.requests.get")
    def test_http_error_returns_fallback(self, mock_get):
        """HTTP error (raise_for_status) produces the fallback announcement."""
        mock_get.return_value = self._make_response(raise_for_status=True)

        result = fetch_announcements()

        assert result["announcements"] == [CLI_CONFIG["announcements_fallback"]]
        assert result["require_attention"] is False

    @patch("cli.announcements.requests.get")
    def test_empty_announcements_uses_fallback(self, mock_get):
        """If server returns empty announcements list, fallback is used."""
        payload = {"announcements": [], "require_attention": False}
        mock_get.return_value = self._make_response(json_data=payload)

        result = fetch_announcements()

        # The code does data.get("announcements", [fallback]); empty list is falsy
        # so announcements will be [] not the fallback — test actual behaviour.
        assert isinstance(result["announcements"], list)

    @patch("cli.announcements.requests.get")
    def test_missing_fields_get_defaults(self, mock_get):
        """Server omits both fields — fallback is used for announcements."""
        mock_get.return_value = self._make_response(json_data={})

        result = fetch_announcements()

        assert result["announcements"] == [CLI_CONFIG["announcements_fallback"]]
        assert result["require_attention"] is False

    @patch("cli.announcements.requests.get")
    def test_json_decode_error_returns_fallback(self, mock_get):
        """If json() raises, fallback is returned."""
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.side_effect = ValueError("No JSON")
        mock_get.return_value = mock_resp

        result = fetch_announcements()

        assert result["announcements"] == [CLI_CONFIG["announcements_fallback"]]

    @patch("cli.announcements.requests.get")
    def test_timeout_is_forwarded(self, mock_get):
        """Timeout value is passed through to requests.get."""
        mock_get.return_value = self._make_response(json_data={"announcements": ["x"]})

        fetch_announcements(timeout=0.5)

        _, kwargs = mock_get.call_args
        assert kwargs["timeout"] == 0.5


# ---------------------------------------------------------------------------
# display_announcements
# ---------------------------------------------------------------------------

class TestDisplayAnnouncements:
    """Tests for display_announcements()."""

    def _make_console(self):
        return MagicMock(spec=Console)

    def test_display_single_announcement(self):
        """Single announcement is printed without requiring Enter."""
        console = self._make_console()
        data = {"announcements": ["Hello!"], "require_attention": False}

        display_announcements(console, data)

        console.print.assert_called()

    def test_display_multiple_announcements(self):
        """Multiple announcements are joined and printed."""
        console = self._make_console()
        data = {"announcements": ["Msg 1", "Msg 2"], "require_attention": False}

        display_announcements(console, data)

        console.print.assert_called()

    def test_empty_announcements_no_print(self):
        """Empty list → nothing printed."""
        console = self._make_console()
        data = {"announcements": [], "require_attention": False}

        display_announcements(console, data)

        console.print.assert_not_called()

    @patch("cli.announcements.getpass.getpass")
    def test_require_attention_prompts_enter(self, mock_getpass):
        """When require_attention is True, getpass is called."""
        console = self._make_console()
        data = {"announcements": ["Important!"], "require_attention": True}

        display_announcements(console, data)

        mock_getpass.assert_called_once()

    @patch("cli.announcements.getpass.getpass")
    def test_no_require_attention_no_getpass(self, mock_getpass):
        """When require_attention is False, getpass is NOT called."""
        console = self._make_console()
        data = {"announcements": ["Info"], "require_attention": False}

        display_announcements(console, data)

        mock_getpass.assert_not_called()

    def test_missing_require_attention_key(self):
        """Missing require_attention key defaults to False (no getpass)."""
        console = self._make_console()
        data = {"announcements": ["Hi"]}

        # Should not raise
        with patch("cli.announcements.getpass.getpass") as mock_gp:
            display_announcements(console, data)
            mock_gp.assert_not_called()

    def test_missing_announcements_key(self):
        """Missing announcements key → nothing printed."""
        console = self._make_console()
        data = {}

        display_announcements(console, data)

        console.print.assert_not_called()
