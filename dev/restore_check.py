#!/usr/bin/env python3
"""Prüfteil des Wiederherstellungstests – läuft im Server-Image, aufgerufen von ``dev/restore-test.sh``.

    seed         synthetische Demo-Daten (dev/demo_seed.py) an der laufenden Wegwerf-Instanz anlegen
    fingerprint  jede Zeile jeder Tabelle lesen, dabei alle verschlüsselten Felder entschlüsseln, und je Tabelle
                 Zeilenzahl und Prüfsumme des Klartexts als JSON ausgeben (vor dem Dump und nach dem Zurückspielen
                 muss dasselbe herauskommen)
    login        an der wiederhergestellten Instanz anmelden (Passwort + Authenticator) und prüfen, ob Name und
                 Chat-Text der Kinder lesbar auf den Seiten stehen

Nur für Wegwerf-Instanzen: ``seed`` und ``login`` sprechen fest 127.0.0.1:8000 an (Netz-Namespace des Tests).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import sys

BASE = "http://127.0.0.1:8000"
MIN_ENCRYPTED = 100   # so viele entschlüsselte Felder legt der Demo-Seed mindestens an (sonst prüft der Test nichts)


def seed() -> int:
    import demo_seed

    async def go() -> None:
        web, agents = await demo_seed.seed(BASE, os.environ["DATABASE_URL"], os.environ["TOTP_SECRET"], "de")
        for a in agents:
            await a.close()
        await web.c.aclose()
    asyncio.run(go())
    # Der Seed schreibt Nutzung älter als 7 Tage direkt per SQL, mit unverschlüsseltem Benutzernamen – solche Zeilen
    # gibt es im Betrieb nicht
    db = demo_seed.DB(os.environ["DATABASE_URL"])
    db.execute("delete from usage_record where username not like 's1:%'")
    db.close()
    return 0


def fingerprint() -> int:
    from app import crypto
    from app.db import engine
    from app.models import Base, Family, Membership
    from sqlalchemy import select

    out: dict[str, list] = {}
    decrypted = 0
    with engine.connect() as con:
        families = list(con.scalars(select(Family.__table__.c.id).order_by(Family.__table__.c.id)))
        for table in Base.metadata.sorted_tables:
            family_enc = [c for c in table.columns if isinstance(c.type, (crypto.Sealed, crypto.Matchable))]
            platform_enc = [c for c in table.columns if isinstance(c.type, crypto.PlatformSealed)]
            order = list(table.primary_key.columns)
            rows: list[tuple] = []
            if not family_enc:
                rows = [tuple(r) for r in con.execute(select(table).order_by(*order))]
            else:
                for fid in families:
                    if "family_id" in table.c:
                        q = select(table).where(table.c.family_id == fid)
                    elif table.name == "parent":   # E-Mail mit dem Schlüssel der Familie des Accounts
                        m = Membership.__table__
                        q = select(table).join(m, m.c.parent_id == table.c.id).where(m.c.family_id == fid)
                    else:
                        raise SystemExit(f"{table.name}: verschlüsselte Spalten ohne Familienbezug – Test ergänzen")
                    with crypto.family(fid):
                        rows += [tuple(r) for r in con.execute(q.order_by(*order))]
            idx = [list(table.columns).index(c) for c in family_enc + platform_enc]
            decrypted += sum(1 for r in rows for i in idx if r[i])
            out[table.name] = [len(rows), hashlib.sha256(repr(rows).encode()).hexdigest()]
    if decrypted < MIN_ENCRYPTED:
        raise SystemExit(f"Nur {decrypted} verschlüsselte Felder gefunden (erwartet ab {MIN_ENCRYPTED})")
    print(json.dumps({"decrypted": decrypted, "tables": out}, sort_keys=True))
    return 0


def login() -> int:
    import subprocess
    from pathlib import Path

    import demo_seed
    import httpx

    script = Path(__file__).resolve().parents[1] / ".github" / "scan" / "login.py"
    r = subprocess.run([sys.executable, str(script), BASE, demo_seed.PARENT["de"], demo_seed.PASSWORD,
                        os.environ["TOTP_SECRET"]], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr.strip()[-300:])
    with httpx.Client(base_url=BASE, headers={"Accept-Language": "de"}) as anon:
        if anon.get("/children").status_code == 200:
            raise SystemExit("/children ohne Anmeldung erreichbar – Prüfung wertlos")
    text = demo_seed.T["de"]
    with httpx.Client(base_url=BASE, cookies={"kidctl_session": r.stdout.strip()}) as c:
        children = c.get("/children").text
        ids = {name: m.group(1) for name in ("Lena", "Max")
               if (m := re.search(rf'href="/children/(\d+)[^"]*"[^>]*>(?:(?!</a>).)*{name}', children, re.S))}
        if set(ids) != {"Lena", "Max"}:
            raise SystemExit("Kinder nach der Wiederherstellung nicht lesbar")
        for name, body in (("Lena", text["chat_lena"]), ("Max", text["chat_max"])):
            if body not in c.get(f"/children/{ids[name]}/chat").text:
                raise SystemExit(f"Chat von {name} nach der Wiederherstellung nicht lesbar")
    return 0


if __name__ == "__main__":
    sys.exit({"seed": seed, "fingerprint": fingerprint, "login": login}[sys.argv[1]]())
