from __future__ import annotations

import time
from typing import Any

import requests

from .utils import date_compact, integer, number, parse_json_or_jsonp

BASE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
    "Referer": "https://quote.eastmoney.com/ztb/",
    "Accept": "application/json,text/javascript,*/*;q=0.8",
}


class EastMoneyClient:
    def __init__(self, timeout: int = 18):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(BASE_HEADERS)

    def _get(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        params = dict(params)
        params.setdefault("_", int(time.time() * 1000))
        response = self.session.get(url, params=params, timeout=self.timeout)
        response.raise_for_status()
        return parse_json_or_jsonp(response.text)

    def get_limit_pool(self, trade_date: str, pool_type: str) -> list[dict[str, Any]]:
        endpoints = {
            "limit_up": "https://push2ex.eastmoney.com/getTopicZTPool",
            "limit_down": "https://push2ex.eastmoney.com/getTopicDTPool",
            "broken": "https://push2ex.eastmoney.com/getTopicZBPool",
        }
        if pool_type not in endpoints:
            raise ValueError(f"未知股池: {pool_type}")
        data = self._get(
            endpoints[pool_type],
            {
                "ut": "7eea3edcaed734bea9cbfc24409ed989",
                "dpt": "wz.ztzt",
                "Pageindex": 0,
                "pagesize": 500,
                "sort": "fbt:asc",
                "date": date_compact(trade_date),
            },
        )
        return list((data.get("data") or {}).get("pool") or [])

    def get_market_spot(self) -> list[dict[str, Any]]:
        url = "https://push2.eastmoney.com/api/qt/clist/get"
        rows: list[dict[str, Any]] = []
        page = 1
        page_size = 100
        total = None
        while page <= 80:
            data = self._get(
                url,
                {
                    "pn": page,
                    "pz": page_size,
                    "po": 1,
                    "np": 1,
                    "fltt": 2,
                    "invt": 2,
                    "fid": "f3",
                    "fs": "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23,m:0+t:81+s:2048",
                    "fields": "f2,f3,f4,f5,f6,f8,f12,f14",
                },
            )
            block = data.get("data") or {}
            diff = block.get("diff") or []
            if isinstance(diff, dict):
                diff = list(diff.values())
            if total is None:
                total = integer(block.get("total"), 0)
            if not diff:
                break
            rows.extend(diff)
            if total and len(rows) >= total:
                break
            if len(diff) < page_size:
                break
            page += 1
            time.sleep(0.08)
        return rows

    def get_indices(self) -> list[dict[str, Any]]:
        data = self._get(
            "https://push2.eastmoney.com/api/qt/ulist.np/get",
            {
                "fltt": 2,
                "invt": 2,
                "fields": "f2,f3,f4,f6,f12,f13,f14",
                "secids": "1.000001,0.399001,0.399006,1.000300,1.000688,0.899050",
            },
        )
        diff = (data.get("data") or {}).get("diff") or []
        if isinstance(diff, dict):
            diff = list(diff.values())
        name_map = {
            "000001": "上证指数",
            "399001": "深证成指",
            "399006": "创业板指",
            "000300": "沪深300",
            "000688": "科创50",
            "899050": "北证50",
        }
        return [
            {
                "code": str(x.get("f12", "")),
                "name": name_map.get(str(x.get("f12", "")), x.get("f14", "")),
                "close": number(x.get("f2")),
                "pct": number(x.get("f3")),
                "change": number(x.get("f4")),
                "amount": number(x.get("f6")) / 1e8,
            }
            for x in diff
        ]

    def get_sector_rank(self, limit: int = 30) -> list[dict[str, Any]]:
        data = self._get(
            "https://push2.eastmoney.com/api/qt/clist/get",
            {
                "pn": 1,
                "pz": limit,
                "po": 1,
                "np": 1,
                "fltt": 2,
                "invt": 2,
                "fid": "f3",
                "fs": "m:90+t:2",
                "fields": "f2,f3,f12,f14,f62",
            },
        )
        diff = (data.get("data") or {}).get("diff") or []
        if isinstance(diff, dict):
            diff = list(diff.values())
        return [
            {
                "code": str(x.get("f12", "")),
                "name": str(x.get("f14", "")),
                "pct": number(x.get("f3")),
                "main_inflow": number(x.get("f62")) / 1e8,
            }
            for x in diff
        ]
