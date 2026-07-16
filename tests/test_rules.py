from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ashare_review.rules import build_ladder, sentiment_and_cycle, sector_strength


def stock(name, board, theme):
    return {
        "name": name,
        "code": name,
        "board_count": board,
        "theme": theme,
        "industry": theme,
        "first_time": "09:35:00",
        "seal_amount": 100_000_000,
        "open_count": 0,
    }


def test_ladder_order():
    rows = [stock("A", 2, "医药"), stock("B", 5, "医药"), stock("C", 1, "影视")]
    ladder = build_ladder(rows)
    assert [x["height"] for x in ladder] == [5, 2, 1]


def test_sector_strength_prefers_height_and_breadth():
    rows = [stock("A", 5, "医药"), stock("B", 2, "医药"), stock("C", 1, "影视")]
    sectors = sector_strength(rows, [])
    assert sectors[0]["name"] == "医药"


def test_cycle_has_score():
    pools = {
        "limit_up": [stock("A", 3, "医药")] * 40,
        "limit_down": [stock("D", 1, "化工")] * 10,
        "broken": [stock("B", 1, "其他")] * 10,
    }
    cycle = sentiment_and_cycle({"up": 3500, "down": 1800}, pools, [])
    assert 0 <= cycle["score"] <= 100
    assert cycle["max_board"] == 3
