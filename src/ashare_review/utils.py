from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

CHINA_TZ = ZoneInfo("Asia/Shanghai")


def china_now() -> datetime:
    return datetime.now(CHINA_TZ)


def date_compact(date_str: str) -> str:
    return date_str.replace("-", "")


def number(value: Any, default: float = 0.0) -> float:
    try:
        if value in (None, "", "-", "--"):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def integer(value: Any, default: int = 0) -> int:
    return int(round(number(value, default)))


def parse_json_or_jsonp(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("{"):
        return json.loads(text)
    match = re.search(r"^[^(]*\((.*)\)\s*;?\s*$", text, re.S)
    if not match:
        raise ValueError("响应既不是JSON也不是JSONP")
    return json.loads(match.group(1))


def atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def hhmmss(value: Any) -> str:
    raw = str(value or "").strip()
    raw = raw.zfill(6)
    if len(raw) != 6 or not raw.isdigit():
        return ""
    return f"{raw[:2]}:{raw[2:4]}:{raw[4:]}"


def clean_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()
