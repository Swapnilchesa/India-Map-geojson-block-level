# India Admin Hierarchy — TopoJSON

LGD-keyed, web-optimised TopoJSON for India's three-level admin hierarchy (State → District → CD Block). Bundled with this repo so the skills under `skills/` can build drill-down maps without any external data pipeline.

## Files

| File | Features | Raw size | Wire (gzip) |
|---|---:|---:|---:|
| `topo/states.json` | 36 | 204 KB | ~71 KB |
| `topo/districts.json` | 780 | 1.76 MB | ~560 KB |
| `topo/blocks.json` | 6,803 | 6.81 MB | ~1549 KB |

jsDelivr auto-serves gzipped when served with `application/json` MIME (which `.json` triggers by extension).

## jsDelivr URLs

```
https://cdn.jsdelivr.net/gh/Swapnilchesa/India-Map-geojson-block-level@main/data/topo/states.json
https://cdn.jsdelivr.net/gh/Swapnilchesa/India-Map-geojson-block-level@main/data/topo/districts.json
https://cdn.jsdelivr.net/gh/Swapnilchesa/India-Map-geojson-block-level@main/data/topo/blocks.json
```

Pin a tag for production: replace `@main` with `@v1.0.0` (or a short SHA).

## LGD joins in version 2

[Read the migration and coverage notes](lgd/README.md) before updating. The 27 December 2026 code refresh retains the older geometry. Pin the same commit for all three layers. Do not combine v1 metrics with v2 shapes.

| Map level | Property | Example | Contract |
| --- | --- | --- | --- |
| State or UT | state_lgd | `"24"` | Two-digit text |
| District | district_lgd | `"442"` | Three-digit text, nullable |
| Development block | block_lgd | `"4093"` | Decimal text without padding, nullable |
| Map polygon | block_shape_id | `"7132399B13323697109777"` | Stable rendering key |

The example is Bharuch in Gujarat. Resolve metrics through the **state, district and block** tuple to the shape ID used in existing renderers. Exclude null keys before joining. Never assign an unknown area to the closest label. Legacy identifiers are available for migration only.

TopoJSON object names: `topo.objects.states`, `topo.objects.districts`, `topo.objects.blocks`.

## Install-time copy (recommended for production)

```bash
mkdir -p <your app>/public/geo
cd <your app>/public/geo
for f in states districts blocks; do
  curl -sSL -o "${f}.json" \
    "https://cdn.jsdelivr.net/gh/Swapnilchesa/India-Map-geojson-block-level@main/data/topo/${f}.json"
done
```

Frappe: run `bench build --app <app>` afterwards. React/Angular: place under `public/` or `assets/` and reference by relative path.

## Provenance

- **State + district geometry + LGD codes.** Survey-of-India-style shapefiles reprojected from Lambert Conformal Conic to EPSG:4326. Disputed polygons removed. `UTTAR>KHAND → UTTARAKHAND` typo fixed. State-LGD dictionary applied.
- **Block geometry.** geoBoundaries-style GeoJSON re-parented onto the above districts via centroid-in-polygon spatial join (EPSG:6933 equal-area centroids → EPSG:4326 → `sjoin` within, fallback `sjoin_nearest`).
- **Simplification.** States at ~0.01° (~1 km), districts at ~0.003° (~300 m), blocks at source resolution. Fine for dashboards; use raw shapefiles for GIS work.

## Coverage

See the [full crosswalk](lgd/crosswalk.csv) and [unrepresented LGD records](lgd/missing.csv). A matching name and administrative parent do not certify boundary accuracy.

## Version

See `version.json`. Bump on any upstream data refresh or schema change.

## License

Data is a derivative of geoBoundaries (ODbL-1.0) and Survey of India (open). Redistribution under **ODbL-1.0**. Credit: geoBoundaries + Survey of India.

Skill documentation and code under `skills/` is MIT (see root `LICENSE`).
