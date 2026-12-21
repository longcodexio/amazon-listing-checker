"""Amazon US 商品リスティングの検証ルールデータ。

Seller Central 公式ページ（2026-12-21 確認）に基づく。
ルール変更時はこのファイルだけを更新し、rules/amazon-us.md の確認日も更新する。
"""

# 文字数・件数の上限
TITLE_MAX_CHARS = 75
TITLE_MAX_WORD_REPEAT = 2
HIGHLIGHTS_MAX_CHARS = 125
HIGHLIGHT_PHRASE_MAX_WORDS = 8
BULLET_MIN_COUNT = 3
BULLET_MAX_COUNT = 5
# 公式は「商品タイプにより異なる」とのみ記載。255 は第三方資料の一般値
BULLET_SOFT_MAX_CHARS = 255
BULLET_SIMILARITY_THRESHOLD = 0.6
SEARCH_TERMS_MAX_BYTES = 250

# 商品名で使用禁止の特殊文字（T2）
TITLE_FORBIDDEN_CHARS = frozenset("!$?_{}^¬¦")
# 言語に使われない ASCII 文字（T9）
NON_LANGUAGE_CHARS = frozenset("ÆŠŒŸŽæšœÿž")
# 箇条書きで使用禁止の特殊文字（B2）
BULLET_FORBIDDEN_CHARS = frozenset("™®€…†‡¢£¥©±~")

# 冠詞・前置詞・接続詞（T3 の重複判定から除外、S6 で検出）
STOP_WORDS = frozenset({
    "a", "an", "the",
    "and", "or", "but", "nor", "for", "so", "yet",
    "in", "on", "at", "to", "of", "with", "by", "from", "over", "under",
    "into", "onto", "as", "per", "up", "off", "out",
})

# 販促のための表現（T4）
PROMOTIONAL_PHRASES = (
    "free shipping", "guaranteed", "money back", "on sale", "limited time",
    "buy now", "best deal", "discount",
)
# 主観的な表現（T6）
SUBJECTIVE_PHRASES = (
    "best seller", "bestseller", "hot item", "top rated", "#1", "number one",
    "cheapest", "best",
)
# 商品名ではアラビア数字を使う（T8）
NUMBER_WORDS = (
    "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "twenty", "thirty", "forty", "fifty", "hundred",
)
# プレースホルダー（B4）
PLACEHOLDER_PHRASES = (
    "n/a", "na", "not applicable", "tbd", "tba", "to be determined", "copy pending",
)
# 禁止されている主張（B6）
PROHIBITED_CLAIMS = (
    "eco-friendly", "eco friendly", "environmentally friendly", "environment friendly",
    "antimicrobial", "anti-microbial", "antibacterial", "anti-bacterial",
    "bamboo", "soy",
)
# 保証に関する表現（B7）
GUARANTEE_PHRASES = (
    "full refund", "money back", "money-back", "refund if not satisfied",
    "unconditional guarantee", "lifetime guarantee", "satisfaction guaranteed",
)
# 禁止されている略語（B11）。正規表現
ABBREVIATION_PATTERNS = (r"\bqty\b", r"\bpkg\b", r"\bw/", r"\bapprox\.")
# 検索キーワードの主観・一時的表現（S7）
SEARCH_SUBJECTIVE_PHRASES = ("best", "cheapest", "new", "on sale", "sale", "latest", "top")
# 数字 1〜9 の後に続く場合は測定値とみなす単位（B15 の例外）
MEASUREMENT_UNITS = (
    "in", "inch", "inches", "cm", "mm", "m", "ft", "oz", "lb", "lbs", "kg", "g",
    "ml", "l", "qt", "gal", "v", "w", "mah", "gb", "tb", "hz",
)
