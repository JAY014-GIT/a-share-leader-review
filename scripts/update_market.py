\
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ashare_review.ai_report import generate_ai_review
from ashare_review.config import Settings
from ashare_review.eastmoney import EastMoneyClient
from ashare_review.rules import analyze, market_summary, merge_pools
from ashare_review.storage import ReportStore
from ashare_review.tushare_provider import TushareClient


def demo_raw() -> dict[str, Any]:
    def s(code, name, board, theme, reason, score_seed=0):
        return {
            "code": code,
            "name": name,
            "price": 10 + score_seed,
            "pct": 10,
            "pool_type": "limit_up",
            "board_count": board,
            "tag": f"{board}天{board}板" if board > 1 else "首板",
            "status": "换手板",
            "reason": reason,
            "industry": theme,
            "theme": theme,
            "first_time": "09:35:00",
            "last_time": "14:20:00",
            "open_count": 1 if board < 5 else 0,
            "seal_amount": 180_000_000 + score_seed * 10_000_000,
            "max_seal_amount": 260_000_000,
            "turnover_rate": 8.8,
            "free_float": 4_000_000_000,
            "amount": 1_600_000_000,
            "market_type": "HS",
            "one_word": False,
            "source": "内置示例",
        }
    limit_up = [
        s("600664","哈药股份",5,"医药","医药商业+创新药"),
        s("603580","艾艾精工",3,"股权转让","股权转让"),
        s("000756","新华制药",2,"医药","原料药+医药"),
        s("000566","海南海药",2,"医药","医药+海南"),
        s("000504","南华生物",2,"医药","细胞治疗+医药"),
        s("000526","学大教育",1,"教育出版","教育+出版"),
        s("600977","中国电影",1,"影视院线","暑期档+影视"),
        s("000676","智度股份",2,"端侧AI","端侧AI+智能终端"),
        s("600415","小商品城",1,"商贸零售","零售+跨境支付"),
    ]
    limit_down = [
        {**s("603137","恒尚节能",1,"建筑装饰","前期高标"),"pool_type":"limit_down","pct":-10},
        {**s("603065","宿迁联盛",1,"化工","前期高标"),"pool_type":"limit_down","pct":-10},
    ]
    broken = [
        {**s(f"00{i:04d}",f"炸板样本{i}",1,"其他",""),"pool_type":"broken"}
        for i in range(1,26)
    ]
    spot = []
    for i in range(2499):
        spot.append({"f3": 1.2, "f6": 430_000_000})
    for i in range(169):
        spot.append({"f3": 0, "f6": 230_000_000})
    for i in range(2861):
        spot.append({"f3": -1.1, "f6": 450_000_000})
    return {
        "pools": {"limit_up":limit_up,"consecutive":[x for x in limit_up if x["board_count"]>=2],"broken":broken,"limit_down":limit_down},
        "spot": spot,
        "indices": [
            {"code":"000001","name":"上证指数","close":3882.41,"pct":-1.85,"change":-73.17,"amount":11242.08},
            {"code":"399001","name":"深证成指","close":14488.65,"pct":-1.97,"change":-290.75,"amount":12793.53},
            {"code":"399006","name":"创业板指","close":3692.46,"pct":-2.95,"change":-112.24,"amount":5774.19},
            {"code":"000688","name":"科创50","close":1846.88,"pct":-4.02,"change":-77.39,"amount":1748.21},
        ],
        "sectors": [
            {"name":"医药","pct":1.17,"main_inflow":6.2},
            {"name":"教育出版","pct":1.65,"main_inflow":2.1},
            {"name":"影视院线","pct":0.9,"main_inflow":1.4},
            {"name":"商贸零售","pct":1.03,"main_inflow":1.2},
        ],
        "warnings": ["当前为内置演示数据，不代表实时行情"],
        "providers": ["内置演示"],
    }


