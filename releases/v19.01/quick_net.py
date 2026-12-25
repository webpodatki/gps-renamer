# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""18.1: połączenia, które nie czekają na niedziałający serwer.

Jedna nazwa (np. overpass-api.de) ma kilka serwerów. Gdy pierwszy nie odpowiada, zwykłe urlopen czeka na niego
pełny limit przy KAŻDYM zapytaniu. Tutaj na samo połączenie jest kilka sekund, a działający serwer jest
zapamiętany i następnym razem idzie pierwszy. Moduł bez Qt."""
import http.client
import socket
import urllib.request

CONNECT_S = 4
_working = {}  # (host, port) → adres, z którym ostatnio udało się połączyć


def connect(address, timeout=None, source_address=None):
    """Jak socket.create_connection, ale z krótkim limitem na połączenie z każdym z serwerów."""
    found = socket.getaddrinfo(*address, 0, socket.SOCK_STREAM)
    found.sort(key=lambda item: item[4] != _working.get(address))
    limit = min(timeout, CONNECT_S) if isinstance(timeout, (int, float)) else CONNECT_S
    error = OSError(f"Brak adresu serwera {address[0]}")
    for family, kind, protocol, _name, target in found:
        sock = None
        try:
            sock = socket.socket(family, kind, protocol)
            sock.settimeout(limit)
            if source_address:
                sock.bind(source_address)
            sock.connect(target)
        except OSError as exc:
            error = exc
            if sock is not None:
                sock.close()
            continue
        sock.settimeout(timeout if isinstance(timeout, (int, float)) else None)
        _working[address] = target
        return sock
    raise error


class _Connection(http.client.HTTPSConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = connect


class _Handler(urllib.request.HTTPSHandler):
    def https_open(self, request):
        return self.do_open(_Connection, request, context=self._context)


def urlopen(request, timeout=25, context=None):
    return urllib.request.build_opener(_Handler(context=context)).open(request, timeout=timeout)
