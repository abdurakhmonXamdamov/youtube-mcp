"""Command line entry point.

  youtube-mcp          run the MCP server over stdio (what MCP clients call)
  youtube-mcp auth     sign in to Google in the browser and save the token
  youtube-mcp status   show where credentials live and whether you're signed in
"""

from __future__ import annotations

import sys

from . import auth


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "serve"

    if cmd == "auth":
        try:
            auth.login()
        except FileNotFoundError as e:
            sys.exit(str(e))
        print(f"Signed in. Token saved to {auth.token_path()}")
    elif cmd == "status":
        print(f"Config folder:  {auth.config_dir()}")
        print(f"client_secret:  {'found' if auth.client_secret_path().exists() else 'MISSING'}")
        print(f"token:          {'found' if auth.token_path().exists() else 'not signed in'}")
    elif cmd == "serve":
        from .server import mcp
        mcp.run()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
