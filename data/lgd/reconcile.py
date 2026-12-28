"""Check or rebuild geography properties against the Ministry's two LGD exports."""
import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl

HERE = Path(__file__).resolve().parent
TOPO = HERE.parent / "topo"
DIGESTS = {
    "district": "0b7e2f5348bc42266f50dc1065517a3ab644e2ffb28c96b8d3d7d159774a7d2d",
    "block": "aa8efb7fad132e256226ac188413b73baa28821f18a2928c1cfe629028fba130",
}


def normal(name):
    return re.sub(r"[^a-z0-9]", "", name.casefold().replace("&", "and"))


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def records(path, level):
    check(hashlib.sha256(path.read_bytes()).hexdigest() == DIGESTS[level], f"Review new {level} export first")
    book = openpyxl.load_workbook(path, read_only=True)
    try:
        for row in book.active.iter_rows(min_row=3, values_only=True):
            yield [str(int(v)) if isinstance(v, float) else str(v).strip() for v in row]
    finally:
        book.close()


def directory(districts, blocks):
    states, names, census, units = {}, {}, {}, {}
    for row in records(districts, "district"):
        state, district = row[1].zfill(2), row[3].zfill(3)
        states[state] = row[2]
        key = state, normal(row[4])
        check(key not in names and district not in census, row)
        names[key] = district
        census[district] = row[6]
        units[state, district, ""] = row[4]
    for row in records(blocks, "block"):
        state, district, block = row[1].zfill(2), row[3].zfill(3), row[5]
        check((state, district, "") in units and states[state] == row[2], row)
        key = state, district, normal(row[7])
        check(block.isdecimal() and key not in names and (state, district, block) not in units, row)
        names[key] = block
        units[state, district, block] = row[7]
    check((len(states), len(census), len(units)) == (36, 790, 8226), "Incomplete workbook")
    return states, names, census, units


def table(header, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header.split())
    writer.writerows(rows)
    return out.getvalue()


def reconcile(districts, blocks, write=False):
    states, names, census, units = directory(districts, blocks)
    aliases = json.loads((HERE / "district_aliases.json").read_text())
    reviews = json.loads((HERE / "parent_reviews.json").read_text())
    with (HERE / "boundary_evidence.csv").open(encoding="utf-8") as stream:
        evidence = [r for r in csv.DictReader(stream) if r["decision"] == "boundary"]
    spatial = {r["block_shape_id"]: r for r in evidence}
    check(len(spatial) == len(evidence), "Duplicate boundary decision")
    assigned, parents, shapes = set(), {}, set()
    reports, pending = [], defaultdict(list)
    outputs = {}
    layers = {}
    for layer, size in [("states", 36), ("districts", 780), ("blocks", 6803)]:
        path = TOPO / (layer + ".json")
        obj = json.loads(path.read_text())
        layers[path] = obj
        geometries = obj["objects"][layer]["geometries"]
        check(len(geometries) == size, layer)
        for feature in geometries:
            p = feature["properties"]
            old = p.setdefault("legacy_state_id", p["state_lgd"])
            s = "38" if old == "26" else old
            check(s in states, old)
            p.update(state_lgd=s, state_name=states[s])
            if layer == "states":
                continue
            raw = p.setdefault("source_district_name", p["district_name"])
            original = p.setdefault("legacy_district_id", p["district_lgd"])
            label = aliases.get(s, {}).get(raw, raw)
            d = names.get((s, normal(label)))
            p.update(district_lgd=d, district_name=units[s, d, ""] if d else raw)
            parent = old, original, raw
            if layer == "districts":
                check(parent not in parents, parent)
                parents[parent] = d
                if d:
                    check((s, d, "") not in assigned, parent)
                    if census[d] != "0":
                        check(str(int(original)) == census[d] or original == d, parent)
                    assigned.add((s, d, ""))
                state = "unresolved" if not d else "alias" if label != raw else "name"
                reports.append(["district", old, original, raw.strip(), "", "", s, d, "", state])
                continue
            check(parent in parents and parents[parent] == d, parent)
            shape = p["block_shape_id"]
            check(shape and shape not in shapes, shape)
            shapes.add(shape)
            block_name = p.setdefault("source_block_name", p["block_name"])
            if shape in reviews:
                review = reviews[shape]
                check(block_name == review["source"], shape)
                s, d, code = review["state"], review["district"], review["block"]
                check((s, d, "") in assigned and (s, d, code or "") in units, shape)
                p.update(state_lgd=s, state_name=states[s], district_lgd=d, district_name=units[s, d, ""])
            else:
                label = {"Memari - I": "Memari-1", "Karimpur - I": "Karimpur-1"}.get(block_name, block_name)
                code = names.get((s, d, normal(label)))
            pending[s, d, code].append(p)

    check(reviews.keys() <= shapes, "Unused parent review")
    reserved = {k for (_, _, k), group in pending.items() if k and len(group) == 1}
    for (s, d, code), group in pending.items():
        for p in group:
            # A duplicated name within a district cannot establish a unique shape.
            matched = code if len(group) == 1 else None
            if matched:
                assigned.add((s, d, matched))
            status = ("name" if matched else "unknown_parent" if not d else
                      "multiple_shapes" if code else "no_scoped_match")
            if matched and p["block_shape_id"] in reviews:
                status = "reviewed_parent"
            elif matched and normal(p["source_block_name"]) != normal(units[s, d, matched]):
                status = "alias"
            row = spatial.pop(p["block_shape_id"], None)
            if row:
                target = row["ref_block"]
                check(not matched and target and target not in reserved, row)
                check((s, d) == (row["ref_state"], row["ref_district"]), row)
                check(row["source"] == p["source_block_name"].strip(), row)
                check(normal(row["ref_name"]) == normal(units[s, d, target]), row)
                check(min(float(row["source_share"]), float(row["reference_share"])) >= .8
                      and float(row["similarity"]) >= 80, row)
                matched, status = target, "boundary"
                reserved.add(target)
                assigned.add((s, d, target))
            p.update(block_lgd=matched, block_match=status,
                     block_name=units[s, d, matched] if matched else p["source_block_name"])
            reports.append(["block", p["legacy_state_id"], p["legacy_district_id"],
                            p["source_district_name"].strip(), p["block_shape_id"],
                            p["source_block_name"].strip(), s, d, matched, status])
    check(not spatial, "Unused boundary decision")
    for path, obj in layers.items():
        outputs[path] = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    outputs[HERE / "crosswalk.csv"] = table(
        "level legacy_state_id legacy_district_id source_district_name block_shape_id "
        "source_block_name state_lgd district_lgd block_lgd status", reports)
    outputs[HERE / "missing.csv"] = table(
        "state_lgd district_lgd block_lgd lgd_name",
        [(*key, units[key]) for key in sorted(units.keys() - assigned)])
    for file, content in outputs.items():
        if write:
            file.write_text(content, encoding="utf-8")
        else:
            check(file.read_bytes() == content.encode(), f"Stale or modified {file.name}")
    print(Counter((r[0], r[-1]) for r in reports))
    print("Missing district/block relationships", len(units) - len(assigned))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("districts", type=Path)
    parser.add_argument("blocks", type=Path)
    parser.add_argument("--write", action="store_true")
    reconcile(**vars(parser.parse_args()))
