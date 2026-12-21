"""validate_listing の単体テスト。"""
import ast
import contextlib
import io
import json
import re
import tempfile
import tokenize
import unittest
from pathlib import Path

from fixtures import valid_brief, valid_listing  # noqa: F401  scripts/ をパスに追加する

import validate_listing as vl


def rules_of(issues):
    """指摘のルール ID 集合を返す。"""
    return {issue.rule for issue in issues}


def level_of(issues, rule):
    """指定ルールの指摘レベルを返す。"""
    return next(issue.level for issue in issues if issue.rule == rule)


class TitleTest(unittest.TestCase):
    def test_valid_title_has_no_issues(self):
        self.assertEqual(vl.check_title(valid_listing()["title"]), [])

    def test_t1_over_75_chars(self):
        self.assertIn("T1", rules_of(vl.check_title("x" * 76)))

    def test_t1_exactly_75_chars_is_ok(self):
        self.assertNotIn("T1", rules_of(vl.check_title("x" * 75)))

    def test_t2_forbidden_char(self):
        self.assertIn("T2", rules_of(vl.check_title("Acme Mug!")))

    def test_t3_official_bad_example(self):
        title = ("Baby Boy Outfits Baby Boy fall Winter Clothes Baby Boy "
                 "Long Sleeve Suspender Outfit Sets")
        self.assertIn("T3", rules_of(vl.check_title(title)))

    def test_t3_stop_words_may_repeat(self):
        title = "Mug for Tea and Coffee and Milk and Water"
        self.assertNotIn("T3", rules_of(vl.check_title(title)))

    def test_t4_promotional(self):
        self.assertIn("T4", rules_of(vl.check_title("Acme Mug Free Shipping")))

    def test_t5_decorative_symbol(self):
        self.assertIn("T5", rules_of(vl.check_title("Acme Mug ★ Black")))

    def test_t6_subjective_is_warning(self):
        issues = vl.check_title("Acme Mug Best Seller")
        self.assertEqual(level_of(issues, "T6"), vl.WARNING)

    def test_t7_all_caps(self):
        self.assertIn("T7", rules_of(vl.check_title("ACME COFFEE MUG")))

    def test_t8_number_word(self):
        self.assertIn("T8", rules_of(vl.check_title("Acme Mug Two-Pack")))

    def test_t9_non_language_char(self):
        self.assertIn("T9", rules_of(vl.check_title("Acme Mug Æ")))


class HighlightsTest(unittest.TestCase):
    def test_valid_highlights_has_no_issues(self):
        self.assertEqual(vl.check_highlights(valid_listing()["highlights"]), [])

    def test_h1_over_125_chars(self):
        self.assertIn("H1", rules_of(vl.check_highlights("dishwasher safe, " * 10)))

    def test_h2_full_sentence_is_warning(self):
        issues = vl.check_highlights("This mug is very easy to clean in any dishwasher at home.")
        self.assertEqual(level_of(issues, "H2"), vl.WARNING)


def bullets_with(first):
    """1 件目だけを差し替えた箇条書きを返す。"""
    bullets = valid_listing()["bullets"]
    bullets[0] = first
    return bullets


