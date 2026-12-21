"""export_listing の単体テスト。"""
import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from fixtures import valid_brief, valid_listing

import export_listing as ex
from validate_listing import ListingFormatError


def make_order(root, listings, briefs=()):
    """一時ディレクトリに注文フォルダを作成する。"""
    order = Path(root) / "order"
    (order / "output").mkdir(parents=True)
    (order / "briefs").mkdir()
    for listing in listings:
        path = order / "output" / f"{listing['sku']}.listing.json"
        path.write_text(json.dumps(listing), encoding="utf-8")
    for brief in briefs:
        (order / "briefs" / f"{brief['sku']}.json").write_text(json.dumps(brief), encoding="utf-8")
    return order


class ExportOrderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_writes_all_files(self):
        order = make_order(self.tmp.name, [valid_listing()], [valid_brief()])
        written = ex.export_order(order)
        names = sorted(path.name for path in written)
        self.assertEqual(names, ["listings.csv", "preview.md", "questions.md", "review.md"])

    def test_csv_has_bom_and_columns(self):
        order = make_order(self.tmp.name, [valid_listing()])
        ex.export_order(order)
        raw = (order / "output" / "listings.csv").read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        with (order / "output" / "listings.csv").open(encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(list(rows[0].keys()), ex.CSV_COLUMNS)
        self.assertEqual(rows[0]["title"], valid_listing()["title"])

    def test_csv_pads_missing_bullets(self):
        listing = valid_listing(bullets=valid_listing()["bullets"][:3])
        order = make_order(self.tmp.name, [listing])
        ex.export_order(order)
        with (order / "output" / "listings.csv").open(encoding="utf-8-sig", newline="") as fh:
            row = next(csv.DictReader(fh))
        self.assertEqual(row["bullet_4"], "")
        self.assertEqual(row["bullet_5"], "")

    def test_questions_file_lists_questions(self):
        order = make_order(self.tmp.name, [valid_listing()])
        ex.export_order(order)
        text = (order / "output" / "questions.md").read_text(encoding="utf-8")
        self.assertIn("Is the mug microwave safe?", text)

    def test_review_file_lists_warnings(self):
        listing = valid_listing(title="Acme Ceramic Coffee Mug, Best Seller")
        order = make_order(self.tmp.name, [listing])
        ex.export_order(order)
        text = (order / "output" / "review.md").read_text(encoding="utf-8")
        self.assertIn("T6", text)

    def test_blocks_when_any_listing_has_error(self):
        bad = valid_listing(sku="BAD-001", title="x" * 80)
        order = make_order(self.tmp.name, [valid_listing(), bad])
        with self.assertRaises(ex.ExportBlockedError) as ctx:
            ex.export_order(order)
        self.assertIn("BAD-001.listing.json", str(ctx.exception))
        self.assertFalse((order / "output" / "listings.csv").exists())

    def test_brand_from_brief_is_checked(self):
        listing = valid_listing(search_terms="acme tea cup")
        order = make_order(self.tmp.name, [listing], [valid_brief()])
        with self.assertRaises(ex.ExportBlockedError):
            ex.export_order(order)

    def test_no_listings_is_format_error(self):
        order = make_order(self.tmp.name, [])
        with self.assertRaises(ListingFormatError):
            ex.export_order(order)

    def test_more_than_five_bullets_is_format_error(self):
        bullets = valid_listing()["bullets"] + ["Extra detail: Sixth bullet text here"]
        order = make_order(self.tmp.name, [valid_listing(bullets=bullets)])
        with self.assertRaises(ListingFormatError):
            ex.export_order(order)


class MainTest(unittest.TestCase):
    def run_main(self, order):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return ex.main([str(order)])

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.run_main(make_order(tmp, [valid_listing()])), 0)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.run_main(make_order(tmp, [valid_listing(title="x" * 80)])), 1)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.run_main(make_order(tmp, [])), 2)


if __name__ == "__main__":
    unittest.main()
