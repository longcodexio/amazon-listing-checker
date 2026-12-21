"""Amazon US リスティングを公式ルールに照らして検証する。

ルール ID は設計書（docs/specs/2026-12-21-amazon-listing-pipeline-design.md）第 2 節に対応する。
"""
import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from itertools import combinations
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import rules_data as rd

ERROR = "error"
WARNING = "warning"
EXIT_OK = 0
EXIT_HAS_ERRORS = 1
EXIT_FORMAT_ERROR = 2
TEXT_FIELDS = ("sku", "title", "highlights", "description", "search_terms")

# 絵文字・装飾記号（★ ✓ など）
EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]")
# 英数字の単語（ハイフン・アポストロフィ付きの複合語を 1 語とみなす）
WORD_RE = re.compile(r"[a-z0-9]+(?:['’-][a-z0-9]+)*")
# ASIN（B0 で始まる 10 桁の英数字）
ASIN_RE = re.compile(r"\bB0[A-Z0-9]{8}\b")
# URL・メールアドレス・電話番号（外部情報）
URL_RE = re.compile(r"https?://|www\.|\b[\w-]+\.(?:com|net|org|io|co)\b", re.IGNORECASE)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
PHONE_MIN_DIGITS = 10
# 箇条書きの末尾に付けてはいけない句読点
TRAILING_PUNCTUATION = (".", "!", "?", ";", ",", ":")
# 単独の数字 1〜9（測定値の単位が続く場合を除く）
_UNIT_ALTERNATION = "|".join(re.escape(unit) for unit in rd.MEASUREMENT_UNITS)
SMALL_DIGIT_RE = re.compile(
    r"(?<![\w.,/-])[1-9](?![\w.,/%-])(?!\s*(?:" + _UNIT_ALTERNATION + r")\b)",
    re.IGNORECASE,
)
# 検索キーワードで避けるべき句読点
SEARCH_PUNCTUATION_RE = re.compile(r"[;:,\-\u2013\u2014]")
GENERIC_BRAND = "generic"


class ListingFormatError(ValueError):
    """リスティング JSON の形式が不正な場合に送出する。"""


@dataclass(frozen=True)
class Issue:
    """検証で見つかった 1 件の指摘。"""

    rule: str
    level: str
    field: str
    message: str


def words(text: str) -> List[str]:
    """テキストを小文字の単語リストに分割する。"""
    return WORD_RE.findall(text.lower())


def contains_phrase(text: str, phrase: str) -> bool:
    """語の境界を考慮して、フレーズが含まれるかを判定する。"""
    pattern = r"(?<![a-z0-9])" + re.escape(phrase.lower()) + r"(?![a-z0-9])"
    return re.search(pattern, text.lower()) is not None


def find_phrases(text: str, phrases: Iterable[str]) -> List[str]:
    """テキストに含まれるフレーズをすべて返す。"""
    return [phrase for phrase in phrases if contains_phrase(text, phrase)]


def is_all_caps(text: str) -> bool:
    """英字が 4 文字以上あり、すべて大文字であれば True を返す。"""
    letters = [char for char in text if char.isalpha()]
    return len(letters) >= 4 and all(char.isupper() for char in letters)


def _repeated_words(text: str) -> List[str]:
    """ストップワードを除き、上限を超えて繰り返される単語を返す。"""
    counts = Counter(word for word in words(text) if word not in rd.STOP_WORDS)
    return sorted(word for word, count in counts.items() if count > rd.TITLE_MAX_WORD_REPEAT)


