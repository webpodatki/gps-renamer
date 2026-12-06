import importlib.util
import queue
import tempfile
import threading
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

SOURCE = Path(__file__).resolve().parents[1] / "releases/v10.0.1/GPS_Renamer_v10_0_1.py"
SPEC = importlib.util.spec_from_file_location("candidate_hotfix", SOURCE)
APP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(APP)


def worker(paths, radius=15):
    app = APP.GPSRenamerApp.__new__(APP.GPSRenamerApp)
    app.events = queue.Queue()
    app.cancel_event = threading.Event()
    app.pause_event = threading.Event()
    app.pause_event.set()
    app._next_nominatim_at = 0.0
    app._online_retry_at = 0.0
    app._previous_analysis = None
    app._active_online_lookup = True
    app._active_correlation = None
    app._active_place_fallback = False
    app._active_search_radius = radius
    app.selected_photo_paths = paths
    return app


def fake_photo(path):
    return datetime(2026, 1, 1, 12), (52 + int(path.stem) * 0.001, 20), {"model": "Test"}


ADDRESS = {"parts": ("Miasto", "Ulica", "1"), "distance_m": 4,
           "confidence": "WYSOKA", "source": "Test"}


class GeocodingThrottleTest(unittest.TestCase):
    def test_wait_survives_running_event_and_observes_cancellation(self):
        app = worker([])
        self.assertTrue(app._wait_for_nominatim())
        start = time.monotonic()
        self.assertTrue(app._wait_for_nominatim())
        self.assertGreaterEqual(time.monotonic() - start, APP.NOMINATIM_DELAY - 0.02)
        app.cancel_event.set()
        self.assertFalse(app._wait_for_nominatim())

    def test_629_stops_both_services_and_report_still_contains_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            paths = [folder / f"{n}.jpg" for n in range(4)]
            APP._configure_photo_paths(folder)
            APP.save_json(APP.CACHE_V7, {APP.coord_key(52.003, 20): ADDRESS})
            app = worker(paths)
            error = HTTPError("https://example.test", 629, "Unknown Error", {}, None)
            with patch.object(APP, "read_photo", side_effect=fake_photo), \
                 patch.object(APP, "reverse_lookup", side_effect=[ADDRESS, error]) as reverse, \
                 patch.object(APP, "overpass_candidates") as fallback:
                app._worker()
            self.assertEqual(reverse.call_count, 2)
            fallback.assert_not_called()
            self.assertGreater(app._online_retry_at, time.monotonic())
            rows = {r["Oryginalna nazwa"]: r for r in APP._csv_rows(APP.RESULTS_FILE)}
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows["0.jpg"]["Numer budynku"], "1")
            self.assertEqual(rows["2.jpg"]["Status źródłowy"], "ONLINE_WSTRZYMANE")
            self.assertEqual(rows["3.jpg"]["Numer budynku"], "1")

            app._previous_analysis = app.correlation_context
            with patch.object(APP, "read_photo", side_effect=fake_photo), \
                 patch.object(APP, "reverse_lookup") as reverse, \
                 patch.object(APP, "overpass_candidates") as fallback:
                app._worker()
            reverse.assert_not_called()
            fallback.assert_not_called()

    def test_repeated_temporary_errors_stop_after_three_attempts(self):
        with tempfile.TemporaryDirectory() as tmp:
            APP._configure_photo_paths(Path(tmp))
            app = worker([Path(tmp) / f"{n}.jpg" for n in range(5)])
            with patch.object(APP, "read_photo", side_effect=fake_photo), \
                 patch.object(APP, "NOMINATIM_DELAY", 0), \
                 patch.object(APP, "reverse_lookup", side_effect=TimeoutError) as reverse, \
                 patch.object(APP, "overpass_candidates") as fallback:
                app._worker()
            self.assertEqual(reverse.call_count, 3)
            fallback.assert_not_called()
            self.assertEqual(len(APP._csv_rows(APP.RESULTS_FILE)), 5)

    def test_overpass_does_not_switch_endpoint_after_refusal(self):
        error = HTTPError("https://example.test", 429, "Too Many Requests", {"Retry-After": "120"}, None)
        with patch.object(APP, "http_json", side_effect=error) as request, patch.object(APP, "log_error"):
            with self.assertRaises(HTTPError):
                APP.overpass_candidates(52, 20)
        self.assertEqual(request.call_count, 1)
        self.assertEqual(APP.service_retry_delay(error), 120)

    def test_overpass_stops_after_refusal_and_keeps_easy_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            APP._configure_photo_paths(Path(tmp))
            app = worker([Path(tmp) / f"{n}.jpg" for n in range(4)])
            incomplete = {"parts": ("Miasto", "", ""), "confidence": "BRAK"}
            error = HTTPError("https://example.test", 429, "Too Many Requests", {}, None)
            with patch.object(APP, "read_photo", side_effect=fake_photo), \
                 patch.object(APP, "NOMINATIM_DELAY", 0), \
                 patch.object(APP, "reverse_lookup", side_effect=[ADDRESS, incomplete, incomplete, incomplete]), \
                 patch.object(APP, "overpass_candidates", side_effect=error) as fallback:
                app._worker()
            self.assertEqual(fallback.call_count, 1)
            rows = {r["Oryginalna nazwa"]: r for r in APP._csv_rows(APP.RESULTS_FILE)}
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows["0.jpg"]["Numer budynku"], "1")


if __name__ == "__main__":
    unittest.main()
