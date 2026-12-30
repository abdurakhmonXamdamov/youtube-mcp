"""Google OAuth login and credential storage.

Secrets live outside the repo, in ~/.config/youtube-mcp/ (or $YOUTUBE_MCP_DIR):
  client_secret.json  - the OAuth client you download from Google Cloud Console
  token.json          - created by `youtube-mcp auth`; refreshed automatically
"""

from __future__ import annotations

import os
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    # Manage your YouTube account: channel branding, videos, playlists.
    "https://www.googleapis.com/auth/youtube",
    # Needed for captions and comment replies.
    "https://www.googleapis.com/auth/youtube.force-ssl",
    # Read channel analytics.
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


class NotLoggedInError(RuntimeError):
    pass


def config_dir() -> Path:
    return Path(os.environ.get("YOUTUBE_MCP_DIR", Path.home() / ".config" / "youtube-mcp"))


def client_secret_path() -> Path:
    return config_dir() / "client_secret.json"


def token_path() -> Path:
    return config_dir() / "token.json"


def _save(creds: Credentials) -> None:
    path = token_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(creds.to_json())
    path.chmod(0o600)


def login() -> Credentials:
    """Open the browser for Google sign-in and store the token."""
    secret = client_secret_path()
    if not secret.exists():
        raise FileNotFoundError(
            f"No OAuth client found at {secret}. Download it from Google Cloud Console "
            "(APIs & Services > Credentials > your Desktop app client > Download JSON) "
            "and save it there as client_secret.json."
        )
    flow = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    _save(creds)
    return creds


def load_credentials() -> Credentials:
    """Return valid credentials, refreshing them if needed. Never opens a browser."""
    path = token_path()
    if not path.exists():
        raise NotLoggedInError(
            "Not logged in to YouTube. Run `youtube-mcp auth` in a terminal once to sign in."
        )
    creds = Credentials.from_authorized_user_file(str(path), SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            _save(creds)
        else:
            raise NotLoggedInError(
                "Saved YouTube login is no longer valid. Run `youtube-mcp auth` again."
            )
    return creds
