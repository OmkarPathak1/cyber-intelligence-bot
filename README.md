# Cyber Intelligence Bot

## Deploy
1. In Telegram open @BotFather, run /newbot, choose a name and unique username ending in bot. Keep token secret.
2. Create a private channel, add bot as administrator with Post Messages permission. Send a new channel post and send /start to the bot in a private chat.
3. On your computer, run the following in a terminal with Python installed. Enter the token at the hidden prompt. Do not share the output publicly. If no channel_post appears, post again after adding the bot. The private message's from.id is OWNER_ID; channel_post.chat.id is CHANNEL_ID (usually starts -100).

Run `python identify.py`.
4. Create a public GitHub repository. Upload the contents of this folder including hidden `.github/workflows/bot.yml` (not the enclosing folder). Do not upload credentials. Public state includes article history, keywords, feed URLs, health and update offset; do not enter private information in commands.
5. Settings > Secrets and variables > Actions > New repository secret: BOT_TOKEN, CHANNEL_ID, OWNER_ID. Settings > Actions > General: allow GitHub Actions and read/write workflow permissions if required. Do not enable paid runners.
6. Actions > Cyber Intelligence > Run workflow. Check logs and Telegram. First run baselines CISA KEV and can post up to 25 recent RSS articles. Subsequent runs check every 15 minutes, digest on first run at/after 08:00 IST.
7. Send /help in private bot chat; commands run on next scheduled execution. /status shows feed health. /addquery changes Google News searches; /addkeyword changes matching on filtered feeds. Priority feeds bypass keyword inclusion but respect exclusions. /pause stops delivery and collection until resumed.

## Limitations
Public repository state is public, including custom queries. No private URLs, secrets or internal client data. Standard hosted public runners are intended; check GitHub terms and quotas. Schedules may be delayed or disabled after inactivity. No guarantee of exact-once delivery: crash after Telegram accepts a message but before state is pushed can duplicate it. URL-based deduplication does not merge all syndicated articles. State retains seen IDs 30 days, latest 1000 delivered articles; public git history persists. Feed endpoints are candidates, not live verified. Missing dates remain unknown; old undated entries may appear. Google News RSS is unofficial and may change. CERT-In, NVD and DSCI can be monitored via Google News queries; direct endpoints not verified. Daily digest contains up to 10 recent delivered items, not all articles. Commands are owner-only; do not expose bot token. Revoke via BotFather if leaked. No live deployment or end-to-end testing performed.
