# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""12.2: „most” między mapą kierunków w przeglądarce a programem.

Program nasłuchuje tylko na tym komputerze (127.0.0.1, losowy port). Kliknięcie „Użyj adresu w tym miejscu”
na mapie wysyła współrzędne do programu; program sam znajduje adres (lista obiektów / PRG) i wpisuje go w pola.
Każde zapytanie musi mieć jednorazowy klucz zapisany w pliku mapy — inne strony nie mogą nic wysłać.
"""

import queue
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

# Najmniejszy obrazek GIF (1×1), żeby przeglądarka nie zgłaszała błędu przy odpowiedzi.
_PIXEL = (b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,"
          b"\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;")


class MapBridge:
    def __init__(self):
        self.token = secrets.token_urlsafe(16)
        self.picks = queue.Queue()
        self._server = None

    @property
    def url(self):
        if self._server is None:
            return ""
        return f"http://127.0.0.1:{self._server.server_address[1]}/wybierz?k={self.token}"

    def start(self):
        if self._server is not None:
            return self.url
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802 — nazwa wymagana przez http.server
                query = parse_qs(urlparse(self.path).query)
                ok = False
                if urlparse(self.path).path == "/wybierz" and query.get("k", [""])[0] == bridge.token:
                    try:
                        lat, lon = float(query["lat"][0]), float(query["lon"][0])
                        if -90 <= lat <= 90 and -180 <= lon <= 180:
                            bridge.picks.put((lat, lon, query.get("id", [""])[0][:100]))
                            ok = True
                    except (KeyError, ValueError, IndexError):
                        ok = False
                self.send_response(200 if ok else 403)
                self.send_header("Content-Type", "image/gif")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(_PIXEL)

            def log_message(self, *_args):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        threading.Thread(target=self._server.serve_forever, name="map-bridge", daemon=True).start()
        return self.url

    def take(self):
        """Ostatni wybór z mapy (lat, lon, id) albo None."""
        last = None
        while True:
            try:
                last = self.picks.get_nowait()
            except queue.Empty:
                return last

    def stop(self):
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