def check_title(title: str) -> List[Issue]:
    """商品名を検証する（T1〜T9）。"""
    field = "title"
    issues = []
    if len(title) > rd.TITLE_MAX_CHARS:
        issues.append(Issue("T1", ERROR, field, f"Title is {len(title)} characters, limit is {rd.TITLE_MAX_CHARS}"))
    forbidden = sorted(set(title) & rd.TITLE_FORBIDDEN_CHARS)
    if forbidden:
        issues.append(Issue("T2", ERROR, field, f"Banned characters: {' '.join(forbidden)}"))
    repeated = _repeated_words(title)
    if repeated:
        issues.append(Issue("T3", ERROR, field, f"Words used more than twice: {', '.join(repeated)}"))
    promotional = find_phrases(title, rd.PROMOTIONAL_PHRASES)
    if promotional:
        issues.append(Issue("T4", ERROR, field, f"Promotional words: {', '.join(promotional)}"))
    if EMOJI_RE.search(title):
        issues.append(Issue("T5", ERROR, field, "Contains emoji or decorative symbols"))
    subjective = find_phrases(title, rd.SUBJECTIVE_PHRASES)
    if subjective:
        issues.append(Issue("T6", WARNING, field, f"Subjective words: {', '.join(subjective)}"))
    if is_all_caps(title):
        issues.append(Issue("T7", WARNING, field, "Title is all uppercase"))
    number_words = find_phrases(title, rd.NUMBER_WORDS)
    if number_words:
        issues.append(Issue("T8", WARNING, field, f"Use digits for numbers: {', '.join(number_words)}"))
    non_language = sorted(set(title) & rd.NON_LANGUAGE_CHARS)
    if non_language:
        issues.append(Issue("T9", WARNING, field, f"Non-language ASCII characters: {' '.join(non_language)}"))
    return issues


def check_highlights(highlights: str) -> List[Issue]:
    """商品ハイライトを検証する（H1〜H2）。"""
    field = "highlights"
    issues = []
    if len(highlights) > rd.HIGHLIGHTS_MAX_CHARS:
        issues.append(Issue(
            "H1", ERROR, field, f"Highlights are {len(highlights)} characters, limit is {rd.HIGHLIGHTS_MAX_CHARS}"))
    phrases = [phrase.strip() for phrase in highlights.split(",") if phrase.strip()]
    too_long = [phrase for phrase in phrases if len(words(phrase)) > rd.HIGHLIGHT_PHRASE_MAX_WORDS]
    if highlights.rstrip().endswith(".") or too_long:
        issues.append(Issue("H2", WARNING, field, "Use comma-separated phrases instead of complete sentences"))
    return issues


def has_phone(text: str) -> bool:
    """10 桁以上の数字を含む電話番号らしき文字列があれば True を返す。"""
    return any(len(re.sub(r"\D", "", match)) >= PHONE_MIN_DIGITS for match in PHONE_RE.findall(text))


def _prohibited_content(text: str) -> List[Tuple[str, str]]:
    """箇条書き・説明文に共通する禁止内容を (ルール ID, メッセージ) のリストで返す。"""
    found = []
    chars = sorted(set(text) & rd.BULLET_FORBIDDEN_CHARS)
    if chars:
        found.append(("B2", f"Banned characters: {' '.join(chars)}"))
    if EMOJI_RE.search(text):
        found.append(("B3", "Contains emoji"))
    placeholders = find_phrases(text, rd.PLACEHOLDER_PHRASES)
    if placeholders:
        found.append(("B4", f"Placeholder text: {', '.join(placeholders)}"))
    if ASIN_RE.search(text):
        found.append(("B5", "Contains ASIN"))
    claims = find_phrases(text, rd.PROHIBITED_CLAIMS)
    if claims:
        found.append(("B6", f"Prohibited claims: {', '.join(claims)}"))
    guarantees = find_phrases(text, rd.GUARANTEE_PHRASES)
    if guarantees:
        found.append(("B7", f"Guarantee claims: {', '.join(guarantees)}"))
    if URL_RE.search(text) or EMAIL_RE.search(text) or has_phone(text):
        found.append(("B8", "Contains external information such as URLs, emails or phone numbers"))
    abbreviations = [p for p in rd.ABBREVIATION_PATTERNS if re.search(p, text, re.IGNORECASE)]
    if abbreviations:
        found.append(("B11", "Banned abbreviations (qty, pkg, w/, approx.)"))
    return found


