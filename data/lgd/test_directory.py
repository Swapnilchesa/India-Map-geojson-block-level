"""Run without network access or Excel dependencies using python3 data/lgd/test_directory.py."""
import csv
import json
import unittest
from pathlib import Path

DATA = Path(__file__).resolve().parents[1]


def properties(name):
    obj = json.loads((DATA / "topo" / (name + ".json")).read_bytes())
    return [g["properties"] for g in obj["objects"][name]["geometries"]]


class Geography(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.states = properties("states")
        cls.districts = properties("districts")
        cls.blocks = properties("blocks")

    def test_chain(self):
        states = {s["state_lgd"]: s["state_name"] for s in self.states}
        self.assertEqual(len(states), 36)
        self.assertIn("38", states)
        self.assertNotIn("26", states)
        districts = {}
        for p in self.districts:
            self.assertEqual(p["state_name"], states[p["state_lgd"]])
            code = p["district_lgd"]
            if code is not None:
                self.assertRegex(code, r"^\d{3}$")
                self.assertNotIn(code, districts)
                districts[code] = (p["state_lgd"], p["district_name"])
        self.assertEqual(len(districts), 776)
        self.assertEqual({p["district_name"] for p in self.districts if not p["district_lgd"]},
                         {"Mirpur", "Muzaffarabad", "Nazul", "Shahdara"})
        mapped = set()
        for p in self.blocks:
            self.assertEqual(p["state_name"], states[p["state_lgd"]])
            if p["district_lgd"]:
                self.assertEqual(districts[p["district_lgd"]], (p["state_lgd"], p["district_name"]))
            if p["block_lgd"] is not None:
                self.assertTrue(p["district_lgd"])
                self.assertRegex(p["block_lgd"], r"^[1-9]\d*$")
                key = p["district_lgd"], p["block_lgd"]
                self.assertNotIn(key, mapped)
                mapped.add(key)
        self.assertEqual(len(mapped), 4509)
        self.assertEqual(len({p["block_shape_id"] for p in self.blocks}), 6803)

    def test_regressions(self):
        districts = {p["district_name"]: p["district_lgd"] for p in self.districts}
        for name, code in [("Bharuch", "442"), ("Dharashiv", "488"), ("Bhopal", "396")]:
            self.assertEqual(districts[name], code)
        by_shape = {p["block_shape_id"]: p for p in self.blocks}
        for shape, expected in [
            ("7132399B13323697109777", ("24", "442", "4093")),
            ("7132399B77965127831569", ("23", "437", "4046")),
            ("7132399B27416267019841", ("38", "464", "4275")),
            ("7132399B59184346961338", ("38", "463", "4274")),
            ("7132399B14866638222551", ("07", None, None)),
        ]:
            p = by_shape[shape]
            self.assertEqual((p["state_lgd"], p["district_lgd"], p["block_lgd"]), expected)

    def test_reports(self):
        with (DATA / "lgd/crosswalk.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 7583)
        with (DATA / "lgd/missing.csv").open(encoding="utf-8") as f:
            missing = list(csv.DictReader(f))
        def key(p):
            return p["state_lgd"], p["district_lgd"], p.get("block_lgd") or ""
        actual = {key(p) for p in self.districts if p["district_lgd"]}
        actual.update(key(p) for p in self.blocks if p["block_lgd"])
        self.assertEqual(actual, {key(p) for p in rows if p["district_lgd"] and
                                  (p["level"] == "district" or p["block_lgd"])})
        self.assertTrue(actual.isdisjoint(map(key, missing)))
        self.assertEqual(len(actual.union(map(key, missing))), 790 + 7436)
        self.assertEqual(len({p["block_lgd"] for p in rows + missing if p["block_lgd"]}), 7427)


if __name__ == "__main__":
    unittest.main()
