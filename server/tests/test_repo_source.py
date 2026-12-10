"""Paketquelle: eigenes Repo in <data>/repo oder das signierte Repo aus dem fertigen Image (/srv/repo)."""

import re
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from app import main, versions
from app.config import settings
from conftest import csrf_from, login
from test_admin_roles import _login as operator_login, _operator

KEY = Path(__file__).with_name("test-repo-key.asc")   # Wegwerf-Testschlüssel (nur öffentlich)
FPR = "86D5 4D8E 247F 5501 B07D 8C2F 7910 EEE0 355B 3595"     # laut gpg --fingerprint


@pytest.fixture
def repos(tmp_path, monkeypatch):
    """Eigenes Repo (<data>/repo) und Image-Repo in tmp_path; alle Nutzer von settings sehen dieselben Pfade."""
    own, image = tmp_path / "data" / "repo", tmp_path / "srv" / "repo"
    own.mkdir(parents=True)
    s = replace(settings, data_dir=str(tmp_path / "data"), image_repo=str(image))
    for module in (main, versions):
        monkeypatch.setattr(module, "settings", s)
    return s, own, image


def _image_repo(image, version="0.52.0"):
    image.mkdir(parents=True)
    (image / f"kidctl-{version}-1-any.pkg.tar.zst").write_bytes(b"pkg")
    (image / "kidctl.db").write_bytes(b"image-db")
    shutil.copy(KEY, image / "kidctl-repo.asc")


def test_repo_dir_cases(repos):
    s, own, image = repos
    assert s.repo_dir() == own and not s.repo_from_image()           # weder eigenes noch Image: <data>/repo
    _image_repo(image)
    assert s.repo_dir() == image and s.repo_from_image()             # Image vorhanden, eigenes ohne Schlüssel
    shutil.copy(KEY, own / "kidctl-repo.asc")
    assert s.repo_dir() == own and not s.repo_from_image()           # eigenes Repo hat Vorrang


def test_image_setting_from_env(monkeypatch):
    from app import config
    monkeypatch.setenv("KIDCTL_IMAGE_REPO", "/anderswo/repo")
    assert config.load_settings().image_repo == "/anderswo/repo"
    monkeypatch.delenv("KIDCTL_IMAGE_REPO")
    assert config.load_settings().image_repo == "/srv/repo"


def test_version_from_image_repo(repos):
    _, own, image = repos
    _image_repo(image, "0.52.0")
    (image / "deb" / "pool" / "main").mkdir(parents=True)
    (image / "deb" / "pool" / "main" / "kidctl_0.52.0-1_amd64.deb").write_bytes(b"deb")
    assert versions.latest().version == "0.52.0"
    assert versions.update_for("0.51.0") == "0.52.0" and versions.update_for("0.52.0") is None
    src = versions.source()
    assert (src.image, src.version, src.fingerprint) == (True, "0.52.0", FPR)


def test_own_repo_wins_and_is_served(client, repos):
    _, own, image = repos
    _image_repo(image, "0.52.0")
    assert client.get("/repo/kidctl.db").content == b"image-db"      # aus dem Image
    image.chmod(0o555)                                               # nur lesen – der Server schreibt dort nie
    try:
        shutil.copy(KEY, own / "kidctl-repo.asc")
        (own / "kidctl.db").write_bytes(b"own-db")
        (own / "kidctl-0.40.0-1-any.pkg.tar.zst").write_bytes(b"pkg")
        assert client.get("/repo/kidctl.db").content == b"own-db"    # ohne Neustart
        assert versions.latest().version == "0.40.0"
        assert versions.source().image is False
    finally:
        image.chmod(0o755)
    assert sorted(p.name for p in image.iterdir()) == ["kidctl-0.52.0-1-any.pkg.tar.zst", "kidctl-repo.asc",
                                                       "kidctl.db"]


def test_key_fingerprint(tmp_path):
    assert versions.key_fingerprint(KEY) == FPR
    assert versions.key_fingerprint(tmp_path / "fehlt.asc") is None
    (tmp_path / "kaputt.asc").write_text("-----BEGIN PGP PUBLIC KEY BLOCK-----\n\n!!!\n-----END PGP PUBLIC KEY BLOCK-----\n")
    assert versions.key_fingerprint(tmp_path / "kaputt.asc") is None
    (tmp_path / "leer.asc").write_text("kein Schlüssel")
    assert versions.key_fingerprint(tmp_path / "leer.asc") is None


def test_webui_shows_fingerprint(client, parent, repos):
    _, own, image = repos
    page = client.get("/repo/").text
    assert "Fingerabdruck" not in page and "Linux-Pakete" not in page   # kein Repo: nichts anzeigen
    _image_repo(image)
    page = client.get("/repo/").text
    assert FPR in page and "Pakete signiert von kidCTL (Adrian Noss)." in page and "http://testserver/repo" in page
    en = client.get("/repo/", headers={"Accept-Language": "en"}).text
    assert "Packages signed by kidCTL (Adrian Noss)." in en and "Fingerprint" in en
    login(client, parent)
    tok = csrf_from(client.get("/devices").text)
    page = client.post("/devices/pair", data={"name": "Laptop", "csrf_token": tok}).text
    assert FPR in page and "Pakete signiert von kidCTL (Adrian Noss)." in page
    shutil.copy(KEY, own / "kidctl-repo.asc")                       # eigenes Repo (hier derselbe Testschlüssel)
    page = client.get("/repo/").text
    assert FPR in page and "(eigenes Repository)" in page and "Adrian Noss" not in page


@pytest.mark.parametrize("role", ["admin", "support"])
def test_admin_overview_package_source(client, repos, role):
    _, own, image = repos
    operator_login(client, _operator(role))

    def tile():
        page = client.get("/admin").text
        return re.search(r'tile-label">Paketquelle</div>\s*<div class="tile-value tile-small">([^<]*)</div>',
                         page).group(1)
    assert tile() == "keine"
    _image_repo(image, "0.52.0")
    assert tile() == "Image (Version 0.52.0)"
    shutil.copy(KEY, own / "kidctl-repo.asc")
    assert tile() == "eigenes Repository"
