# Build-Kontext: Repo-Wurzel (wegen common/)
# Signiertes Paket-Repo (nur Release-Image, .github/workflows/image.yml): zusätzlicher Build-Kontext „repo“
#   docker buildx build --build-context repo=build/repo -f server/Dockerfile .
# Ohne Angabe ist „repo“ diese leere Stufe: kein /srv/repo, der Server zeigt wie bisher nur ein eigenes <data>/repo.
FROM scratch AS repo

# Basis-Image per Digest festgelegt (Dependabot aktualisiert ihn, .github/dependabot.yml); Debian-Sicherheitsupdates,
# die noch nicht im Basis-Image sind, spielt „apt-get upgrade“ beim Bauen ein (Trivy-Image-Scan im Tiefenscan)
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PYTHONPATH=/srv/server:/srv/common KIDCTL_DATA_DIR=/data

# pg_dump/pg_restore passend zur Server-Version 17 (Backups), aus dem offiziellen PostgreSQL-Repo (PGDG)
RUN apt-get update && apt-get upgrade -y \
 && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
 && install -d /usr/share/postgresql-common/pgdg \
 && curl -fsSL -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc https://www.postgresql.org/media/keys/ACCC4CF8.asc \
 && . /etc/os-release \
 && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt ${VERSION_CODENAME}-pgdg main" \
      > /etc/apt/sources.list.d/pgdg.list \
 && apt-get update && apt-get install -y --no-install-recommends postgresql-client-17 \
 && apt-get purge -y curl gnupg && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/server
COPY server/requirements.txt /srv/server/requirements.txt
# requirements.txt ist aus requirements.in erzeugt (pip-compile --generate-hashes): nur geprüfte Pakete
# pip danach entfernen: wird zur Laufzeit nicht gebraucht (und brachte eigene CVEs ins Image)
RUN pip install --no-cache-dir --require-hashes --no-deps -r requirements.txt \
 && pip uninstall -y -q pip

COPY common/kidctl_common /srv/common/kidctl_common
COPY server/app /srv/server/app

RUN useradd --system --uid 10001 kidctl && mkdir -p /data && chown kidctl /data
# Repo nach /srv/repo, root gehört alles, nur lesbar (Symlinks kidctl.db/kidctl.files bleiben erhalten)
RUN --mount=type=bind,from=repo,target=/mnt/repo \
    if [ -f /mnt/repo/kidctl-repo.asc ]; then \
      cp -a /mnt/repo /srv/repo && chown -R -h root:root /srv/repo && chmod -R a-w,a+rX /srv/repo; \
    fi
USER kidctl

EXPOSE 8000
# Traefik setzt X-Forwarded-For. Für Sperren zählt der von Traefik angehängte letzte Eintrag – aber nur, wenn die
# Verbindung aus TRUSTED_PROXIES kommt (security.client_ip); uvicorn selbst wertet die Header nicht aus.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", \
     "--no-proxy-headers", "--no-server-header"]
