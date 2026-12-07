# Feature-Inbox (tools/feature-inbox/README.md). Build-Kontext: tools/feature-inbox
# Basis-Image wie der Server (server/Dockerfile), per Digest festgelegt
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=Europe/Berlin

# tzdata: Uhrzeit der Tagesübersicht in Ortszeit (TZ)
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/feature-inbox
COPY requirements.txt .
# requirements.txt ist aus requirements.in erzeugt (pip-compile --generate-hashes)
RUN pip install --no-cache-dir --require-hashes --no-deps -r requirements.txt
COPY feature_inbox ./feature_inbox

RUN useradd --system --uid 10002 inbox && mkdir -p /data/feature-inbox && chown inbox /data/feature-inbox
USER inbox

CMD ["python", "-m", "feature_inbox", "--apply", "--loop"]
