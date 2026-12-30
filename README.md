# youtube-mcp

An MCP server that lets an AI assistant (Claude Code, Claude Desktop, Codex and others) manage **your own YouTube channel** through Google's free, official YouTube Data API v3 and YouTube Analytics API v2.

There are no paid services or credits. It runs on your computer with your own Google login.

## Tools

| Tool | What it does | Quota |
|---|---|---|
| `auth_status` | Shows whether you're signed in, and which channel | 1 |
| `get_my_channel` | Channel details, stats, branding | 1 |
| `update_channel_details` | Description, keywords, country, default language, trailer | 50 |
| `set_channel_banner` | Upload and apply a banner image | 100 |
| `list_my_videos` | Recent uploads with views, likes, comments | ~3 |
| `upload_video` | Upload a video: private, unlisted, public or scheduled | 1600 |
| `update_video` | Title, description, tags, category, privacy, schedule | 50 |
| `set_video_thumbnail` | Custom thumbnail | 50 |
| `list_playlists` / `create_playlist` / `add_video_to_playlist` | Playlists | 1 / 50 / 50 |
| `upload_caption` | Upload .srt / .vtt subtitles | 400 |
| `list_comments` / `reply_to_comment` | Read comments and reply to them | 1 / 50 |
| `get_analytics` | Views, watch time, subscribers, traffic sources, countries | separate quota |

The free quota is **10,000 units a day**, which resets at midnight Pacific time.

### What the API can't do

- **Channel name** and **profile picture** can't be changed through the API. Change them in YouTube Studio.
- **Uploads from an unaudited Google Cloud project** may be locked to **private** by YouTube. You can still publish them by hand in Studio, or apply for Google's [API audit](https://support.google.com/youtube/contact/yt_api_form).
- **Custom thumbnails** need a phone-verified channel.

## Setup

### 1. Google Cloud project (one time, about 10 minutes)

1. Go to <https://console.cloud.google.com/> and create a new project, for example `youtube-mcp`.
2. Open **APIs & Services → Library** and enable:
   - **YouTube Data API v3**
   - **YouTube Analytics API**
3. Open **Google Auth Platform** (also called **OAuth consent screen**) and click **Get started**:
   - App name: `youtube-mcp`, and your email as the support email
   - Audience: **External**
   - Contact email: your email, then agree and create
4. Under **Audience → Test users**, add the Gmail account that owns your YouTube channel.
5. Under **Clients → Create client**, pick application type **Desktop app**, create it, then **Download JSON**.
6. Save that file as:
   ```
   ~/.config/youtube-mcp/client_secret.json
   ```

> While the app is in **Testing** mode, Google expires the login after about 7 days. When that happens, run `youtube-mcp auth` again.

### 2. Install and sign in

```bash
git clone https://github.com/abdurakhmonXamdamov/youtube-mcp && cd youtube-mcp
uv sync
uv run youtube-mcp auth
```

A browser opens. Pick the account that owns your channel. If Google says it **hasn't verified this app**, click **Continue**, because it's your own app. Then **tick every permission box**.

Check it worked:

```bash
uv run youtube-mcp status
```

### 3. Add it to your AI client

**Claude Code:**

```bash
claude mcp add youtube --scope user -- uv --directory /full/path/to/youtube-mcp run youtube-mcp
```

**Without cloning**, install straight from GitHub:

```bash
claude mcp add youtube --scope user -- uvx --from git+https://github.com/abdurakhmonXamdamov/youtube-mcp youtube-mcp
```

To sign in this way, run `uvx --from git+https://github.com/abdurakhmonXamdamov/youtube-mcp youtube-mcp auth` once.

**Claude Desktop / others**: add this to the client's MCP config:

```json
{
  "mcpServers": {
    "youtube": {
      "command": "uv",
      "args": ["--directory", "/full/path/to/youtube-mcp", "run", "youtube-mcp"]
    }
  }
}
```

## Security

- `client_secret.json` and `token.json` are stored in `~/.config/youtube-mcp/`, outside the repo, and `.gitignore` blocks them anyway. **Never commit or share them**, because anyone with `token.json` can control your channel.
- Set `YOUTUBE_MCP_DIR` to keep them somewhere else.
- To revoke access at any time, go to <https://myaccount.google.com/permissions>.
- Tools that change your channel or post publicly are marked as such, so the AI client asks before running them.

## Development

```bash
uv sync
uv run pytest
```

## License

MIT
