# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""12.3: sprawdzanie, czy na GitHubie jest nowsze wydanie programu. 19.01: pobranie i uruchomienie instalatora.

Sprawdzanie najwyżej raz na dobę; brak internetu nie przeszkadza w pracy programu.
Instalator jest pobierany wyłącznie po kliknięciu użytkownika i uruchamiany tylko wtedy, gdy jego suma
SHA-256 zgadza się z podaną przez GitHuba. Moduł bez Qt.
"""

import hashlib
import json
import os
import re
import shutil
import sys
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path

LATEST_URL = "https://api.github.com/repos/webpodatki/gps-renamer/releases/latest"
RELEASES_PAGE = "https://github.com/webpodatki/gps-renamer/releases/latest"
DOWNLOAD_PREFIX = "https://github.com/webpodatki/gps-renamer/releases/download/"
UPDATE_ARGUMENT = "--aktualizacja"  # instalator od 19.01: od razu ostatnia strona, folder i skróty jak dotychczas


class Cancelled(Exception):
    """Użytkownik przerwał pobieranie."""


@dataclass(frozen=True)
class Release:
    version: str
    url: str
    notes: str = ""
    setup_url: str = ""   # puste = instalatora nie da się bezpiecznie pobrać z programu
    size: int = 0
    sha256: str = ""


def version_tuple(text):
    """„v12.10” → (12, 10); „12.2” → (12, 2). Nierozpoznany tekst → ().
    19.01: zero wiodące to poprawka do wersji .0, czyli „19.01” → (19, 0, 1): po 19.0, a przed 19.1."""
    numbers = re.findall(r"\d+", str(text or ""))
    if len(numbers) > 1 and len(numbers[1]) > 1 and numbers[1].startswith("0"):
        numbers[1:2] = ["0", numbers[1][1:]]
    return tuple(int(n) for n in numbers[:3])


def is_newer(latest, current):
    a, b = version_tuple(latest), version_tuple(current)
    return bool(a) and bool(b) and a > b


def due(last_check, today=None):
    """Czy minęła doba od ostatniego sprawdzenia (last_check: „RRRR-MM-DD” albo puste)."""
    return str(last_check or "") != (today or date.today()).isoformat()


def latest_release(user_agent, timeout=8):
    """Najnowsze wydanie (Release) albo None, gdy nie udało się sprawdzić."""
    request = urllib.request.Request(LATEST_URL, headers={"User-Agent": user_agent,
                                                          "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError):
        return None
    tag = str(data.get("tag_name") or "").strip()
    if not tag or data.get("draft") or data.get("prerelease"):
        return None
    url = str(data.get("html_url") or RELEASES_PAGE)
    if not url.startswith("https://github.com/webpodatki/gps-renamer/"):
        url = RELEASES_PAGE
    version = tag.lstrip("vV")
    return Release(version, url, str(data.get("body") or ""), *_setup_asset(data, version))


def _setup_asset(data, version):
    """(adres, rozmiar, SHA-256) instalatora z wydania; bez sumy kontrolnej — nic."""
    for asset in data.get("assets") or ():
        link, digest = str(asset.get("browser_download_url") or ""), str(asset.get("digest") or "").lower()
        if (asset.get("name") == f"GPS_Renamer_{version}_Setup.exe" and link.startswith(DOWNLOAD_PREFIX)
                and re.fullmatch(r"sha256:[0-9a-f]{64}", digest)):
            return link, int(asset.get("size") or 0), digest[7:]
    return "", 0, ""


def installed_by_setup():
    """Czy program działa z folderu założonego przez instalator (a nie z wersji przenośnej albo ze źródeł)."""
    return bool(getattr(sys, "frozen", False)) and (Path(sys.executable).parent / "installed-files.txt").is_file()


def update_folder():
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "GPS Renamer" / "Aktualizacje"


def _sha256(path):
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def download_setup(release, folder, user_agent, progress=lambda done, total: None, cancelled=lambda: False):
    """Pobiera instalator i zwraca jego ścieżkę dopiero, gdy zgadza się suma SHA-256."""
    if not release.setup_url or not release.sha256:
        raise ValueError("Wydanie nie ma instalatora z sumą kontrolną.")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / release.setup_url.rsplit("/", 1)[-1]
    if target.is_file() and _sha256(target) == release.sha256:
        return target
    if shutil.disk_usage(folder).free < release.size * 1.2:
        raise OSError(f"Za mało miejsca na dysku: potrzeba ok. {release.size * 1.2 / 1e6:.0f} MB.")
    part = target.with_name(target.name + ".part")
    digest, done = hashlib.sha256(), 0
    try:
        request = urllib.request.Request(release.setup_url, headers={"User-Agent": user_agent})
        with urllib.request.urlopen(request, timeout=30) as response, part.open("wb") as file:
            while chunk := response.read(1024 * 1024):
                if cancelled():
                    raise Cancelled
                file.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                progress(done, release.size)
        if cancelled():
            raise Cancelled
        if digest.hexdigest() != release.sha256:
            raise ValueError("Pobrany plik jest niepełny albo zmieniony (nie zgadza się suma kontrolna).")
        os.replace(part, target)
    finally:
        part.unlink(missing_ok=True)
    return target


def run_setup(path, release):
    """Uruchamia sprawdzony instalator (Windows pyta o zgodę administratora). False = użytkownik odmówił."""
    if _sha256(path) != release.sha256:
        raise ValueError("Plik instalatora zmienił się po pobraniu. Pobierz go jeszcze raz.")
    import ctypes
    return ctypes.windll.shell32.ShellExecuteW(None, "runas", str(path), UPDATE_ARGUMENT, None, 1) > 32


def remove_old_setups(folder, current):
    """Po aktualizacji: usuwa z własnego folderu instalatory wersji już zainstalowanej i starszych."""
    for path in Path(folder).glob("GPS_Renamer_*_Setup.exe"):
        if not is_newer(path.name.split("_")[2], current):
            try:
                path.unlink()
            except OSError:
                pass  # np. instalator jeszcze się zamyka — zniknie przy następnym uruchomieniu
