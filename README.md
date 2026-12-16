# Royal Baltic Telegram SMM bot on Maks's VPS

Why: the Telegram token stays on your VPS, where you can see what you paste.
Flocke never receives the bot token. Flocke calls this small API with a
separate admin key and can post only to @royalbalticfish.

## Install

```bash
sudo mkdir -p /opt/royal-baltic-telegram
sudo cp server.py /opt/royal-baltic-telegram/
sudo useradd --system --no-create-home flocke-telegram || true
```

Create `/etc/royal-baltic-telegram.env` (visible to you, check the token
with your own eyes before saving):

```ini
TELEGRAM_BOT_TOKEN=paste-current-botfather-token-here
ADMIN_KEY=invent-a-long-random-key-here
TELEGRAM_CHANNEL=@royalbalticfish
PORT=8787
```

```bash
sudo chmod 600 /etc/royal-baltic-telegram.env
```

Create `/etc/systemd/system/royal-baltic-telegram.service`:

```ini
[Unit]
Description=Royal Baltic Telegram SMM admin API
After=network.target

[Service]
User=flocke-telegram
EnvironmentFile=/etc/royal-baltic-telegram.env
ExecStart=/usr/bin/python3 /opt/royal-baltic-telegram/server.py
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now royal-baltic-telegram
curl http://127.0.0.1:8787/health
```

Expected: `{"ok": true, "service": "royal-baltic-telegram-smm"}`

Check the bot token itself on the VPS (replace ADMIN_KEY with yours):

```bash
curl -X POST http://127.0.0.1:8787/getMe -H "Authorization: Bearer ADMIN_KEY"
```

Expected: Telegram returns the bot, username royalbaltic_SMM_bot.
If this returns 404, the token in the env file is wrong or revoked,
and you can see and fix it directly in the file.

## Expose to Flocke over HTTPS

Put it behind your existing reverse proxy (Caddy or nginx) on a subdomain,
for example `https://telegram-smm.royal-baltic.eu`, proxying to
`127.0.0.1:8787`. Do not expose port 8787 directly to the internet.

Then tell Flocke the HTTPS address and give Flocke the ADMIN_KEY through
the secure vault link Flocke sends. The admin key is a normal header key,
so it does not hit the Telegram token-in-path problem.

## API

- `GET /health` no auth
- `POST /getMe` bearer auth
- `POST /getChat` bearer auth, channel only
- `POST /sendMessage` bearer auth, JSON `{"text": "..."}`, channel only
- `POST /sendPhoto` bearer auth, JSON `{"photo_url": "...", "caption": "..."}`
  or `{"photo_base64": "...", "caption": "..."}`, channel only
