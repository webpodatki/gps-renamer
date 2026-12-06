import importlib.util
import unittest
from datetime import datetime, timedelta
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "releases/v9.3.7/GPS_Renamer_v9_3_7.py"
SPEC = importlib.util.spec_from_file_location("candidate", SOURCE)
APP = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(APP)

ADDRESS = ("Miasto", "Ulica", "29")
OTHER = ("Miasto", "Inna", "66A")


def photo(index, seconds, meters):
    return (Path(f"{index}.jpg"), datetime(2026, 1, 1) + timedelta(seconds=seconds),
            (50 + meters / 111195, 20), {"make": "Test", "model": "Test"})


def evidence(rows, addresses):
    return {APP.coord_key(*row[2]): {"parts": parts, "confidence": "WYSOKA", "distance_m": 2}
            for row, parts in zip(rows, addresses)}


class AddressCorrelationTest(unittest.TestCase):
    def test_no_spatial_or_temporal_chaining(self):
        for rows in ([photo(1, 0, 0), photo(2, 1, 10), photo(3, 2, 20)],
                     [photo(1, 0, 0), photo(2, 90, 0), photo(3, 180, 0)]):
            decisions = APP.correlate_addresses(rows, evidence(rows, [ADDRESS] * 3))
            self.assertEqual(len([v for v in decisions.values() if v.get("group")]), 2)

    def test_repeated_key_is_one_observation(self):
        rows = [photo(1, 0, 0), photo(2, 1, 0), photo(3, 2, 5)]
        decisions = APP.correlate_addresses(rows, evidence(rows[:2], [ADDRESS] * 2))
        self.assertNotIn("applied", decisions[rows[2][0]])

    def test_two_supporting_keys_fill_missing_address(self):
        rows = [photo(i, i, 4 * i) for i in range(3)]
        source = evidence(rows[:2], [ADDRESS] * 2)
        decisions = APP.correlate_addresses(rows, source)
        self.assertEqual(decisions[rows[2][0]]["applied"], ADDRESS)
        self.assertEqual(len(source), 2)

    def test_conflicting_good_addresses_are_flagged(self):
        rows = [photo(i, i, 4 * i) for i in range(3)]
        decisions = APP.correlate_addresses(rows, evidence(rows, [ADDRESS, ADDRESS, OTHER]))
        self.assertTrue(all(v.get("reason") and not v.get("applied") for v in decisions.values()))

    def test_short_gps_jump_is_one_review_group(self):
        # Synthetic positions reproduce the approximate distances and times of the field case.
        rows = [photo(1, 0, 0), photo(2, 65, 244), photo(3, 78, 244),
                photo(4, 80, 244), photo(5, 162, 17)]
        decisions = APP.correlate_addresses(rows, evidence(rows, [ADDRESS, OTHER, OTHER, OTHER, ADDRESS]))
        flagged = {path: v for path, v in decisions.items() if v.get("jump")}
        self.assertEqual(set(flagged), {row[0] for row in rows[1:4]})
        self.assertEqual(len({v["group"] for v in flagged.values()}), 1)
        self.assertTrue(all(v["proposal"] == ADDRESS and not v.get("applied") for v in flagged.values()))

    def test_cancellation_discards_partial_decisions(self):
        self.assertEqual(APP.correlate_addresses([photo(1, 0, 0)], {}, checkpoint=lambda: False), {})


if __name__ == "__main__":
    unittest.main()
