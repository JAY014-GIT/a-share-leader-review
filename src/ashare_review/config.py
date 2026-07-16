from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    output_dir: Path
    openai_api_key: str
    openai_model: str
    tushare_token: str
    ai_optional: bool

    @classmethod
    def load(cls, project_root: Path) -> "Settings":
        load_dotenv(project_root / ".env")
        output_raw = os.getenv("OUTPUT_DIR", "docs/data")
        output_dir = Path(output_raw)
        if not output_dir.is_absolute():
            output_dir = project_root / output_dir
        return cls(
            output_dir=output_dir,
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            openai_model=(os.getenv("OPENAI_MODEL") or "gpt-5.6-luna").strip(),
            tushare_token=os.getenv("TUSHARE_TOKEN", "").strip(),
            ai_optional=os.getenv("AI_OPTIONAL", "true").lower() in {"1", "true", "yes", "on"},
        )