def collect_real(settings: Settings, trade_date: str) -> dict[str, Any]:
    warnings: list[str] = []
    providers: list[str] = []
    east = EastMoneyClient()
    east_pools: dict[str, list[dict[str, Any]]] = {}
    spot: list[dict[str, Any]] = []
    indices: list[dict[str, Any]] = []
    sectors: list[dict[str, Any]] = []

    for key in ("limit_up", "limit_down", "broken"):
        try:
            east_pools[key] = east.get_limit_pool(trade_date, key)
            providers.append(f"东方财富-{key}")
        except Exception as exc:
            east_pools[key] = []
            warnings.append(f"东方财富{key}失败：{type(exc).__name__}: {exc}")

    try:
        spot = east.get_market_spot()
        providers.append("东方财富-全市场行情")
    except Exception as exc:
        warnings.append(f"全市场行情失败：{type(exc).__name__}: {exc}")
    try:
        indices = east.get_indices()
        providers.append("东方财富-指数")
    except Exception as exc:
        warnings.append(f"指数行情失败：{type(exc).__name__}: {exc}")
    try:
        sectors = east.get_sector_rank()
        providers.append("东方财富-板块排行")
    except Exception as exc:
        warnings.append(f"板块排行失败：{type(exc).__name__}: {exc}")

    tushare_pools = None
    if settings.tushare_token:
        try:
            ts = TushareClient(settings.tushare_token)
            tushare_pools = ts.get_limit_lists(trade_date)
            providers.append("Tushare-limit_list_ths")
        except Exception as exc:
            warnings.append(f"Tushare增强失败：{type(exc).__name__}: {exc}")

    pools = merge_pools(tushare_pools, east_pools)
    return {
        "pools": pools,
        "spot": spot,
        "indices": indices,
        "sectors": sectors,
        "warnings": warnings,
        "providers": sorted(set(providers)),
    }


def compact_history(reports: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "date": x.get("date"),
            "market": x.get("market"),
            "pools": x.get("pools"),
            "cycle": x.get("cycle"),
            "top_sectors": [s.get("name") for s in x.get("sectors", [])[:3]],
            "top_leaders": [s.get("name") for s in x.get("leaders", [])[:3]],
        }
        for x in reports
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="生成A股龙头战法每日复盘")
    parser.add_argument("--date", help="交易日期 YYYY-MM-DD")
    parser.add_argument("--demo", action="store_true", help="使用内置演示数据")
    parser.add_argument("--no-ai", action="store_true", help="禁用AI")
    args = parser.parse_args()

    settings = Settings.load(PROJECT_ROOT)
    trade_date = args.date or datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d")
    store = ReportStore(settings.output_dir)
    previous = store.load_previous(trade_date, 20)

    raw = demo_raw() if args.demo else collect_real(settings, trade_date)
    pools = raw["pools"]
    market = market_summary(raw.get("spot", []))
    if not args.demo and not pools.get("limit_up") and not pools.get("limit_down") and not raw.get("spot"):
        print("所有核心数据源均无数据，未覆盖已有报告。")
        for warning in raw.get("warnings", []):
            print("WARNING:", warning)
        return 2

    analysis = analyze(
        trade_date=trade_date,
        market=market,
        pools=pools,
        sector_quotes=raw.get("sectors", []),
        previous_reports=previous,
    )
    generated_at = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")
    base_report = {
        "version": 1,
        "date": trade_date,
        "generated_at": generated_at,
        "providers": raw.get("providers", []),
        "warnings": raw.get("warnings", []),
        "market": market,
        "indices": raw.get("indices", []),
        "pool_details": {
            "limit_up": pools.get("limit_up", []),
            "limit_down": pools.get("limit_down", []),
            "broken": pools.get("broken", []),
        },
        **analysis,
        "recent_history": compact_history(previous),
    }

    api_key = "" if args.no_ai else settings.openai_api_key
    review, ai_warning = generate_ai_review(
        api_key=api_key,
        model=settings.openai_model,
        trade_date=trade_date,
        payload=base_report,
        fallback=analysis["rule_review"],
    )
    if ai_warning:
        base_report["warnings"].append(ai_warning)
    base_report["review"] = review
    base_report.pop("rule_review", None)
    store.save(base_report)

    print(json.dumps({
        "date": trade_date,
        "report": str(settings.output_dir / "reports" / f"{trade_date}.json"),
        "review_mode": review.get("mode"),
        "providers": base_report["providers"],
        "warnings": base_report["warnings"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
