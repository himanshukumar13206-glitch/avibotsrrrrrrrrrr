# Pikachu

Telegram voice chat music bot with its own song API. **Powered by [@Mad_x_Avi](https://t.me/Mad_x_Avi)**

## Deploy on Render

1. **Suspend every other service that uses the same bot token or session string.**
2. New > Blueprint > pick this repo > fill in the variables > Apply.
3. Wait for `Bot started` and `Assistant 1 started` in the logs (about 3 minutes).
4. In your group: start a voice chat, then `/play <song name>`.

| Variable | What to put |
|---|---|
| `BOT_TOKEN` | From @BotFather (set the name **Pikachu** there) |
| `API_ID`, `API_HASH` | From my.telegram.org |
| `SESSION` | Pyrogram session string of a spare account |
| `MONGO_URL` | MongoDB Atlas connection link |
| `LOGGER_ID` | Log group id (starts with -100). Bot must be admin there, assistant a member |
| `OWNER_ID` | Your numeric Telegram id |
| `COOKIES` | YouTube cookies.txt text from a spare Google account |
| `API_URL`, `API_KEY` | Leave empty unless you run your own API (below) |

## How a song is fetched

1. Your API, if `API_URL` and `API_KEY` are set
2. YouTube, directly from the bot
3. SoundCloud, if YouTube refuses

SoundCloud does not have every song, and what it has can be a different upload or version.

## Your own API

Run it on a computer with home internet. An API on Render is blocked by YouTube just like the bot.

Make a key:

    python -c "import secrets; print(secrets.token_urlsafe(32))"

Start the API (Docker):

    docker build -f Dockerfile.api -t pikachu-api .
    docker run -d -p 8080:8080 -e API_KEY=your-key pikachu-api

The bot on Render needs a public HTTPS address for it, for example from a Cloudflare Tunnel.
Set that address as `API_URL` and the same key as `API_KEY` in Render.

## Credits

Built on [AnonXMusic](https://github.com/AnonymousX1025/AnonXMusic) (MIT), see [LICENSE](LICENSE).