def _check_one_bullet(index: int, bullet: str) -> List[Issue]:
    """箇条書き 1 件を検証する。"""
    field = f"bullets[{index}]"
    stripped = bullet.strip()
    if not stripped:
        return [Issue("B4", ERROR, field, "Bullet is empty")]
    issues = [Issue(rule, ERROR, field, message) for rule, message in _prohibited_content(stripped)]
    if is_all_caps(stripped):
        issues.append(Issue("B10", ERROR, field, "Bullet is all uppercase"))
    if not stripped[0].isupper():
        issues.append(Issue("B12", WARNING, field, "Start with an uppercase letter"))
    if stripped.endswith(TRAILING_PUNCTUATION):
        issues.append(Issue("B13", WARNING, field, "Do not end with punctuation"))
    if ":" not in stripped:
        issues.append(Issue("B14", WARNING, field, "Use a 'Heading: Description' structure"))
    if SMALL_DIGIT_RE.search(stripped):
        issues.append(Issue("B15", WARNING, field, "Spell out numbers 1–9 (except measurements and model numbers)"))
    if len(stripped) > rd.BULLET_SOFT_MAX_CHARS:
        issues.append(Issue(
            "B16", WARNING, field, f"Bullet is {len(stripped)} characters, common limit is {rd.BULLET_SOFT_MAX_CHARS}"))
    return issues


def _similar_bullets(bullets: List[str]) -> List[Issue]:
    """内容が重複している箇条書きの組を検出する（B9）。"""
    issues = []
    word_sets = [set(words(bullet)) - rd.STOP_WORDS for bullet in bullets]
    for (i, first), (j, second) in combinations(enumerate(word_sets, start=1), 2):
        if first and second and len(first & second) / len(first | second) >= rd.BULLET_SIMILARITY_THRESHOLD:
            issues.append(Issue("B9", WARNING, f"bullets[{i}]", f"Content is highly similar to bullets[{j}]"))
    return issues


def check_bullets(bullets: List[str]) -> List[Issue]:
    """箇条書きを検証する（B1〜B16）。"""
    issues = []
    if len(bullets) < rd.BULLET_MIN_COUNT:
        issues.append(Issue("B1", ERROR, "bullets", f"Only {len(bullets)} bullets, at least {rd.BULLET_MIN_COUNT} required"))
    for index, bullet in enumerate(bullets, start=1):
        issues.extend(_check_one_bullet(index, bullet))
    issues.extend(_similar_bullets(bullets))
    return issues


def check_description(description: str) -> List[Issue]:
    """商品説明を検証する（D1）。箇条書きと同じ禁止内容を適用する。"""
    return [
        Issue("D1", ERROR, "description", f"[{rule}] {message}")
        for rule, message in _prohibited_content(description)
    ]


def _duplicate_terms(term_words: List[str]) -> List[str]:
    """重複語と、単数形・複数形の両方が含まれる語を返す。"""
    counts = Counter(term_words)
    duplicates = {word for word, count in counts.items() if count > 1}
    unique = set(term_words)
    plurals = {word for word in unique if word.endswith("s") and word[:-1] in unique}
    return sorted(duplicates | plurals)


def check_search_terms(
    terms: str, brand: Optional[str] = None, title: str = "",
    *, bullets: Optional[List[str]] = None,
) -> List[Issue]:
    """バックエンド検索キーワードを検証する（S1〜S9）。"""
    field = "search_terms"
    issues = []
    size = len(terms.encode("utf-8"))
    if size > rd.SEARCH_TERMS_MAX_BYTES:
        issues.append(Issue("S1", ERROR, field, f"Search terms are {size} bytes, limit is {rd.SEARCH_TERMS_MAX_BYTES}"))
    if ASIN_RE.search(terms.upper()):
        issues.append(Issue("S2", ERROR, field, "Contains ASIN"))
    if brand and brand.lower() != GENERIC_BRAND and contains_phrase(terms, brand):
        issues.append(Issue("S3", ERROR, field, f"Brand name: {brand}"))
    if terms != terms.lower():
        issues.append(Issue("S4", WARNING, field, "Use lowercase only"))
    if SEARCH_PUNCTUATION_RE.search(terms):
        issues.append(Issue("S5", WARNING, field, "Use spaces instead of punctuation"))
    term_words = words(terms)
    stop_words = sorted(set(term_words) & rd.STOP_WORDS)
    if stop_words:
        issues.append(Issue("S6", WARNING, field, f"Stop words: {', '.join(stop_words)}"))
    subjective = find_phrases(terms, rd.SEARCH_SUBJECTIVE_PHRASES)
    if subjective:
        issues.append(Issue("S7", WARNING, field, f"Subjective or temporary words: {', '.join(subjective)}"))
    duplicates = _duplicate_terms(term_words)
    if duplicates:
        issues.append(Issue("S8", WARNING, field, f"Repeated words or singular/plural pairs: {', '.join(duplicates)}"))
    search_words = set(term_words) - rd.STOP_WORDS
    title_overlap = sorted(search_words & set(words(title)))
    bullet_words = {word for bullet in (bullets or []) for word in words(bullet)}
    bullet_overlap = sorted(search_words & bullet_words)
    overlap_messages = []
    if title_overlap:
        overlap_messages.append(f"Search terms repeat title words: {', '.join(title_overlap)}")
    if bullet_overlap:
        overlap_messages.append(f"Search terms repeat bullet words: {', '.join(bullet_overlap)}")
    if overlap_messages:
        issues.append(Issue("S9", WARNING, field, "; ".join(overlap_messages)))
    return issues


