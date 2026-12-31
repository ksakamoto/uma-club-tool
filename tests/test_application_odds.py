"""申込倍率の推計（calc_odds）のテスト。DB・Excel は不要。

期待値はクラブの抽選順（母馬優先枠 → 最優先 → 一般）に沿って手計算したもの。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.core.application_odds import calc_odds

_SKILL = (
    Path(__file__).parent.parent
    / ".agents/skills/import-application-status/SKILL.md"
)


def test_target_horse_priority_top_alone_exceeds_quota():
    """対象馬・母馬優先+最優先だけで枠超過: その落選分 + 最優先 が残り200口を争う。"""
    o = calc_odds(258, 97, 6, 57, prev_year_ratio=0.166)
    assert (o["est_priority"], o["est_mother"], o["est_top"]) == (585, 37, 347)
    assert o["lottery_top"] == (585 - 200) + 347
    assert o["odds_top"] == pytest.approx(732 / 200)
    assert o["lottery_general"] is None
    assert o["odds_general"] is None


def test_target_horse_mother_general_losers_go_to_general():
    """対象馬・母馬優先（一般）で枠超過: 落選分は最優先ではなく一般の抽選に回る。"""
    o = calc_odds(500, 80, 40, 50, prev_year_ratio=0.5)
    assert (o["est_priority"], o["est_mother"], o["est_top"]) == (160, 80, 101)
    assert o["odds_top"] == pytest.approx(101 / 200)
    # 落選 40 + 一般 669 が、最優先の後に残る 99口を争う
    assert o["lottery_general"] == 40 + (1010 - 160 - 80 - 101)
    assert o["odds_general"] == pytest.approx(709 / 99)


def test_target_horse_within_priority_quota():
    """対象馬・枠超過なし: 余った母馬優先枠も最優先・一般に回る。"""
    o = calc_odds(500, 30, 20, 50, prev_year_ratio=0.5)
    assert o["odds_top"] == pytest.approx(101 / (400 - 60 - 40))
    assert o["odds_general"] == pytest.approx((1010 - 60 - 40 - 101) / (400 - 60 - 40 - 101))


def test_general_is_none_when_top_exactly_fills_slots():
    """最優先でちょうど枠が埋まるなら一般倍率は出ない。"""
    o = calc_odds(1000, 0, 0, 400, prev_year_ratio=1.0, member_growth_rate=0.0)
    assert o["odds_top"] == 1.0
    assert o["odds_general"] is None


def test_non_target_horse_top_over_quota():
    """非対象馬: 母馬優先の票がないので、最優先だけで400口を争う。"""
    o = calc_odds(209, 0, 0, 93, prev_year_ratio=0.166)
    assert o["lottery_top"] == 566
    assert o["odds_top"] == pytest.approx(566 / 400)
    assert o["odds_general"] is None


def test_non_target_horse_top_all_win():
    """非対象馬で最優先が400口に収まる場合は一般倍率が出る。"""
    o = calc_odds(500, 0, 0, 50, prev_year_ratio=0.5)
    assert o["odds_top"] == pytest.approx(101 / 400)
    assert o["odds_general"] == pytest.approx((1010 - 101) / (400 - 101))


def test_skill_example_does_not_double_count_non_target_horse():
    """インポート手順の非対象馬の例が、最優先票を二重に数えない入力になっている。"""
    blocks = re.findall(r"```json\n(.*?)```", _SKILL.read_text(encoding="utf-8"), re.S)
    rows = {r["horse_name"]: r for r in map(json.loads, blocks)}
    row = rows["ジェイウォークの25"]
    o = calc_odds(
        row["total_applications"],
        row["priority_tickets"],
        row["mother_general_count"],
        row["top_priority_count"],
        prev_year_ratio=0.166,
    )
    assert o["odds_top"] == pytest.approx(566 / 400)
