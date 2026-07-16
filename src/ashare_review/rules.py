\
from __future__ import annotations

import math
import re
from collections import defaultdict
from typing import Any

from .utils import clean_text, hhmmss, integer, number


def _board_count(text: str, default: int = 1) -> int:
    text = clean_text(text)
    patterns = [
        r"(\d+)天(\d+)板",
        r"(\d+)连板",
        r"(\d+)板",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            nums = [int(x) for x in match.groups() if x]
            return nums[-1]
    return default


def _primary_theme(reason: str, industry: str) -> str:
    reason = clean_text(reason)
    industry = clean_text(industry)
    if reason:
        for token in re.split(r"[+、，,/|；;]", reason):
            token = token.strip("“”\"' ")
            if 2 <= len(token) <= 14 and token not in {"公告", "其他", "业绩"}:
                return token
    return industry or "其他"


def normalize_tushare(rows: list[dict[str, Any]], pool_type: str) -> list[dict[str, Any]]:
    normalized = []
    for row in rows:
        status = clean_text(row.get("status"))
        tag = clean_text(row.get("tag"))
        reason = clean_text(row.get("lu_desc"))
        normalized.append(
            {
                "code": clean_text(row.get("ts_code")).split(".")[0],
                "name": clean_text(row.get("name")),
                "price": number(row.get("price")),
                "pct": number(row.get("pct_chg")),
                "pool_type": pool_type,
                "board_count": _board_count(tag or status, 1),
                "tag": tag,
                "status": status,
                "reason": reason,
                "industry": "",
                "theme": _primary_theme(reason, ""),
                "first_time": hhmmss(row.get("first_lu_time") or row.get("first_ld_time")),
                "last_time": hhmmss(row.get("last_lu_time") or row.get("last_ld_time")),
                "open_count": integer(row.get("open_num")),
                "seal_amount": number(row.get("limit_amount") or row.get("limit_order")),
                "max_seal_amount": number(row.get("lu_limit_order")),
                "turnover_rate": number(row.get("turnover_rate")),
                "free_float": number(row.get("free_float")),
                "amount": number(row.get("turnover")),
                "market_type": clean_text(row.get("market_type")),
                "one_word": "一字" in status,
                "source": "Tushare/同花顺",
            }
        )
    return normalized


def normalize_eastmoney(rows: list[dict[str, Any]], pool_type: str) -> list[dict[str, Any]]:
    normalized = []
    for row in rows:
        stats = row.get("zttj") or {}
        board_count = integer(row.get("lbc"), integer(stats.get("ct"), 1))
        industry = clean_text(row.get("hybk"))
        first = hhmmss(row.get("fbt"))
        last = hhmmss(row.get("lbt"))
        normalized.append(
            {
                "code": clean_text(row.get("c")),
                "name": clean_text(row.get("n")),
                "price": number(row.get("p")) / 1000 if number(row.get("p")) > 1000 else number(row.get("p")),
                "pct": number(row.get("zdp")),
                "pool_type": pool_type,
                "board_count": max(1, board_count),
                "tag": f"{integer(stats.get('days'), 1)}天{integer(stats.get('ct'), board_count)}板",
                "status": "换手/一字待核验",
                "reason": "",
                "industry": industry,
                "theme": _primary_theme("", industry),
                "first_time": first,
                "last_time": last,
                "open_count": integer(row.get("zbc")),
                "seal_amount": number(row.get("fund")),
                "max_seal_amount": 0,
                "turnover_rate": number(row.get("hs")),
                "free_float": number(row.get("ltsz")),
                "amount": number(row.get("amount")),
                "market_type": "",
                "one_word": bool(first and last and first == last and integer(row.get("zbc")) == 0),
                "source": "东方财富",
            }
        )
    return normalized


def merge_pools(
    tushare_pools: dict[str, list[dict[str, Any]]] | None,
    eastmoney_pools: dict[str, list[dict[str, Any]]] | None,
) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    tushare_pools = tushare_pools or {}
    eastmoney_pools = eastmoney_pools or {}
    for key in ("limit_up", "consecutive", "broken", "limit_down"):
        if tushare_pools.get(key):
            result[key] = normalize_tushare(tushare_pools[key], key)
        elif eastmoney_pools.get(key):
            result[key] = normalize_eastmoney(eastmoney_pools[key], key)
        else:
            result[key] = []
    if not result["consecutive"]:
        result["consecutive"] = [x for x in result["limit_up"] if x["board_count"] >= 2]
    return result


def market_summary(spot: list[dict[str, Any]]) -> dict[str, Any]:
    valid = [x for x in spot if isinstance(x.get("f3"), (int, float)) or str(x.get("f3", "")).replace(".", "", 1).replace("-", "", 1).isdigit()]
    up = sum(1 for x in valid if number(x.get("f3")) > 0)
    flat = sum(1 for x in valid if number(x.get("f3")) == 0)
    down = sum(1 for x in valid if number(x.get("f3")) < 0)
    turnover = sum(number(x.get("f6")) for x in valid) / 1e8
    avg_pct = sum(number(x.get("f3")) for x in valid) / len(valid) if valid else 0
    return {
        "up": up,
        "flat": flat,
        "down": down,
        "total": len(valid),
        "turnover": round(turnover, 2),
        "average_pct": round(avg_pct, 3),
    }


def build_ladder(limit_up: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for stock in limit_up:
        groups[max(1, integer(stock.get("board_count"), 1))].append(stock)
    ladder = []
    for height in sorted(groups, reverse=True):
        stocks = sorted(
            groups[height],
            key=lambda x: (x.get("one_word", False), number(x.get("seal_amount"))),
            reverse=True,
        )
        ladder.append(
            {
                "height": height,
                "label": "首板" if height == 1 else f"{height}连板",
                "count": len(stocks),
                "stocks": stocks,
            }
        )
    return ladder


def sector_strength(limit_up: list[dict[str, Any]], sector_quotes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    quote_map = {clean_text(x.get("name")): x for x in sector_quotes}
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for stock in limit_up:
        groups[stock.get("theme") or stock.get("industry") or "其他"].append(stock)
    sectors = []
    for theme, stocks in groups.items():
        count = len(stocks)
        consecutive = sum(1 for x in stocks if integer(x.get("board_count")) >= 2)
        max_board = max(integer(x.get("board_count"), 1) for x in stocks)
        seal_total = sum(number(x.get("seal_amount")) for x in stocks)
        early = sum(1 for x in stocks if x.get("first_time") and x["first_time"] <= "10:00:00")
        quote = quote_map.get(theme, {})
        quote_pct = number(quote.get("pct"))
        score = (
            min(30, count * 6)
            + min(25, consecutive * 9)
            + min(20, max_board * 4)
            + min(10, early * 2)
            + min(10, max(0, quote_pct) * 2)
            + min(5, math.log10(max(seal_total, 1)) / 3)
        )
        sectors.append(
            {
                "name": theme,
                "score": round(min(score, 100), 1),
                "limit_up_count": count,
                "consecutive_count": consecutive,
                "max_board": max_board,
                "seal_amount": seal_total,
                "pct": quote_pct,
                "representatives": [
                    x["name"] for x in sorted(stocks, key=lambda y: integer(y.get("board_count")), reverse=True)[:6]
                ],
            }
        )
    return sorted(sectors, key=lambda x: (x["score"], x["max_board"], x["limit_up_count"]), reverse=True)


def leader_candidates(limit_up: list[dict[str, Any]], sectors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    sector_map = {x["name"]: x for x in sectors}
    max_board = max([integer(x.get("board_count"), 1) for x in limit_up] or [1])
    candidates = []
    for stock in limit_up:
        board = integer(stock.get("board_count"), 1)
        sector = sector_map.get(stock.get("theme"), {})
        height_score = min(34, board / max(max_board, 1) * 34)
        sector_score = min(24, number(sector.get("score")) * 0.24)
        identity = 12 if board == max_board else 6 if board >= 2 else 1
        time_score = 8 if stock.get("first_time") and stock["first_time"] <= "09:45:00" else 5
        seal_score = min(12, max(0, math.log10(max(number(stock.get("seal_amount")), 1)) - 5) * 3)
        open_penalty = min(12, integer(stock.get("open_count")) * 2)
        isolated_penalty = 10 if number(sector.get("limit_up_count"), 1) <= 1 and board >= 3 else 0
        one_word_penalty = 5 if stock.get("one_word") and board >= 3 else 0
        score = max(0, min(100, height_score + sector_score + identity + time_score + seal_score - open_penalty - isolated_penalty - one_word_penalty))
        if board == max_board and board >= 2:
            role = "空间龙候选"
        elif board >= 2 and number(sector.get("score")) >= 45:
            role = "板块龙/前排"
        elif number(stock.get("amount")) >= 2e9:
            role = "容量中军候选"
        else:
            role = "首板先锋/补涨候选"
        risks = []
        if stock.get("one_word"):
            risks.append("一字加速")
        if integer(stock.get("open_count")) >= 3:
            risks.append("开板次数多")
        if isolated_penalty:
            risks.append("板块孤立")
        if board >= 5:
            risks.append("高位波动")
        candidates.append(
            {
                **stock,
                "role": role,
                "leader_score": round(score, 1),
                "risk": "、".join(risks) or "常规接力风险",
            }
        )
    return sorted(candidates, key=lambda x: (x["leader_score"], x["board_count"]), reverse=True)[:20]


def sentiment_and_cycle(
    market: dict[str, Any],
    pools: dict[str, list[dict[str, Any]]],
    previous_reports: list[dict[str, Any]],
) -> dict[str, Any]:
    up = number(market.get("up"))
    down = number(market.get("down"))
    breadth = up / max(1, up + down)
    limit_up = len(pools.get("limit_up", []))
    limit_down = len(pools.get("limit_down", []))
    broken = len(pools.get("broken", []))
    consecutive = len([x for x in pools.get("limit_up", []) if integer(x.get("board_count")) >= 2])
    max_board = max([integer(x.get("board_count"), 1) for x in pools.get("limit_up", [])] or [0])
    seal_rate = limit_up / max(1, limit_up + broken) * 100
    prev = previous_reports[-1] if previous_reports else {}
    prev_consecutive = number((prev.get("pools") or {}).get("consecutive_count"))
    promotion = consecutive / max(1, prev_consecutive) * 100 if prev_consecutive else 0

    score = (
        breadth * 32
        + min(1, seal_rate / 80) * 24
        + min(1, promotion / 45) * 18
        + min(1, max_board / 7) * 14
        + max(0, 1 - min(1, limit_down / 100)) * 12
    )
    score = round(max(0, min(100, score)), 1)

    prev_score = number((prev.get("cycle") or {}).get("score"), score)
    delta = score - prev_score
    if score < 25:
        stage = "退潮/冰点"
    elif score < 40:
        stage = "弱修复或二次分歧" if delta >= 0 else "退潮延续"
    elif score < 58:
        stage = "震荡轮动/弱分歧"
    elif score < 72:
        stage = "启动或发酵"
    else:
        stage = "强势发酵/高潮"

    if delta >= 10 and score < 55:
        transition = "冰点修复"
    elif delta <= -10 and prev_score >= 55:
        transition = "高潮后强分歧"
    elif delta <= -8:
        transition = "分歧加剧"
    elif delta >= 8:
        transition = "情绪加强"
    else:
        transition = "状态延续"

    return {
        "score": score,
        "stage": stage,
        "transition": transition,
        "seal_rate": round(seal_rate, 2),
        "promotion_rate": round(promotion, 2),
        "max_board": max_board,
        "evidence": [
            f"上涨{integer(up)}家、下跌{integer(down)}家，涨跌比{up/max(1,down):.2f}",
            f"涨停{limit_up}家、跌停{limit_down}家、炸板{broken}家，封板率{seal_rate:.1f}%",
            f"连板{consecutive}家、最高{max_board}板，估算晋级率{promotion:.1f}%",
            f"情绪分较上一交易日变化{delta:+.1f}分",
        ],
    }


def negative_feedback(
    limit_down: list[dict[str, Any]],
    previous_reports: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    previous_leaders = {}
    for report in previous_reports[-3:]:
        for leader in report.get("leaders", []):
            previous_leaders[leader.get("code")] = leader
    output = []
    for stock in limit_down:
        prev = previous_leaders.get(stock.get("code"))
        output.append(
            {
                "code": stock.get("code"),
                "name": stock.get("name"),
                "previous_role": prev.get("role") if prev else "",
                "previous_height": prev.get("board_count") if prev else 0,
                "reason": "前期核心跌停负反馈" if prev else "当日跌停",
                "first_time": stock.get("first_time"),
            }
        )
    return sorted(output, key=lambda x: (x["previous_height"], bool(x["previous_role"])), reverse=True)[:20]


def rule_review(
    trade_date: str,
    market: dict[str, Any],
    pools_summary: dict[str, Any],
    cycle: dict[str, Any],
    sectors: list[dict[str, Any]],
    leaders: list[dict[str, Any]],
    negatives: list[dict[str, Any]],
) -> dict[str, Any]:
    top_sectors = sectors[:3]
    top_leaders = leaders[:5]
    main_line_text = "、".join(x["name"] for x in top_sectors) or "暂无清晰主线"
    leader_text = "、".join(f'{x["name"]}（{x["role"]}）' for x in top_leaders) or "暂无高辨识度候选"
    negative_text = "、".join(x["name"] for x in negatives[:6]) or "未识别到前期核心跌停"
    seal_rate = number(cycle.get("seal_rate"))
    promotion = number(cycle.get("promotion_rate"))
    return {
        "mode": "规则引擎",
        "summary": (
            f"{trade_date}市场处于“{cycle.get('stage')}”，情绪演变为“{cycle.get('transition')}”。"
            f"封板率{seal_rate:.1f}%，连板晋级率约{promotion:.1f}%。"
            f"当前强度靠前方向为{main_line_text}。"
        ),
        "market_environment": (
            f"全市场上涨{market.get('up',0)}家、下跌{market.get('down',0)}家，"
            f"成交额约{number(market.get('turnover')):.2f}亿元。"
            "指数、市场宽度和成交额必须与短线情绪共同判断，不能只看涨停数量。"
        ),
        "sentiment_cycle": {
            "stage": cycle.get("stage"),
            "transition": cycle.get("transition"),
            "confidence": 0.72,
            "evidence": cycle.get("evidence", []),
        },
        "main_lines": [
            {
                "name": x["name"],
                "position": "主线候选" if i == 0 else "次主线/轮动候选",
                "evidence": f'涨停{x["limit_up_count"]}只、连板{x["consecutive_count"]}只、最高{x["max_board"]}板、强度分{x["score"]}',
                "sustainability": "需次日继续扩散并获得中军确认",
            }
            for i, x in enumerate(top_sectors)
        ],
        "leader_analysis": [
            {
                "name": x["name"],
                "role": x["role"],
                "logic": x.get("reason") or x.get("theme") or x.get("industry") or "题材待补",
                "strength": f'{x["board_count"]}板，龙头分{x["leader_score"]}',
                "risk": x["risk"],
                "tomorrow_condition": "竞价强度、板块跟随、分歧承接与回封质量同时满足才观察",
            }
            for x in top_leaders
        ],
        "negative_feedback": [
            {
                "name": x["name"],
                "signal": x["reason"],
                "impact": "若前期核心继续跌停或A杀，接力容错率仍偏低",
            }
            for x in negatives[:8]
        ] or [{"name": "暂无", "signal": "未识别明显前期核心跌停", "impact": "仍需观察炸板和高位股次日反馈"}],
        "tomorrow_plan": {
            "auction": f"先看最高板和{main_line_text}前排是否集体获得溢价，禁止只因单只高开就判断主线加强。",
            "open": "开盘10分钟检查高位跌停股是否打开、昨日炸板是否修复、主线是否出现批量主动进攻。",
            "participation": "优先考虑主线前排的分歧转一致、换手回封或容量核心趋势确认。",
            "avoid": f"回避连续一字加速、板块孤立高标、旧周期A杀方向。重点风险观察：{negative_text}。",
            "position": "封板率和晋级率没有同步改善前，以低仓试错和条件单思维为主。",
            "failure_conditions": [
                "最高板断板后快速跌停并带动同题材扩散下跌",
                "板块只剩单一龙头，跟风和中军全部走弱",
                "炸板率快速升高，跌停家数持续扩散",
            ],
        },
        "risk_notice": "本报告是规则化市场复盘，不构成投资建议；任何候选均需结合次日实时反馈重新判断。",
    }


def analyze(
    trade_date: str,
    market: dict[str, Any],
    pools: dict[str, list[dict[str, Any]]],
    sector_quotes: list[dict[str, Any]],
    previous_reports: list[dict[str, Any]],
) -> dict[str, Any]:
    ladder = build_ladder(pools["limit_up"])
    sectors = sector_strength(pools["limit_up"], sector_quotes)
    leaders = leader_candidates(pools["limit_up"], sectors)
    cycle = sentiment_and_cycle(market, pools, previous_reports)
    negatives = negative_feedback(pools["limit_down"], previous_reports)
    pool_summary = {
        "limit_up_count": len(pools["limit_up"]),
        "limit_down_count": len(pools["limit_down"]),
        "broken_count": len(pools["broken"]),
        "consecutive_count": len([x for x in pools["limit_up"] if integer(x.get("board_count")) >= 2]),
        "seal_rate": cycle["seal_rate"],
        "promotion_rate": cycle["promotion_rate"],
        "max_board": cycle["max_board"],
    }
    review = rule_review(trade_date, market, pool_summary, cycle, sectors, leaders, negatives)
    return {
        "pools": pool_summary,
        "ladder": ladder,
        "sectors": sectors,
        "leaders": leaders,
        "negative_feedback": negatives,
        "cycle": cycle,
        "rule_review": review,
    }
