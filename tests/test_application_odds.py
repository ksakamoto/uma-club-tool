"""申込倍率の推計（calc_odds）のテスト。DB・Excel は不要。

期待値は「票読み」シートの数式を手計算したもの。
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


def test_target_horse_over_priority_quota():
    """対象馬・優先枠超過: 母馬優先の落選分 + 最優先 が残り200口を争う。"""
    o = calc_odds(258, 97, 6, 57, prev_year_ratio=0.166)
    assert (o["est_priority"], o["est_mother"], o["est_top"]) == (585, 37, 347)
    assert o["lottery_top"] == (585 + 37 - 200) + 347
    assert o["odds_top"] == pytest.approx(769 / 200)
    assert o["lottery_general"] is None
    assert o["odds_general"] is None


def test_target_horse_over_priority_quota_but_top_all_win():
    """対象馬・優先枠超過でも、最優先が枠内に収まれば一般倍率が出る。"""
    o = calc_odds(500, 80, 40, 50, prev_year_ratio=0.5)
    assert o["lottery_top"] == (160 + 80 - 200) + 101
    assert o["odds_top"] == pytest.approx(141 / 200)
    assert o["odds_general"] == pytest.approx((1010 - 141) / (400 - 141))


def test_target_horse_within_priority_quota():
    """対象馬・優先枠超過なし: 余った優先枠も最優先が使える。"""
    o = calc_odds(500, 30, 20, 50, prev_year_ratio=0.5)
    assert o["lottery_top"] == 101
    assert o["odds_top"] == pytest.approx(101 / (400 - 60 - 40))
    assert o["odds_general"] == pytest.approx((1010 - 101) / (400 - 101))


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