class BulletsTest(unittest.TestCase):
    def test_valid_bullets_have_no_issues(self):
        self.assertEqual(vl.check_bullets(valid_listing()["bullets"]), [])

    def test_b1_fewer_than_three(self):
        self.assertIn("B1", rules_of(vl.check_bullets(valid_listing()["bullets"][:2])))

    def test_prohibited_content_rules(self):
        cases = {
            "B2": "Premium brand™: Soft and durable",
            "B3": "Fun gift 😀: Great for coworkers",
            "B4": "Material: N/A",
            "B5": "Compatible lids: Fits B0ABCDEFGH lids",
            "B6": "Material: Eco-friendly ceramic body",
            "B7": "Our promise: Full refund if you are unhappy",
            "B10": "EASY CLEANING: DISHWASHER SAFE",
            "B11": "Complete set: Includes two mugs w/ lids",
        }
        for rule, bullet in cases.items():
            with self.subTest(rule=rule):
                issues = vl.check_bullets(bullets_with(bullet))
                self.assertEqual(level_of(issues, rule), vl.ERROR)

    def test_b8_external_info(self):
        for bullet in ("Support: Visit www.acme.com for help",
                       "Support: Email help@acme.com",
                       "Support: Call 555-123-4567 today"):
            with self.subTest(bullet=bullet):
                self.assertIn("B8", rules_of(vl.check_bullets(bullets_with(bullet))))

    def test_empty_bullet_is_placeholder_error(self):
        self.assertIn("B4", rules_of(vl.check_bullets(bullets_with("  "))))

    def test_b9_duplicate_bullets_is_warning(self):
        bullets = valid_listing()["bullets"]
        bullets[1] = bullets[0]
        self.assertEqual(level_of(vl.check_bullets(bullets), "B9"), vl.WARNING)

    def test_style_rules_are_warnings(self):
        cases = {
            "B12": "easy cleaning: Dishwasher safe glaze",
            "B13": "Easy cleaning: Dishwasher safe glaze.",
            "B14": "Easy cleaning and dishwasher safe glaze",
            "B15": "Complete set: Includes 2 mugs",
            "B16": "Long story: " + "word " * 60,
        }
        for rule, bullet in cases.items():
            with self.subTest(rule=rule):
                issues = vl.check_bullets(bullets_with(bullet))
                self.assertEqual(level_of(issues, rule), vl.WARNING)

    def test_b15_measurement_is_allowed(self):
        issues = vl.check_bullets(bullets_with("Travel size: Holds 4 oz of espresso"))
        self.assertNotIn("B15", rules_of(issues))


class DescriptionTest(unittest.TestCase):
    def test_valid_description_has_no_issues(self):
        self.assertEqual(vl.check_description(valid_listing()["description"]), [])

    def test_d1_reports_sub_rule(self):
        issues = vl.check_description("Visit www.acme.com for more mugs.")
        self.assertEqual(rules_of(issues), {"D1"})
        self.assertIn("[B8]", issues[0].message)


class SearchTermsTest(unittest.TestCase):
    def check(self, terms, brand="Acme", title=None):
        if title is None:
            title = valid_listing()["title"]
        return vl.check_search_terms(terms, brand, title)

    def test_valid_search_terms_have_no_issues(self):
        self.assertEqual(self.check(valid_listing()["search_terms"]), [])

    def test_s1_over_250_bytes(self):
        self.assertIn("S1", rules_of(self.check("x" * 251)))

    def test_s1_counts_bytes_not_chars(self):
        self.assertIn("S1", rules_of(self.check("é" * 126)))

    def test_s2_asin(self):
        self.assertIn("S2", rules_of(self.check("mug b0abcdefgh")))

    def test_s3_brand(self):
        self.assertIn("S3", rules_of(self.check("acme tea cup")))

    def test_s3_generic_brand_is_skipped(self):
        self.assertNotIn("S3", rules_of(self.check("generic tea cup", brand="Generic")))

    def test_style_rules_are_warnings(self):
        cases = {
            "S4": "Tea Cup",
            "S5": "tea; cup",
            "S6": "cup for tea",
            "S7": "best tea cup",
            "S8": "cup cups",
            "S9": "coffee cup",
        }
        for rule, terms in cases.items():
            with self.subTest(rule=rule):
                self.assertEqual(level_of(self.check(terms), rule), vl.WARNING)

    def test_s9_bullet_overlap_is_warning(self):
        issues = vl.check_search_terms(
            "gym bottle", title="Acme Mug",
            bullets=["Durable build: Use it at the gym"],
        )
        issue = next(issue for issue in issues if issue.rule == "S9")
        self.assertEqual(issue.level, vl.WARNING)
        self.assertIn("gym", issue.message)
        self.assertIn("Search terms repeat bullet words: gym", issue.message)

    def test_s9_title_overlap_message(self):
        issues = self.check("coffee cup")
        issue = next(issue for issue in issues if issue.rule == "S9")
        self.assertIn("Search terms repeat title words: coffee", issue.message)

    def test_s9_combines_title_and_bullet_overlap(self):
        issues = vl.check_search_terms(
            "coffee gym", title=valid_listing()["title"],
            bullets=["Durable build: Use it at the gym"],
        )
        overlaps = [issue for issue in issues if issue.rule == "S9"]
        self.assertEqual(len(overlaps), 1)
        self.assertIn("Search terms repeat title words: coffee", overlaps[0].message)
        self.assertIn("Search terms repeat bullet words: gym", overlaps[0].message)

    def test_s9_without_bullets_skips_bullet_overlap(self):
        self.assertNotIn("S9", rules_of(self.check("gym bottle", title="Acme Mug")))

    def test_s9_validate_includes_bullets(self):
        issues = vl.validate(valid_listing(search_terms="cup gift"))
        self.assertIn("S9", rules_of(issues))


