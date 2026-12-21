"""検証済みリスティングを納品ファイル（CSV・プレビュー・レビュー・確認事項）に書き出す。"""
import argparse
import csv
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import rules_data as rd
from validate_listing import ERROR, Issue, ListingFormatError, load_json, validate

EXIT_OK = 0
EXIT_BLOCKED = 1
EXIT_FORMAT_ERROR = 2
CSV_COLUMNS = (
    ["sku", "title", "highlights"]
    + [f"bullet_{number}" for number in range(1, rd.BULLET_MAX_COUNT + 1)]
    + ["description", "search_terms"]
)
_PLAIN_COLUMNS = ("sku", "title", "highlights", "description", "search_terms")


class ExportBlockedError(RuntimeError):
    """error のあるリスティングが含まれ、出力を中止した場合に送出する。"""


@dataclass(frozen=True)
class ValidatedListing:
    """検証結果付きのリスティング。"""

    source: Path
    listing: Dict[str, Any]
    issues: List[Issue]


def _load_brief(order_dir: Path, listing: Any) -> Optional[Dict[str, Any]]:
    """SKU に対応するブリーフがあれば読み込む。"""
    if not isinstance(listing, dict):
        return None
    path = order_dir / "briefs" / f"{listing.get('sku')}.json"
    return load_json(path) if path.exists() else None


def load_order(order_dir: Path) -> List[ValidatedListing]:
    """注文フォルダ内のリスティングをすべて読み込み、検証する。"""
    output_dir = order_dir / "output"
    paths = sorted(output_dir.glob("*.listing.json"))
    if not paths:
        raise ListingFormatError(f"No *.listing.json files found in {output_dir}")
    items = []
    for path in paths:
        listing = load_json(path)
        issues = validate(listing, _load_brief(order_dir, listing))
        if len(listing["bullets"]) > rd.BULLET_MAX_COUNT:
            raise ListingFormatError(f"{path.name}: More than {rd.BULLET_MAX_COUNT} bullets")
        items.append(ValidatedListing(path, listing, issues))
    return items


def ensure_exportable(items: List[ValidatedListing]) -> None:
    """error のあるリスティングがあれば ExportBlockedError を送出する。"""
    blocked = [item.source.name for item in items if any(i.level == ERROR for i in item.issues)]
    if blocked:
        raise ExportBlockedError(f"Fix errors in these files before exporting: {', '.join(blocked)}")


def _csv_row(listing: Dict[str, Any]) -> Dict[str, str]:
    """1 件のリスティングを CSV の行に変換する。箇条書きは空文字で 5 件に揃える。"""
    row = {column: listing[column] for column in _PLAIN_COLUMNS}
    bullets = listing["bullets"] + [""] * (rd.BULLET_MAX_COUNT - len(listing["bullets"]))
    for number, bullet in enumerate(bullets, start=1):
        row[f"bullet_{number}"] = bullet
    return row


def write_csv(items: List[ValidatedListing], path: Path) -> None:
    """Excel で文字化けしないよう BOM 付き UTF-8 で CSV を書き出す。"""
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for item in items:
            writer.writerow(_csv_row(item.listing))


def write_preview(items: List[ValidatedListing], path: Path) -> None:
    """顧客向けのプレビュー（Markdown）を書き出す。"""
    lines = ["# Listing Preview", ""]
    for item in items:
        listing = item.listing
        lines += [f"## {listing['sku']}", "", f"**Title:** {listing['title']}", ""]
        lines += [f"**Highlights:** {listing['highlights']}", "", "**Bullet points:**", ""]
        lines += [f"- {bullet}" for bullet in listing["bullets"]]
        lines += ["", "**Description:**", "", listing["description"], ""]
        lines += [f"**Search terms:** `{listing['search_terms']}`", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_review(items: List[ValidatedListing], path: Path) -> None:
    """社内確認用の警告一覧を書き出す。"""
    lines = ["# Review checklist (internal, do not send to the client)", ""]
    for item in items:
        warnings = [issue for issue in item.issues if issue.level != ERROR]
        lines += [f"## {item.listing['sku']}", ""]
        lines += [f"- {w.rule} {w.field}: {w.message}" for w in warnings] or ["- No warnings"]
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def write_questions(items: List[ValidatedListing], path: Path) -> None:
    """顧客への確認事項を書き出す。"""
    lines = ["# Open Questions", ""]
    for item in items:
        questions = item.listing.get("open_questions") or []
        if questions:
            lines += [f"## {item.listing['sku']}", ""]
            lines += [f"{number}. {question}" for number, question in enumerate(questions, start=1)]
            lines.append("")
    if len(lines) == 2:
        lines.append("No open questions.")
    path.write_text("\n".join(lines), encoding="utf-8")


def export_order(order_dir: Path) -> List[Path]:
    """注文フォルダを検証し、すべて合格なら納品ファイルを書き出す。"""
    items = load_order(order_dir)
    ensure_exportable(items)
    writers = {
        "listings.csv": write_csv,
        "preview.md": write_preview,
        "review.md": write_review,
        "questions.md": write_questions,
    }
    written = []
    for name, writer in writers.items():
        path = order_dir / "output" / name
        writer(items, path)
        written.append(path)
    return written


def main(argv: Optional[List[str]] = None) -> int:
    """コマンドラインのエントリポイント。終了コードを返す。"""
    parser = argparse.ArgumentParser(description="Export validated listings")
    parser.add_argument("order_dir", help="Order directory, e.g. orders/2026-12-21-acme")
    args = parser.parse_args(argv)
    try:
        written = export_order(Path(args.order_dir))
    except ExportBlockedError as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_BLOCKED
    except (ListingFormatError, OSError) as exc:
        print(f"Input format error: {exc}", file=sys.stderr)
        return EXIT_FORMAT_ERROR
    for path in written:
        print(f"Generated: {path}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
