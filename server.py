#!/usr/bin/env python3
"""Tiny admin API for the Royal Baltic Telegram SMM bot.

Runs on Maks's VPS. The Telegram bot token lives only in the
TELEGRAM_BOT_TOKEN environment variable on that VPS and never leaves it.
Flocke calls this API with a separate ADMIN_KEY bearer token.
Only the Royal Baltic channel can be posted to.
"""
import base64
import hmac
import json
import os
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"].strip()
ADMIN_KEY = os.environ["ADMIN_KEY"].strip()
CHANNEL = os.environ.get("TELEGRAM_CHANNEL", "@royalbalticfish").strip()
PORT = int(os.environ.get("PORT", "8787"))
API = f"https://api.telegram.org/bot{BOT_TOKEN}"


def telegram(method, payload=None, files=None):
    if files:
        boundary = "----flocke" + uuid.uuid4().hex
        body = b""
        for key, value in (payload or {}).items():
            body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode()
        for field, (filename, data, ctype) in files.items():
            body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{filename}\"\r\nContent-Type: {ctype}\r\n\r\n".encode() + data + b"\r\n"
        body += f"--{boundary}--\r\n".encode()
        req = urllib.request.Request(
            f"{API}/{method}", data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
    else:
        req = urllib.request.Request(
            f"{API}/{method}",
            data=json.dumps(payload or {}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode() or "{}")


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, obj):
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _authorized(self):
        header = self.headers.get("Authorization", "")
        return hmac.compare_digest(header, f"Bearer {ADMIN_KEY}")

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"ok": True, "service": "royal-baltic-telegram-smm"})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if not self._authorized():
            self._send(401, {"ok": False, "error": "unauthorized"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._send(400, {"ok": False, "error": "bad json"})
            return

        if self.path == "/getMe":
            status, out = telegram("getMe")
        elif self.path == "/getChat":
            status, out = telegram("getChat", {"chat_id": CHANNEL})
        elif self.path == "/sendMessage":
            text = str(payload.get("text", "")).strip()
            if not text:
                self._send(400, {"ok": False, "error": "text required"})
                return
            status, out = telegram("sendMessage", {
                "chat_id": CHANNEL, "text": text,
                "parse_mode": payload.get("parse_mode", "HTML"),
                "disable_web_page_preview": bool(payload.get("disable_web_page_preview", False)),
            })
        elif self.path == "/sendPhoto":
            caption = str(payload.get("caption", ""))
            if payload.get("photo_url"):
                status, out = telegram("sendPhoto", {
                    "chat_id": CHANNEL, "photo": payload["photo_url"], "caption": caption,
                    "parse_mode": payload.get("parse_mode", "HTML"),
                })
            elif payload.get("photo_base64"):
                data = base64.b64decode(payload["photo_base64"])
                status, out = telegram(
                    "sendPhoto",
                    {"chat_id": CHANNEL, "caption": caption,
                     "parse_mode": payload.get("parse_mode", "HTML")},
                    files={"photo": (payload.get("filename", "photo.jpg"), data, "image/jpeg")},
                )
            else:
                self._send(400, {"ok": False, "error": "photo_url or photo_base64 required"})
                return
        else:
            self._send(404, {"ok": False, "error": "not found"})
            return
        self._send(status, out)

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