def _require_fields(listing: Any) -> None:
    """必須フィールドと型を確認し、不正なら ListingFormatError を送出する。"""
    if not isinstance(listing, dict):
        raise ListingFormatError("Listing must be a JSON object")
    missing = [name for name in TEXT_FIELDS + ("bullets",) if name not in listing]
    if missing:
        raise ListingFormatError(f"Missing fields: {', '.join(missing)}")
    not_text = [name for name in TEXT_FIELDS if not isinstance(listing[name], str)]
    if not_text:
        raise ListingFormatError(f"Fields must be strings: {', '.join(not_text)}")
    bullets = listing["bullets"]
    if not isinstance(bullets, list) or not all(isinstance(bullet, str) for bullet in bullets):
        raise ListingFormatError("bullets must be an array of strings")


def validate(listing: Any, brief: Optional[Dict[str, Any]] = None) -> List[Issue]:
    """リスティング全体を検証し、指摘のリストを返す。"""
    _require_fields(listing)
    brand = (brief or {}).get("brand")
    issues = []
    issues.extend(check_title(listing["title"]))
    issues.extend(check_highlights(listing["highlights"]))
    issues.extend(check_bullets(listing["bullets"]))
    issues.extend(check_description(listing["description"]))
    issues.extend(check_search_terms(
        listing["search_terms"], brand, listing["title"], bullets=listing["bullets"],
    ))
    return issues


def has_errors(issues: List[Issue]) -> bool:
    """error レベルの指摘が 1 件でもあれば True を返す。"""
    return any(issue.level == ERROR for issue in issues)


def issues_to_dict(issues: List[Issue]) -> Dict[str, Any]:
    """指摘を JSON 出力用の辞書に変換する。"""
    errors = sum(1 for issue in issues if issue.level == ERROR)
    return {
        "errors": errors,
        "warnings": len(issues) - errors,
        "issues": [asdict(issue) for issue in issues],
    }


def format_report(issues: List[Issue]) -> str:
    """指摘を人が読みやすいテキストに整形する。"""
    if not issues:
        return "OK: no issues found"
    ordered = sorted(issues, key=lambda issue: (issue.level != ERROR, issue.field, issue.rule))
    lines = [f"[{issue.level.upper()}] {issue.rule} {issue.field}: {issue.message}" for issue in ordered]
    summary = issues_to_dict(issues)
    lines.append(f"{summary['errors']} errors, {summary['warnings']} warnings")
    return "\n".join(lines)


def load_json(path: Any) -> Any:
    """JSON ファイルを読み込む。構文エラーは ListingFormatError に変換する。"""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ListingFormatError(f"{path} is not valid JSON: {exc}") from exc


def main(argv: Optional[List[str]] = None) -> int:
    """コマンドラインのエントリポイント。終了コードを返す。"""
    parser = argparse.ArgumentParser(description="Validate listings against Amazon US rules")
    parser.add_argument("listing", help="Path to the listing JSON file")
    parser.add_argument("--brief", help="Path to the product brief JSON file (for brand checks)")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output JSON")
    args = parser.parse_args(argv)
    try:
        listing = load_json(args.listing)
        brief = load_json(args.brief) if args.brief else None
        issues = validate(listing, brief)
    except (ListingFormatError, OSError) as exc:
        print(f"Input format error: {exc}", file=sys.stderr)
        return EXIT_FORMAT_ERROR
    if args.as_json:
        print(json.dumps(issues_to_dict(issues), ensure_ascii=False, indent=2))
    else:
        print(format_report(issues))
    return EXIT_HAS_ERRORS if has_errors(issues) else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
