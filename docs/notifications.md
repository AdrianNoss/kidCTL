# Notifications: ntfy, Matrix, webhook

Besides Web Push (phone app, see [Server](server.md#web-push-recommended)), each parent can set up to five additional
channels under *Settings → Notifications → Additional channels*: **ntfy**, **Matrix** or their own **webhook**, for
example for Home Assistant, Node-RED or a custom script.

> [!IMPORTANT]
> These channels run through third-party servers. They therefore only carry the **type of event** and a **link** into
> the web UI, for example "KidCTL: new extension request". Names of children, devices, apps or websites and chat texts
> are never included. You make decisions after following the link, signed in to the web UI.

## Events

For each channel you choose which groups it receives (default: all):

| Group | Events |
|---|---|
| Requests and messages | chat message, extension request, approval request, task done |
| Alarms | integrity error, device offline, agent update needed, trust mode (limit exceeded) |
| Account and operation | subscription (hosted), support tickets, operational notices such as an outdated backup (own server only) |

Messages arrive in the parent's language (profile). At most 30 messages per channel and hour; further ones are
dropped.

## Delivery and status

- Sending runs in the background. If it fails, a second attempt follows after 30 seconds.
- For each channel you see when a message last arrived and the last error (only the kind of error, e.g. `HTTP 401` or
  "Timeout").
- If no delivery succeeds for 24 hours, the channel counts as **failing** and is paused. You get one notice email and,
  if enabled, a Web Push. After checking, **Re-enable** or saving changed details resets the channel.
- **Send test message** sends a message right away and shows the result.

Credentials, topic and addresses are stored encrypted and are not part of the family export. After a move you set up
the channels again.

## ntfy

[ntfy](https://ntfy.sh) delivers messages to the ntfy app (Android, iOS) or the browser.

1. Subscribe to a topic in the ntfy app. The name should be hard to guess (e.g. `kidctl-7f3k9q2x`), because anyone who
   knows the topic can read along on `ntfy.sh`.
2. In kidCTL, **Add ntfy**: server (default `https://ntfy.sh`, otherwise your own ntfy server), topic and optionally an
   access token if the server requires authentication.
3. **Send test message**.

The message carries the name of the installation as title, the event as text and the link into the web UI as click
target.

## Matrix

kidCTL posts as `m.notice` into a room using a dedicated bot account.

1. Create an account for the bot on your homeserver, e.g. `@kidctl-bot:example.org`.
2. Get an access token for the bot, e.g. by logging in via the API:

   ```bash
   curl -s -X POST https://matrix.example.org/_matrix/client/v3/login \
     -H 'Content-Type: application/json' \
     -d '{"type":"m.login.password","identifier":{"type":"m.id.user","user":"kidctl-bot"},"password":"PASSWORT"}'
   ```

   The `access_token` field of the response is the token.
3. Create a room (or use an existing one), invite the bot and accept the invitation as the bot:

   ```bash
   curl -s -X POST -H "Authorization: Bearer TOKEN" \
     "https://matrix.example.org/_matrix/client/v3/join/ROOM_ID"
   ```

4. In Element the room ID is under *Room settings → Advanced* and looks like `!abc123:example.org`.
5. In kidCTL, **Add Matrix**: homeserver (`https://matrix.example.org`), room ID and access token, then **Send test
   message**.

> [!NOTE]
> kidCTL does not encrypt end-to-end. In an encrypted room the messages appear unencrypted (Element shows a notice).
> They only contain the type of event and a link anyway.

## Webhook

For each event kidCTL sends a `POST` with JSON to the given address:

```json
{
  "event": "extension_request",
  "group": "requests",
  "title": "KidCTL: neue Verlängerungsanfrage",
  "url": "https://kids.example.org/children/3/chat#m120",
  "time": "2026-12-06T18:30:00Z"
}
```

- `event`: `message`, `extension_request`, `access_request`, `chore_done`, `integrity`, `offline`, `update`, `trust`,
  `billing`, `ticket`, `backup` or `test`
- `group`: `requests`, `alarms`, `account` (empty for `test`)
- Any response with status 2xx counts as delivered. Redirects are not followed.

### Verifying the signature

With a **secret**, each request carries two headers:

- `X-KidCTL-Timestamp`: Unix time in seconds
- `X-KidCTL-Signature`: `sha256=` followed by the HMAC-SHA256 (hex) with the secret over `<timestamp>.<body>`

The receiver recomputes the signature over the unmodified body and rejects old timestamps (protection against
replay):

```python
import hashlib
import hmac
import time


def verify(secret: bytes, body: bytes, timestamp: str, signature: str, max_age: int = 300) -> bool:
    if abs(time.time() - int(timestamp)) > max_age:
        return False
    expected = "sha256=" + hmac.new(secret, timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)
```

## Own server and hosted operation

- On your own server every target is allowed, including `http` and addresses in the local network (e.g. Home Assistant
  at `http://192.168.1.10:8123/api/webhook/…`).
- In hosted operation (`KIDCTL_MODE=saas`) only `https` and public targets are allowed. The address is resolved and
  checked again on every delivery; loopback, private networks, link-local, ULA and multicast are rejected.
- `KIDCTL_CHANNELS=0` in `.env` switches the channels off entirely (default: on), see
  [Server](server.md#configuration-env).
