from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .utils import atomic_write_json


class ReportStore:
    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.reports_dir = output_dir / "reports"
        self.manifest_path = output_dir / "manifest.json"
        self.latest_path = output_dir / "latest.json"

    def load_manifest(self) -> dict[str, Any]:
        if not self.manifest_path.exists():
            return {"updated_at": "", "reports": []}
        return json.loads(self.manifest_path.read_text(encoding="utf-8"))

    def load_previous(self, trade_date: str, limit: int = 20) -> list[dict[str, Any]]:
        manifest = self.load_manifest()
        rows = sorted(
            [x for x in manifest.get("reports", []) if x.get("date", "") < trade_date],
            key=lambda x: x.get("date", ""),
        )[-limit:]
        reports = []
        for row in rows:
            path = self.output_dir / row["path"]
            if path.exists():
                try:
                    reports.append(json.loads(path.read_text(encoding="utf-8")))
                except json.JSONDecodeError:
                    continue
        return reports

    def save(self, report: dict[str, Any]) -> None:
        date = report["date"]
        relative = f"reports/{date}.json"
        report_path = self.output_dir / relative
        atomic_write_json(report_path, report)
        atomic_write_json(self.latest_path, report)

        manifest = self.load_manifest()
        items = [x for x in manifest.get("reports", []) if x.get("date") != date]
        items.append(
            {
                "date": date,
                "path": relative,
                "generated_at": report.get("generated_at"),
                "mode": (report.get("review") or {}).get("mode"),
                "sentiment_score": (report.get("cycle") or {}).get("score"),
                "stage": (report.get("cycle") or {}).get("stage"),
                "limit_up": (report.get("pools") or {}).get("limit_up_count"),
                "limit_down": (report.get("pools") or {}).get("limit_down_count"),
            }
        )
        items.sort(key=lambda x: x["date"], reverse=True)
        atomic_write_json(
            self.manifest_path,
            {"updated_at": report.get("generated_at"), "latest": date, "reports": items},
        )
