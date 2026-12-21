# Amazon Listing Compliance Checker

Checks Amazon US product listings against the 2026 Seller Central rules **before** you upload them, then exports seller-ready files. Pure Python standard library, no dependencies, 56 automated tests.

## Why

In 2026 Amazon cut most titles to 75 characters and tightened bullet-point and search-term rules. Listings that break them get truncated or suppressed. This tool catches those problems automatically, so a listing is fixed before it reaches Amazon.

## What it checks

| Area | Examples |
|:--|:--|
| Title | 75-character limit, banned characters (`! $ ? _ { } ^ ¬ ¦`), a word used more than twice, promotional words such as "best" |
| Highlights | 125-character limit, comma-separated phrases |
| Bullet points | At least 3, banned symbols and emoji, prohibited claims ("eco-friendly", "antibacterial" …), guarantees, banned abbreviations (`qty`, `pkg`, `w/`, `approx.`), all caps |
| Description | Length and formatting |
| Search terms | 250-byte limit, no brand or ASIN, lowercase, no repeats, no overlap with the title or bullets |

Each rule has an ID (for example `T1` for title length). Official requirements are reported as errors; Amazon's best-practice guidelines are reported as warnings. The rule sources and the date they were verified are in [`rules/amazon-us.md`](rules/amazon-us.md).

## Usage

```bash
# Check one listing (exit code: 0 = no errors, 1 = errors found, 2 = invalid input)
python3 scripts/validate_listing.py examples/sample-order/output/BOT-001.listing.json

# Also check that the brand is not repeated in search terms
python3 scripts/validate_listing.py <listing.json> --brief <brief.json>

# Machine-readable output
python3 scripts/validate_listing.py <listing.json> --json

# Export all validated listings in an order folder
python3 scripts/export_listing.py <order-folder>
```

The export step writes:

- `listings.csv` – upload-ready spreadsheet (UTF-8 with BOM, opens cleanly in Excel)
- `preview.md` – easy-to-read preview for the seller
- `questions.md` – facts that were missing or contradictory in the product materials
- `review.md` – internal review checklist

## Example

[`examples/sample-order/`](examples/sample-order/) contains a fictional product (a 24 oz insulated bottle) end to end: raw product notes → structured brief → listing → exported files.

## Project layout

| Path | Purpose |
|:--|:--|
| `scripts/` | Validator (`validate_listing.py`), rule data (`rules_data.py`), exporter (`export_listing.py`) |
| `tests/` | Unit tests |
| `rules/amazon-us.md` | Rule excerpts and verification date |
| `templates/client-intake-form.md` | Intake form for sellers |
| `examples/` | Fictional sample order |

## Tests

```bash
python3 -m unittest discover tests
```

Requires Python 3.9 or later.
