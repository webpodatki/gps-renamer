# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""12.3: „most” między mapą kierunków w przeglądarce a programem.

Program nasłuchuje tylko na tym komputerze (127.0.0.1, losowy port). Kliknięcie „Użyj adresu w tym miejscu”
na mapie wysyła współrzędne do programu; program sam znajduje adres (lista obiektów / PRG) i wpisuje go w pola.
Każde zapytanie musi mieć jednorazowy klucz zapisany w pliku mapy — inne strony nie mogą nic wysłać.
"""

import json
import queue
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

# Najmniejszy obrazek GIF (1×1), żeby przeglądarka nie zgłaszała błędu przy odpowiedzi.
_PIXEL = (b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,"
          b"\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;")


class MapBridge:
    """12.3: mapa jest podawana przeglądarce przez sam program (http://127.0.0.1:PORT/mapa?k=KLUCZ), więc kliknięcie
    na mapie trafia do tego samego adresu — przeglądarki (Chrome/Edge) nie blokują go jako „dostępu do sieci lokalnej”.
    Po wpisaniu adresu program odsyła krótką odpowiedź (report), którą mapa pokazuje operatorowi."""

    def __init__(self):
        self.token = secrets.token_urlsafe(16)
        self.picks = queue.Queue()
        self._server = None
        self._page = b""
        self._lock = threading.Lock()
        self._seq = 0
        self._results = {}
        self.last_seq = 0

    @property
    def base(self):
        if self._server is None:
            return ""
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    @property
    def url(self):
        return f"{self.base}/wybierz?k={self.token}" if self._server is not None else ""

    @property
    def page_url(self):
        return f"{self.base}/mapa?k={self.token}" if self._server is not None else ""

    def serve_page(self, html_text):
        """Mapa podawana przez program; zwraca jej adres do otwarcia w przeglądarce."""
        self._page = html_text.encode("utf-8")
        return self.page_url

    def report(self, seq, text):
        """Odpowiedź programu dla wyboru nr seq — mapa pokazuje ją operatorowi."""
        with self._lock:
            self._results[seq] = text
            for old in [k for k in self._results if k < seq - 50]:
                del self._results[old]

    def start(self):
        if self._server is not None:
            return self.url
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def _send(self, status, kind, body):
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):  # noqa: N802 — nazwa wymagana przez http.server
                parsed = urlparse(self.path)
                query = parse_qs(parsed.query)
                if query.get("k", [""])[0] != bridge.token:
                    self._send(403, "image/gif", _PIXEL)
                    return
                if parsed.path == "/mapa":
                    self._send(200, "text/html; charset=utf-8", bridge._page)
                    return
                if parsed.path == "/stan":
                    try:
                        seq = int(query.get("n", ["0"])[0])
                    except ValueError:
                        seq = 0
                    with bridge._lock:
                        text = bridge._results.get(seq, "")
                    self._send(200, "application/json", json.dumps({"n": seq, "text": text}).encode("utf-8"))
                    return
                if parsed.path == "/wybierz":
                    try:
                        lat, lon = float(query["lat"][0]), float(query["lon"][0])
                        if -90 <= lat <= 90 and -180 <= lon <= 180:
                            with bridge._lock:
                                bridge._seq += 1
                                seq = bridge._seq
                            bridge.picks.put((lat, lon, query.get("id", [""])[0][:100], seq))
                            if query.get("json"):
                                self._send(200, "application/json", json.dumps({"n": seq}).encode("utf-8"))
                            else:
                                self._send(200, "image/gif", _PIXEL)
                            return
                    except (KeyError, ValueError, IndexError):
                        pass
                self._send(403, "image/gif", _PIXEL)

            def log_message(self, *_args):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        threading.Thread(target=self._server.serve_forever, name="map-bridge", daemon=True).start()
        return self.url

    def take(self):
        """Ostatni wybór z mapy (lat, lon, id) albo None; jego numer w last_seq."""
        last = None
        while True:
            try:
                last = self.picks.get_nowait()
            except queue.Empty:
                break
        if last is None:
            return None
        self.last_seq = last[3]
        return last[:3]

    def stop(self):
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
