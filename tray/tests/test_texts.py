from datetime import datetime, time, timezone

from kidctl_common import tray as t
from kidctl_common.protocol import ChatMessage

from kidctl_tray import texts


def st(**kw):
    base = dict(restricted=True, child_name="Max", allowed=True, remaining_seconds=45 * 60,
                used_seconds=15 * 60, allowed_minutes=60, window_start=time(8), window_end=time(20),
                online=True)
    return t.TrayState(**{**base, **kw})


def test_level():
    assert texts.level(st()) == "ok"
    assert texts.level(st(remaining_seconds=10 * 60)) == "warning"
    assert texts.level(st(remaining_seconds=4 * 60)) == "critical"
    blocked = st(allowed=False, remaining_seconds=0, reason="quota")
    assert texts.level(blocked) == "critical"


def test_status_and_details():
    assert texts.status_line(st()) == "Noch 45 min (heute bis 20:00 Uhr)"
    assert texts.status_line(st(allowed=False, reason="window_closed")) == "Die erlaubte Zeit ist für heute vorbei"
    lines = texts.detail_lines(st(online=False))
    assert "Heute genutzt: 15 min von 1:00 h" in lines and any("Offline" in x for x in lines)
    assert "2 Nachrichten werden gesendet …" in texts.detail_lines(st(pending_outbox=2))
    assert not any("Nintendo" in x for x in texts.detail_lines(st()))
    assert "davon Nintendo Switch: 20 min" in texts.detail_lines(st(switch_seconds=20 * 60))


def test_request_texts():
    m = ChatMessage(id=1, child_id=1, from_child=True, sender_name="Max", kind="extension_request",
                    body="bitte", created_at=datetime(2026, 10, 13, 18, 0, tzinfo=timezone.utc),
                    requested_minutes=30, requested_window_end=time(21), status="pending")
    assert texts.request_summary(m) == "+30 min und bis 21:00 Uhr"
    assert texts.request_status(m) == "⏳ Wartet auf Antwort"
    done = m.model_copy(update={"status": "approved", "approved_minutes": 20})
    assert texts.request_status(done) == "✔ Genehmigt: +20 min"


def test_block_texts():
    from kidctl_common.protocol import Block
    school, dinner = Block(start=time(8), end=time(13), name="Schule"), Block(start=time(18), end=time(19))
    blocked = st(allowed=False, reason="blocked", block=school, blocks=[school, dinner])
    assert texts.status_line(blocked) == "Sperrzeit „Schule“ bis 13:00 Uhr"
    assert texts.status_line(st(allowed=False, reason="blocked", block=dinner)) == "Sperrzeit bis 19:00 Uhr"
    assert texts.status_line(st(allowed=False, reason="blocked")) == "Jetzt ist Sperrzeit"
    assert "Sperrzeiten: Schule 08:00–13:00, 18:00–19:00 Uhr" in texts.detail_lines(blocked)
    assert texts.status_line(st(until=time(18))) == "Noch 45 min (bis 18:00 Uhr)"


def test_free_line():
    """„Zählt nicht“: Hinweis direkt unter der Restzeit, nur solange Zeit erlaubt ist."""
    lines = texts.detail_lines(st(free=True))
    assert lines[1] == "Die Zeit läuft gerade nicht"
    assert "Die Zeit läuft gerade nicht" not in texts.detail_lines(st())
    assert "Die Zeit läuft gerade nicht" not in texts.detail_lines(st(free=True, allowed=False, reason="quota"))


def test_app_limit_lines():
    s = st(limits=[t.TrayLimit(name="Browser", minutes=60, used_seconds=20 * 60),
                   t.TrayLimit(name="Discord", minutes=30, used_seconds=31 * 60)])
    lines = texts.detail_lines(s)
    assert any(line.startswith("Browser: noch") and "40" in line for line in lines)
    assert "Discord: für heute aufgebraucht" in lines
    assert not any(line.startswith(("Browser", "Discord")) for line in texts.detail_lines(st()))


def test_trust_mode_overtime():
    over = st(trust=True, remaining_seconds=0, over_seconds=25 * 60, used_seconds=85 * 60, game_limit_minutes=30,
              game_used_seconds=40 * 60, game_over_seconds=10 * 60,
              limits=[t.TrayLimit(name="Browser", minutes=10, used_seconds=15 * 60)])
    assert texts.level(over) == "warning"
    assert texts.status_line(over) == "+25 min über der Zeit"
    lines = texts.detail_lines(over)
    assert "Vertrauensmodus: Bist du über der Zeit, werden deine Eltern informiert" in lines
    assert "Spielzeit: +10 min über der Zeit" in lines and "Browser: +5 min über der Zeit" in lines
    assert texts.status_line(st(trust=True)) == "Noch 45 min (heute bis 20:00 Uhr)"


def test_trust_mode_no_countdown_window():
    from kidctl_tray.countdown import CountdownTracker
    tr = CountdownTracker(clock=lambda: 0.0)
    tr.update(st(trust=True, remaining_seconds=30, gaming=True, game_limit_minutes=1, game_used_seconds=30))
    assert tr.due() is None
    tr.update(st(remaining_seconds=30))
    assert tr.due().kind == "warn"


def test_kind_label_usb():
    assert texts.kind_label("usb") == "Datenträger" and texts.kind_label("domain") == "Website"


def test_family_pause_line():
    until = datetime(2026, 12, 30, 17, 30).astimezone()
    s = t.TrayState(restricted=True, allowed=True, remaining_seconds=3600, family_pause=True, family_pause_until=until)
    assert "Familienpause bis 17:30 Uhr – nur erlaubte Programme" in texts.detail_lines(s)
    s = s.model_copy(update={"family_pause_until": None})
    assert "Familienpause bis zur Freigabe – nur erlaubte Programme" in texts.detail_lines(s)
    assert not any("Familienpause" in x for x in texts.detail_lines(t.TrayState(restricted=True, remaining_seconds=60)))
