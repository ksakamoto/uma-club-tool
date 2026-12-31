"""申込倍率の推計計算。

外挿の方法は「2026出資馬検討Excel」の「票読み第1回/第2回」シートに準拠する。
倍率はクラブの抽選順に沿った段階計算で求めるため、シートの倍率とは一致しない
（シートは最優先の抽選に母馬優先（一般）の落選分を含め、
一般の抽選から母馬優先の当選分を除いていない）。

【推計の考え方】
前年の同回公表時点での申込数と最終申込数の比率（prev_year_ratio）を使い、
現在の公表値から最終的な申込数を外挿する。
さらに毎年の会員増加率（member_growth_rate）で補正する。

【倍率の考え方（キャロットクラブ 400口/馬 の場合）】
1. 母馬優先枠 priority_quota (最大200口):
   母馬優先+最優先 が先に当選し、残りを 母馬優先（一般） に割り当てる
2. 残りの口数: 母馬優先+最優先 の落選分 + 最優先 で抽選（最優先倍率）
3. さらに残った口数: 母馬優先（一般） の落選分 + 一般 で抽選（一般倍率）
母馬優先枠が埋まらない場合、余りは 2 以降に回る。

【入力する票の区分】
母馬優先+最優先 / 母馬優先（一般） / 最優先 は互いに重複しない別々の票。
母馬優先非対象馬には母馬優先の票がないため、最優先だけに値を入れ、他の2つは 0 にする
（Excelでも非対象馬の行は母馬優先の2列が空欄）。
"""
from __future__ import annotations
import math


def _allocate_mother_quota(priority: int, mother: int, quota: int) -> tuple[int, int]:
    """母馬優先枠の当選数を (母馬優先+最優先, 母馬優先（一般）) で返す。

    母馬優先+最優先 を先に当選させる。枠内の優先順位を変える場合はここだけを直す。
    """
    won_priority = min(priority, quota)
    won_mother = min(mother, quota - won_priority)
    return won_priority, won_mother


def calc_odds(
    total: int,
    priority_tickets: int,
    mother_general: int,
    top_priority: int,
    prev_year_ratio: float,
    member_growth_rate: float = 0.01,
    priority_quota: int = 200,
    total_quota: int = 400,
) -> dict:
    """申込倍率を推計する。

    Parameters
    ----------
    total:
        発表された総申込数
    priority_tickets:
        発表された母馬優先＋最優先票数（母馬優先と最優先を両方使った票）。母馬優先非対象馬は 0
    mother_general:
        発表された母馬優先（一般）数。母馬優先非対象馬は 0
    top_priority:
        発表された最優先数（母馬優先を使わない最優先票。priority_tickets とは重複しない）
    prev_year_ratio:
        前年比申込状況。前年の同回公表時点申込数 / 前年最終申込数。
        例: 第1回公表が前年最終の14.8%のタイミングなら 0.148
    member_growth_rate:
        会員増加率（デフォルト 0.01 = 1%）
    priority_quota:
        優先枠口数（キャロット: 200口）
    total_quota:
        総募集口数（キャロット: 400口）

    Returns
    -------
    dict:
        est_total         推計最終総申込数
        est_priority      推計最終 母馬優先+最優先票数
        est_mother        推計最終 母馬優先（一般）数
        est_top           推計最終 最優先数
        est_general       推計最終 一般数（総申込から上の3区分を除いた残り）
        lottery_top       最優先抽選対象（母馬優先+最優先の落選分 + 最優先）
        odds_top          最優先倍率（1.0未満 = 全員当確）
        lottery_general   一般抽選対象数（最優先で枠が埋まるなら None = 一般枠なし）
        odds_general      一般倍率（lottery_general が None なら None）
    """
    if prev_year_ratio <= 0:
        raise ValueError(f"prev_year_ratio must be > 0, got {prev_year_ratio}")

    # --- 推計値（発表値 → 最終推計） ---
    # 総申込・最優先は会員増加率で補正。母馬優先は頭数依存で増えないため補正なし。
    est_total    = math.ceil((total / prev_year_ratio) * (1 + member_growth_rate))
    est_priority = math.ceil(priority_tickets / prev_year_ratio)
    est_mother   = math.ceil(mother_general / prev_year_ratio)
    est_top      = math.ceil((top_priority / prev_year_ratio) * (1 + member_growth_rate))

    # 会員増加率の補正差や端数で負になりうるため 0 で下限を切る
    est_general  = max(est_total - est_priority - est_mother - est_top, 0)

    # --- 1. 母馬優先枠 ---
    won_priority, won_mother = _allocate_mother_quota(
        est_priority, est_mother, priority_quota
    )

    # --- 2. 最優先 ---
    top_slots = total_quota - won_priority - won_mother
    lottery_top = (est_priority - won_priority) + est_top
    odds_top = lottery_top / max(top_slots, 1)

    # --- 3. 一般 ---
    # 最優先で枠が埋まるなら一般枠は実質なし
    general_slots = top_slots - lottery_top
    if general_slots > 0:
        lottery_general = (est_mother - won_mother) + est_general
        odds_general = lottery_general / general_slots
    else:
        lottery_general = None
        odds_general = None

    return {
        "est_total":       est_total,
        "est_priority":    est_priority,
        "est_mother":      est_mother,
        "est_top":         est_top,
        "est_general":     est_general,
        "lottery_top":     lottery_top,
        "odds_top":        odds_top,
        "lottery_general": lottery_general,
        "odds_general":    odds_general,
    }


def format_odds(odds: float | None, *, show_kakujitsu: bool = True) -> str:
    """倍率を表示用文字列に変換。"""
    if odds is None:
        return "-"
    if show_kakujitsu and odds < 1.0:
        return "当確"
    return f"{odds:.1f}倍"
