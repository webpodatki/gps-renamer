# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Zatrzymywalne oczekiwanie na operacje sieciowe o ograniczonej współbieżności."""
from collections import defaultdict
from queue import Empty, Queue
from threading import BoundedSemaphore, Thread
from time import monotonic


class WaitCancelled(InterruptedError):
    """Przebieg przestał czekać na sieć."""


class NetworkWait:
    def __init__(self):
        # One blocked operation may finish after a restart. Limit lingering requests.
        self.slots = defaultdict(lambda: BoundedSemaphore(2))
        self.slots["PRG"] = BoundedSemaphore(1)

    def call(self, service, cancelled, action, *, deadline=None):
        if cancelled.is_set():
            raise WaitCancelled
        if deadline is not None and monotonic() >= deadline:
            raise TimeoutError("Wyczerpano budżet czasu online.")
        slot = self.slots[service]
        if not slot.acquire(blocking=False):
            raise OSError(f"{service}: wcześniejsze połączenie jest jeszcze zamykane.")
        outcome = Queue(maxsize=1)

        def run():
            try:
                outcome.put((True, action()))
            except BaseException as error:
                outcome.put((False, error))
            finally:
                slot.release()

        thread = Thread(target=run, daemon=True, name=f"GPS Renamer · {service}")
        try:
            thread.start()
        except BaseException:
            slot.release()
            raise
        while not cancelled.is_set():
            remaining = 0.05 if deadline is None else min(0.05, deadline - monotonic())
            if remaining <= 0:
                raise TimeoutError("Upłynął limit oczekiwania na odpowiedź.")
            try:
                success, value = outcome.get(timeout=remaining)
            except Empty:
                continue
            if cancelled.is_set():
                raise WaitCancelled
            if success:
                return value
            raise value
        raise WaitCancelled
