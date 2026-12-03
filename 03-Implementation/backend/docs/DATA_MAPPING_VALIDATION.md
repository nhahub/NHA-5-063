# Day 5 processed data / mapping audit

**Read-only validation** against user-supplied mapping and processed ZIP files; originals unchanged.

## Verified
- Train: **31,093**, validation: **6,663**, test: **6,663** records; total **44,419**.
- All three files contain 14 columns: `id`, `gender`, `masterCategory`, `subCategory`, `articleType`, `baseColour`, `season`, `usage`, `productDisplayName`, `image_path`, `name_clean`, `colour_family`, `canonical_group`, `master_5`.
- No missing values in any column, duplicate nonblank IDs within splits, or product-ID overlaps between any pair of splits.
- Six mapping files contain respectively 20, 164, 47, 2, 19 and 15 records (article, category, colour, master, rare, subcategory). No duplicated or conflicting definitions for the inspected key structure.
- **IMPORTANT:** `master_5` contains **six observed values**, not five: `accessories`, `apparel`, `footwear`, `home`, `other`, `personal care`. `home` appears once in validation only. Confirm intended five-category scope and mapping before enforcing five-class model outputs. Do not delete or relabel the source record silently.
- `canonical_group` has **33** observed values; `colour_family` has **15** observed values including `unknown`.

## Limitations
- Input image paths reference external Colab/Drive locations; no raw images provided and no image validation was attempted.
- This check validates CSV consistency, not correct semantic labels, ground truth quality, training performance or model predictions.
- A mapping row can be absent without triggering an error if not tested against every processed record; further semantic/join coverage requires a team-approved lookup precedence.

## Reproduce (PowerShell)
`python scripts/validate_canonical_data.py --mapping-dir "C:\path\to\mapping" --processed-dir "C:\path\to\processed" --output docs/DAY5_DATA_AUDIT.json`
