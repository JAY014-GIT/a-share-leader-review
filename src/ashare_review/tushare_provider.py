from __future__ import annotations

from typing import Any

import requests


class TushareClient:
    ENDPOINT = "https://api.tushare.pro"

    def __init__(self, token: str, timeout: int = 25):
        self.token = token
        self.timeout = timeout

    def call(
        self,
        api_name: str,
        params: dict[str, Any],
        fields: str = "",
    ) -> list[dict[str, Any]]:
        if not self.token:
            return []
        payload = {
            "api_name": api_name,
            "token": self.token,
            "params": params,
            "fields": fields,
        }
        response = requests.post(self.ENDPOINT, json=payload, timeout=self.timeout)
        response.raise_for_status()
        body = response.json()
        if body.get("code") != 0:
            raise RuntimeError(body.get("msg") or f"Tushare错误码: {body.get('code')}")
        data = body.get("data") or {}
        names = data.get("fields") or []
        return [dict(zip(names, row)) for row in (data.get("items") or [])]

    def is_trade_day(self, trade_date: str) -> bool:
        compact = trade_date.replace("-", "")
        rows = self.call(
            "trade_cal",
            {"exchange": "SSE", "start_date": compact, "end_date": compact},
            "cal_date,is_open",
        )
        return bool(rows and int(rows[0].get("is_open", 0)) == 1)

    def get_limit_lists(self, trade_date: str) -> dict[str, list[dict[str, Any]]]:
        compact = trade_date.replace("-", "")
        fields = (
            "trade_date,ts_code,name,price,pct_chg,open_num,lu_desc,limit_type,"
            "tag,status,first_lu_time,last_lu_time,first_ld_time,last_ld_time,"
            "limit_order,limit_amount,turnover_rate,free_float,lu_limit_order,"
            "limit_up_suc_rate,turnover,sum_float,market_type"
        )
        result = {}
        for key, limit_type in {
            "limit_up": "涨停池",
            "consecutive": "连扳池",
            "broken": "炸板池",
            "limit_down": "跌停池",
        }.items():
            result[key] = self.call(
                "limit_list_ths",
                {"trade_date": compact, "limit_type": limit_type},
                fields,
            )
        return result