class ValidateTest(unittest.TestCase):
    def test_valid_listing_has_no_issues(self):
        self.assertEqual(vl.validate(valid_listing(), valid_brief()), [])

    def test_brief_is_optional(self):
        self.assertEqual(vl.validate(valid_listing()), [])

    def test_missing_field_raises(self):
        listing = valid_listing()
        del listing["title"]
        with self.assertRaises(vl.ListingFormatError):
            vl.validate(listing)

    def test_bullets_must_be_string_list(self):
        with self.assertRaises(vl.ListingFormatError):
            vl.validate(valid_listing(bullets="not a list"))

    def test_has_errors_ignores_warnings(self):
        warning = vl.Issue("T6", vl.WARNING, "title", "x")
        self.assertFalse(vl.has_errors([warning]))


class MainTest(unittest.TestCase):
    def run_main(self, listing, *extra):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "listing.json"
            if isinstance(listing, str):
                path.write_text(listing, encoding="utf-8")
            else:
                path.write_text(json.dumps(listing), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = vl.main([str(path), *extra])
            return code, out.getvalue()

    def test_exit_0_when_valid(self):
        code, output = self.run_main(valid_listing())
        self.assertEqual(code, 0)
        self.assertEqual(output, "OK: no issues found\n")

    def test_exit_1_when_error(self):
        code, output = self.run_main(valid_listing(title="x" * 80))
        self.assertEqual(code, 1)
        self.assertIn("T1", output)

    def test_english_title_messages_and_summary(self):
        code, output = self.run_main(valid_listing(title="x" * 105 + "!"))
        self.assertEqual(code, 1)
        self.assertIn("[ERROR] T1 title: Title is 106 characters, limit is 75", output)
        self.assertIn("[ERROR] T2 title: Banned characters: !", output)
        self.assertIn("2 errors, 0 warnings", output)

    def test_exit_2_when_bad_json(self):
        code, _ = self.run_main("{not json")
        self.assertEqual(code, 2)

    def test_json_output(self):
        code, output = self.run_main(valid_listing(title="x" * 80), "--json")
        data = json.loads(output)
        self.assertEqual(code, 1)
        self.assertEqual(data["errors"], 1)
        self.assertEqual(data["issues"][0]["rule"], "T1")


class EnglishOutputTest(unittest.TestCase):
    @staticmethod
    def docstring_lines(source):
        """文字列検査から除外する docstring の行番号を返す。"""
        lines = set()
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if ast.get_docstring(node) is not None:
                statement = node.body[0]
                lines.update(range(statement.lineno, statement.end_lineno + 1))
        return lines

    def check_python_strings(self, path):
        """docstring 以外の文字列に漢字が含まれないことを確認する。"""
        source = path.read_text(encoding="utf-8")
        excluded_lines = self.docstring_lines(source)
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.STRING and token.start[0] not in excluded_lines:
                with self.subTest(path=path.name, line=token.start[0]):
                    self.assertIsNone(re.search(r"[\u4e00-\u9fff]", token.string))

    def test_python_strings_have_no_han_characters(self):
        root = Path(__file__).resolve().parents[1]
        for directory in ("scripts", "tests"):
            for path in sorted((root / directory).rglob("*.py")):
                self.check_python_strings(path)

    def test_exported_markdown_has_no_han_characters(self):
        import export_listing as ex

        with tempfile.TemporaryDirectory() as tmp:
            order = Path(tmp)
            output = order / "output"
            output.mkdir()
            listing = valid_listing(title="Acme Mug Best Seller")
            (output / "MUG-001.listing.json").write_text(json.dumps(listing), encoding="utf-8")
            ex.export_order(order)
            for name in ("preview.md", "review.md", "questions.md"):
                with self.subTest(name=name):
                    self.assertIsNone(re.search(r"[\u4e00-\u9fff]", (output / name).read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
