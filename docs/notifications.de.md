# Benachrichtigungen: ntfy, Matrix, Webhook

Neben Web Push (Handy-App, siehe [Server](server.de.md#web-push-empfohlen)) kann jedes Elternteil unter
*Einstellungen → Benachrichtigungen → Weitere Kanäle* bis zu fünf zusätzliche Kanäle einrichten: **ntfy**, **Matrix**
oder einen eigenen **Webhook**, etwa für Home Assistant, Node-RED oder ein eigenes Skript.

> [!IMPORTANT]
> Diese Kanäle laufen über fremde Server. Sie tragen deshalb nur die **Art des Ereignisses** und einen **Link** in die
> WebUI, zum Beispiel „KidCTL: neue Verlängerungsanfrage“. Namen von Kindern, Geräten, Programmen oder Websites und
> Chat-Texte stehen nie darin. Entscheidungen triffst du nach dem Klick auf den Link angemeldet in der WebUI.

## Ereignisse

Je Kanal wählst du, welche Gruppen ankommen (Standard: alle):

| Gruppe | Ereignisse |
|---|---|
| Anfragen und Nachrichten | Chat-Nachricht, Verlängerungsanfrage, Freigabe-Anfrage, Aufgabe erledigt |
| Alarme | Integritätsfehler, Gerät offline, Agent-Update nötig, Vertrauensmodus (Limit überschritten) |
| Konto und Betrieb | Abo (gehostet), Support-Tickets, Betriebshinweise wie ein veraltetes Backup (nur auf dem eigenen Server) |

Die Nachrichten kommen in der Sprache des Elternteils (Profil). Höchstens 30 Nachrichten je Kanal und Stunde, weitere
werden verworfen.

## Zustellung und Status

- Der Versand läuft im Hintergrund. Schlägt er fehl, folgt nach 30 Sekunden ein zweiter Versuch.
- Je Kanal siehst du, wann zuletzt eine Nachricht ankam, und den letzten Fehler (nur die Fehlerart, z. B. `HTTP 401`
  oder „Zeitüberschreitung“).
- Klappt 24 Stunden lang keine Zustellung, gilt der Kanal als **gestört** und pausiert. Du bekommst einmal eine
  Hinweis-Mail und, falls aktiv, einen Web Push. Nach dem Prüfen setzt **Erneut aktivieren** oder das Speichern
  geänderter Angaben den Kanal zurück.
- **Testnachricht senden** schickt sofort eine Nachricht und zeigt das Ergebnis.

Zugangsdaten, Topic und Adressen werden verschlüsselt gespeichert und sind nicht Teil des Familien-Exports. Nach einem
Umzug richtest du die Kanäle neu ein.

## ntfy

[ntfy](https://ntfy.sh) liefert Nachrichten an die ntfy-App (Android, iOS) oder den Browser.

1. In der ntfy-App ein Topic abonnieren. Der Name sollte schwer zu erraten sein (z. B. `kidctl-7f3k9q2x`), denn wer
   das Topic kennt, kann auf `ntfy.sh` mitlesen.
2. In kidCTL **ntfy hinzufügen**: Server (Standard `https://ntfy.sh`, sonst der eigene ntfy-Server), Topic und
   optional ein Access-Token, falls der Server eine Anmeldung verlangt.
3. **Testnachricht senden**.

Die Nachricht trägt als Titel den Namen der Installation, als Text das Ereignis und als Klick-Ziel den Link in die
WebUI.

## Matrix

kidCTL schreibt mit einem eigenen Bot-Konto als `m.notice` in einen Raum.

1. Auf deinem Homeserver ein Konto für den Bot anlegen, z. B. `@kidctl-bot:example.org`.
2. Ein Access-Token des Bots holen, z. B. per Anmeldung über die API:

   ```bash
   curl -s -X POST https://matrix.example.org/_matrix/client/v3/login \
     -H 'Content-Type: application/json' \
     -d '{"type":"m.login.password","identifier":{"type":"m.id.user","user":"kidctl-bot"},"password":"PASSWORT"}'
   ```

   Das Feld `access_token` der Antwort ist das Token.
3. Einen Raum anlegen (oder einen vorhandenen nehmen), den Bot einladen und die Einladung mit dem Bot annehmen:

   ```bash
   curl -s -X POST -H "Authorization: Bearer TOKEN" \
     "https://matrix.example.org/_matrix/client/v3/join/ROOM_ID"
   ```

4. Die Raum-ID steht in Element unter *Raumeinstellungen → Erweitert* und hat die Form `!abc123:example.org`.
5. In kidCTL **Matrix hinzufügen**: Homeserver (`https://matrix.example.org`), Raum-ID und Access-Token, dann
   **Testnachricht senden**.

> [!NOTE]
> kidCTL verschlüsselt nicht Ende-zu-Ende. In einem verschlüsselten Raum erscheinen die Nachrichten unverschlüsselt
> (Element zeigt dazu einen Hinweis). Sie enthalten ohnehin nur Ereignisart und Link.

## Webhook

kidCTL schickt je Ereignis ein `POST` mit JSON an die angegebene Adresse:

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
  `billing`, `ticket`, `backup` oder `test`
- `group`: `requests`, `alarms`, `account` (bei `test` leer)
- Jede Antwort mit Status 2xx gilt als zugestellt. Weiterleitungen werden nicht verfolgt.

### Signatur prüfen

Mit einem **Geheimnis** trägt jede Anfrage zwei Header:

- `X-KidCTL-Timestamp`: Unix-Zeit in Sekunden
- `X-KidCTL-Signature`: `sha256=` und HMAC-SHA256 (hex) mit dem Geheimnis über `<Zeitstempel>.<Body>`

Der Empfänger rechnet die Signatur über den unveränderten Body nach und verwirft alte Zeitstempel (Schutz gegen
Wiederholung):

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

## Eigener Server und gehosteter Betrieb

- Auf dem eigenen Server ist jedes Ziel erlaubt, auch `http` und Adressen im lokalen Netz (z. B. Home Assistant unter
  `http://192.168.1.10:8123/api/webhook/…`).
- Im gehosteten Betrieb (`KIDCTL_MODE=saas`) sind nur `https` und öffentliche Ziele erlaubt. Die Adresse wird bei jedem
  Versand neu aufgelöst und geprüft; Loopback, private Netze, Link-Local, ULA und Multicast werden abgewiesen.
- `KIDCTL_CHANNELS=0` in `.env` schaltet die Kanäle ganz ab (Standard: an), siehe
  [Server](server.de.md#konfiguration-env).
