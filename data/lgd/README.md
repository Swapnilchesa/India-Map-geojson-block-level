# LGD reconciliation · 27 December 2026

Use this release for identifier migration. The source boundaries remain unchanged. A valid directory code establishes a named administrative relationship, not the accuracy of an older polygon.

## Coverage

| Layer | Original shapes | Matched | Unresolved shapes | Official rows without a matched shape |
| --- | ---: | ---: | ---: | ---: |
| District | 780 | 776 | 4 | 14 |
| Development block | 6,803 | 4,863 | 1,940 | 2,573 |

The [LGD Download Directory](https://lgdirectory.gov.in/downloadDirectory.do) supplied **All Districts of India** (790 rows) and **All Development Blocks of India** (7,436 relationships, 7,427 distinct codes). Nine block codes occur in two districts. The block workbook is the reference for this release, even where a portal headline count differs. Workbook SHA-256 values are pinned in [reconcile.py](reconcile.py).

[Crosswalk](crosswalk.csv) contains one row per original district and block polygon. Filter blank district codes to find Mirpur, Muzaffarabad, Nazul and Shahdara and their affected child shapes. Filter block rows with a blank block code for the full review queue. [Missing records](missing.csv) shows the opposite direction. A blank block code **in that file** denotes an unrepresented district.

## Migration

1. Pin the existing version before upgrading. Keep all three replacement layers together. Preserve the old IDs on existing facts. Reconcile totals by state, district and permission scope before switching.
2. For a v1 district, look up legacy_state_id and legacy_district_id on district rows, checking the source label. Ignore null and placeholder identifiers. Never convert a Census identifier by padding it. For example, Gujarat's Bharuch used Census 488, but LGD 488 is Maharashtra's Dharashiv. Bharuch's LGD code is 442. Bhopal changes from 444 to 396. The merged UT of Dadra and Nagar Haveli and Daman and Diu changes from 26 to 38.
3. For an existing polygon join, retain block_shape_id as opaque text. For LGD facts, join on state_lgd, district_lgd and block_lgd together. Preserve leading zeroes for states (two characters) and districts (three). Use unpadded decimal strings for blocks. Exclude blank keys before joining, especially in Power BI dimensions. Do not use null as a shared relationship key.
4. Keep unmatched amounts separate from zero and report them alongside mapped totals. Validate boundary coverage for the project before displaying data. Never automatically transfer historical amounts across an administrative split. Roll back by restoring the previous three layers and their corresponding fact mapping together.

## How the matches were established

- District names are scoped to state. The 651 normalized matches and 125 [explicit aliases](district_aliases.json) are checked against the directory. Where a nonzero Census 2011 code is available, the prior ID must agree with Census or LGD. Of 776 matched district shapes, 771 IDs changed and five were already correct.
- Each block started with a shape ID, not an LGD block code. There are 4,486 unique scoped name matches, two explicit Roman numeral variants and 21 matches after [parent review](parent_reviews.json). Another 354 are inferred boundary matches. There is no runtime fuzzy matching. An unresolved block has either no matching parent (4) or no unique supported match in that district (1,936).
- Parent review compared decoded block polygons with district polygons. The overlap column is the approximate share of the block footprint inside the proposed district in the map coordinate system, rounded to three decimals. It is diagnostic, not a threshold or an area measurement. The Daman and Diu block labels were swapped relative to their coordinates. The polygon near 70.9° E is in Diu and the one near 72.8° E is in Daman. Five reviewed parent corrections retain null block codes. Keep the source name and shape ID when investigating exceptions.
- Some polygons represent taluks, circles or urban areas. Their names can coincide with development blocks. Treat this as a code crosswalk, not a certified replacement boundary survey. New boundaries and ambiguous cases require separate confirmation.

## Checks

Run the offline tests from the repository root with Python 3.9 or newer.

```sh
python3 data/lgd/test_directory.py
```

To verify all rows against the original XLSX downloads, install openpyxl in an isolated environment and run the following command.

```sh
python3 data/lgd/reconcile.py All_Districtof_India_2026-12-27_15-37-41.xlsx All_Blockof_India_2026-12-27_15-38-13.xlsx
```

The default is read-only. A new export will have a new digest. Review its schema, counts, code changes, aliases and parent exceptions first. Update the pins, run with --write in a clean branch and review the crosswalk and missing-record diff. Refresh data/version.json and tests with each accepted release.

Source credit goes to the Ministry of Panchayati Raj, Government of India for LGD identifiers and names, and to geoBoundaries and Survey of India for the original map data. Retain the repository's map data attribution and ODbL terms when distributing derived shapes.

## Boundary review for 2.1

[Spatial evidence](boundary_evidence.csv) covers the original 2,294 unresolved blocks and four districts. Only rows marked `boundary` contribute new codes. These are inferred crosswalks. For strict reporting, exclude `block_match == "boundary"` pending local confirmation. Never join facts directly on the reference columns.

The [India Geodata catalogue](https://yashveeeeeeer.github.io/india-geodata/datasets/admin-blocks/) attributes the reference to LGD. We could not verify a current, directly published nationwide government development-block layer. The mirror contains 7,146 block polygons and differs from the December directory. Its vintage and redistribution rights need confirmation before deploying a replacement layer. The repository retains the original shapes.

For each shape we select the largest intersection by area after equal-area projection (EPSG 6933), zero-distance buffering and topology-preserving 50 m simplification. The two shares divide that approximate area by each polygon's area separately. The filter requires both shares ≥80%, RapidFuzz ratio ≥80 on normalized labels, a valid reference polygon, a unique reference tuple, an unused code, the same state and district and an exact normalized reference name for that tuple in the workbooks. These project thresholds cannot certify block extents.

Of the 1,940 withheld blocks, 1,047 have insufficient mutual overlap, 425 have duplicate or already assigned identifiers, 257 conflict with the directory, 177 need name review, 27 disagree on parent and seven fail geometry validation. Each count reflects the first failed check.

| District shape | Why the code stays blank |
| --- | --- |
| Mirpur and Muzaffarabad | Both reference features use zero and neither name appears in the district export. |
| Nazul | Almost all of Nazul intersects Central, but it covers only 22% of Central. |
| Shahdara | The older layer uses 671. Neither that code nor the name is in the current export. See the [Delhi revenue reorganisation](https://revenue.delhi.gov.in/sites/default/files/revenue/circulars-orders/275980.pdf). |

### Reproduce the optional spatial check

Download [LGD_Blocks.parquet](https://github.com/yashveeeeeeer/india-geodata/releases/download/admin/blocks/LGD_Blocks.parquet) and [LGD_Districts.parquet](https://github.com/yashveeeeeeer/india-geodata/releases/download/admin/districts/LGD_Districts.parquet) into one folder. SHA-256 checks reject changed inputs. Run from the repository root with Node and an isolated Python environment. Set DISTRICTS and BLOCKS to the respective workbook paths and FOLDER to the parquet directory.

```sh
npm install --no-save --package-lock=false topojson-client@3.1.0
python3 -m pip install openpyxl numpy==2.5.5 pyproj==3.8.0 shapely==2.2.0 duckdb==2.0.1 rapidfuzz==4.0.1
python3 data/lgd/boundaries.py "$DISTRICTS" "$BLOCKS" "$FOLDER"
```

Use `--write` to rebuild the evidence before running reconcile.py. The optional `--export candidate.geojson` writes 6,693 valid, nonempty polygons with unique reference tuples and workbook-compatible codes, parents and names. Inspect this independent, incomplete layer separately. Appending it to the existing map would double count areas.
