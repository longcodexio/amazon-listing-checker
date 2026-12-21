"""テスト共通のフィクスチャ。scripts/ をインポートパスに追加する。"""
import copy
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

_VALID_LISTING = {
    "sku": "MUG-001",
    "title": "Acme Ceramic Coffee Mug, 12 oz, Black, 2-Pack",
    "highlights": "Dishwasher safe, lead-free glaze, comfortable C-shaped handle",
    "bullets": [
        "Generous capacity: Holds twelve ounces of coffee or tea for long work sessions",
        "Easy cleaning: Dishwasher safe glaze wipes clean without staining",
        "Comfortable grip: Wide handle fits four fingers for a steady hold",
        "Durable ceramic: Thick walls keep drinks warm and resist chipping",
        "Gift ready: Arrives in a sturdy box that protects both mugs in transit",
    ],
    "description": (
        "This set of two ceramic mugs suits home offices and kitchens. "
        "Each mug holds 12 oz and is dishwasher safe."
    ),
    "search_terms": "cup stoneware drinkware coworker present",
    "open_questions": ["Is the mug microwave safe?"],
}

_VALID_BRIEF = {
    "sku": "MUG-001",
    "brand": "Acme",
    "product_type": "Coffee Mug",
    "facts": [{"text": "Capacity 12 oz", "source": "input/spec.txt"}],
    "open_questions": ["Is the mug microwave safe?"],
}


def valid_listing(**overrides):
    """規則に完全準拠したリスティングのコピーを返す。"""
    listing = copy.deepcopy(_VALID_LISTING)
    listing.update(overrides)
    return listing


def valid_brief(**overrides):
    """リスティングに対応する商品ブリーフのコピーを返す。"""
    brief = copy.deepcopy(_VALID_BRIEF)
    brief.update(overrides)
    return brief
