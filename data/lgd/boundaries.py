"""Rebuild the spatial review queue or export an independent candidate layer."""
import argparse
import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path

import duckdb
import numpy as np
import pyproj
import shapely as sh
from rapidfuzz.fuzz import ratio

from reconcile import HERE, TOPO, check, directory, normal, table

HASHES = {
    "districts": "c205da56ce0538b33b2f66838a4032cef79be7585543686892c8a85a5d21aebc",
    "blocks": "db29c41da1bc30861d227b1a686cd25267ed8c70375587e2a9e760d7ff2542d7",
}


def projected(geometries):
    transform = pyproj.Transformer.from_crs(4326, 6933, always_xy=True)
    geom = sh.transform(geometries, transform.transform, interleaved=False)
    return sh.simplify(sh.buffer(geom, 0), 50)


def compare(source, reference):
    a, b = projected(source), projected(reference)
    aa, ba = sh.area(a), sh.area(b)
    i, j = sh.STRtree(b).query(a, predicate="intersects")
    best = [(0, 0, -1)] * len(a)
    for start in range(0, len(i), 750):
        r, s = i[start:start + 750], j[start:start + 750]
        area = sh.area(sh.intersection(a[r], b[s]))
        for x, y, m, n in zip(r, s, area / aa[r], area / ba[s]):
            if m > 0:
                best[x] = max(best[x], (float(m), float(n), int(y)))
    return best


def export(path, rows, counts, units, states):
    features = []
    for (s, d, k), name, geom in rows:
        key = s, d, k
        if key not in units or counts[key] != 1 or normal(name) != normal(units[key]):
            continue
        if not geom.is_valid or geom.is_empty or geom.geom_type not in ("Polygon", "MultiPolygon"):
            continue
        props = dict(state_lgd=s, district_lgd=d, block_lgd=k, state_name=states[s],
                     district_name=units[s, d, ""], block_name=units[key])
        features.append(dict(type="Feature", properties=props, geometry=sh.geometry.mapping(geom)))
    with path.open("x") as out:
        json.dump(dict(type="FeatureCollection", features=features), out, separators=(",", ":"))
    print("Separate candidate features", len(features))


def audit(args):
    states, _, _, units = directory(args.districts, args.blocks)
    report = []
    for layer, fields in [("districts", "0, dtname"), ("blocks", "block_lgd, block_name")]:
        path = args.folder / ("LGD_" + layer.title() + ".parquet")
        check(hashlib.sha256(path.read_bytes()).hexdigest() == HASHES[layer], path)
        data = duckdb.execute(f"select state_lgd, dist_lgd, {fields}, geometry "
                              "from read_parquet(?) order by OBJECTID", [str(path)]).fetchall()
        rows = [((str(s).zfill(2), str(d).zfill(3), str(k) if k else ""), name or "", sh.from_wkb(wkb))
                for s, d, k, name, wkb in data]
        counts = Counter(r[0] for r in rows)
        if layer == "blocks" and args.export:
            export(args.export, rows, counts, units, states)
        js = """const t=require(process.argv[1]),o=t.objects[process.argv[2]];
        process.stdout.write(JSON.stringify(require('topojson-client').feature(t,o).features))"""
        features = json.loads(subprocess.check_output(["node", "-e", js, str(TOPO / (layer + ".json")), layer]))
        used = {p["block_lgd"] for f in features if (p := f["properties"]).get("block_lgd")
                and p["block_match"] != "boundary"}
        queue = [f for f in features if not f["properties"][layer[:-1] + "_lgd"]
                 or f["properties"].get("block_match") == "boundary"]
        best = compare(np.array([sh.geometry.shape(f["geometry"]) for f in queue]),
                       np.array([r[2] for r in rows]))
        for f, (a, b, idx) in zip(queue, best):
            p = f["properties"]
            source = p.get("source_block_name", p["source_district_name"]).strip()
            key, name, _ = rows[idx] if idx >= 0 else (("", "", ""), "", None)
            s, d, k = key
            score = ratio(normal(source), normal(name))
            if idx < 0:
                reason = "no_overlap"
            elif layer == "districts":
                reason = "zero_code" if d == "000" else "inactive" if key not in units else "partial"
            elif not k or key not in units or normal(name) != normal(units[key]):
                reason = "directory_conflict"
            elif (s, d) != (p["state_lgd"], p["district_lgd"]):
                reason = "parent_conflict"
            elif counts[key] != 1 or k in used:
                reason = "duplicate_or_used"
            elif min(a, b) < .80:
                reason = "partial"
            elif score < 80:
                reason = "name_review"
            elif not rows[idx][2].is_valid:
                reason = "invalid_reference"
            else:
                reason = "boundary"
            report.append([layer[:-1], p.get("block_shape_id", ""), source, *key, name,
                           round(a, 4), round(b, 4), round(score, 2), reason])
    check(len(report) == 2298, "Unexpected review queue")
    print(Counter(r[-1] for r in report))
    content = table("level block_shape_id source ref_state ref_district ref_block ref_name "
                    "source_share reference_share similarity decision", report)
    dest = HERE / "boundary_evidence.csv"
    if args.write:
        dest.write_text(content)
    else:
        check(content == dest.read_text(), "Stale spatial evidence")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for field in ("districts", "blocks", "folder"):
        parser.add_argument(field, type=Path)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--export", type=Path)
    audit(parser.parse_args())
