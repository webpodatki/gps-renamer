# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""12.2: sprawdzanie, czy na GitHubie jest nowsze wydanie programu.

Tylko odczyt informacji o najnowszym wydaniu i pokazanie linku — nic nie jest pobierane ani instalowane.
Sprawdzanie najwyżej raz na dobę; brak internetu nie przeszkadza w pracy programu.
"""

import json
import re
import urllib.request
from datetime import date

LATEST_URL = "https://api.github.com/repos/webpodatki/gps-renamer/releases/latest"
RELEASES_PAGE = "https://github.com/webpodatki/gps-renamer/releases/latest"


def version_tuple(text):
    """„v12.10” → (12, 10); „12.2” → (12, 2). Nierozpoznany tekst → ()."""
    numbers = re.findall(r"\d+", str(text or ""))
    return tuple(int(n) for n in numbers[:3])


def is_newer(latest, current):
    a, b = version_tuple(latest), version_tuple(current)
    return bool(a) and bool(b) and a > b


def due(last_check, today=None):
    """Czy minęła doba od ostatniego sprawdzenia (last_check: „RRRR-MM-DD” albo puste)."""
    return str(last_check or "") != (today or date.today()).isoformat()


def latest_release(user_agent, timeout=8):
    """Zwraca (numer wersji, adres strony wydania) albo None, gdy nie udało się sprawdzić."""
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
    return tag.lstrip("vV"), url
