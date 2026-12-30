# Privacy Policy

_Last updated: December 30, 2026_

youtube-mcp is open-source software that runs entirely on your own computer. It connects your AI assistant to your own YouTube channel through Google's official YouTube Data API v3 and YouTube Analytics API v2.

## What data it accesses

When you sign in with Google, you allow youtube-mcp to access your YouTube account so it can do the actions you ask for: reading channel details, videos, comments and analytics, and changing channel branding, videos, thumbnails, playlists, captions and comment replies.

## Where your data goes

- **It stays on your computer.** Your Google sign-in token is stored only on your own machine, in `~/.config/youtube-mcp/token.json`.
- **It goes only to Google.** youtube-mcp sends requests only to Google's YouTube APIs. It has no server of its own, and the author never receives your data, tokens or files.
- **No tracking.** There are no analytics, ads or telemetry, and nothing is sold or shared.

Your AI assistant sees the results of the tools it calls. How that assistant handles data is covered by its own provider's privacy policy.

## Google API Services

youtube-mcp's use of information received from Google APIs follows the [Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy), including its Limited Use requirements. It also follows the [YouTube API Services Terms of Service](https://www.youtube.com/t/terms) and [Google's Privacy Policy](https://policies.google.com/privacy).

## Removing access

- **Delete local data:** remove the `~/.config/youtube-mcp/` folder.
- **Revoke access:** go to <https://myaccount.google.com/permissions> and remove the app.

## Contact

Open an issue at <https://github.com/abdurakhmonXamdamov/youtube-mcp/issues>.
