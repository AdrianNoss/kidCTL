#!/usr/bin/env python3
"""Eltern-Login an der Wegwerf-Instanz (zweistufig, TOTP) und Sitzungs-Cookie ausgeben.

    login.py URL BENUTZER PASSWORT TOTP_SECRET  →  Wert des Cookies kidctl_session auf stdout

Der Replay-Schutz verwirft einen schon benutzten Code (z. B. vom Demo-Seed); dann auf das nächste Zeitfenster warten.
"""

import re
import sys
import time

import httpx
import pyotp


def csrf(c: httpx.Client, path: str) -> str:
    return re.search(r'name="csrf_token" value="([^"]+)"', c.get(path).text).group(1)


def main() -> int:
    url, user, password, secret = sys.argv[1:5]
    if not re.match(r"^http://(127\.0\.0\.1|localhost)(:\d+)?$", url):
        raise SystemExit("Nur gegen die lokale Wegwerf-Instanz.")
    for _ in range(4):
        with httpx.Client(base_url=url, follow_redirects=False) as c:
            c.post("/login", data={"csrf_token": csrf(c, "/login"), "username": user, "password": password})
            c.post("/login/code", data={"csrf_token": csrf(c, "/login/code"), "totp": pyotp.TOTP(secret).now()})
            if c.get("/").status_code == 200 and c.cookies.get("kidctl_session"):
                print(c.cookies["kidctl_session"])
                return 0
        time.sleep(31 - time.time() % 30)
    raise SystemExit("Login an der Wegwerf-Instanz fehlgeschlagen.")


if __name__ == "__main__":
    sys.exit(main())
