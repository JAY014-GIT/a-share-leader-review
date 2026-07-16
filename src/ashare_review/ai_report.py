\
from __future__ import annotations

import json
from typing import Any

REPORT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "mode": {"type": "string"},
        "summary": {"type": "string"},
        "market_environment": {"type": "string"},
        "sentiment_cycle": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "stage": {"type": "string"},
                "transition": {"type": "string"},
                "confidence": {"type": "number"},
                "evidence": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["stage", "transition", "confidence", "evidence"],
        },
        "main_lines": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "name": {"type": "string"},
                    "position": {"type": "string"},
                    "evidence": {"type": "string"},
                    "sustainability": {"type": "string"},
                },
                "required": ["name", "position", "evidence", "sustainability"],
            },
        },
        "leader_analysis": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "name": {"type": "string"},
                    "role": {"type": "string"},
                    "logic": {"type": "string"},
                    "strength": {"type": "string"},
                    "risk": {"type": "string"},
                    "tomorrow_condition": {"type": "string"},
                },
                "required": ["name", "role", "logic", "strength", "risk", "tomorrow_condition"],
            },
        },
        "negative_feedback": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "name": {"type": "string"},
                    "signal": {"type": "string"},
                    "impact": {"type": "string"},
                },
                "required": ["name", "signal", "impact"],
            },
        },
        "tomorrow_plan": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "auction": {"type": "string"},
                "open": {"type": "string"},
                "participation": {"type": "string"},
                "avoid": {"type": "string"},
                "position": {"type": "string"},
                "failure_conditions": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["auction", "open", "participation", "avoid", "position", "failure_conditions"],
        },
        "risk_notice": {"type": "string"},
    },
    "required": [
        "mode",
        "summary",
        "market_environment",
        "sentiment_cycle",
        "main_lines",
        "leader_analysis",
        "negative_feedback",
        "tomorrow_plan",
        "risk_notice",
    ],
}


def generate_ai_review(
    *,
    api_key: str,
    model: str,
    trade_date: str,
    payload: dict[str, Any],
    fallback: dict[str, Any],
) -> tuple[dict[str, Any], str | None]:
    if not api_key:
        return fallback, "未配置OPENAI_API_KEY，使用规则引擎复盘"
    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        compact_payload = {
            "trade_date": trade_date,
            "market": payload.get("market"),
            "indices": payload.get("indices"),
            "pools": payload.get("pools"),
            "cycle": payload.get("cycle"),
            "ladder": payload.get("ladder", [])[:8],
            "sectors": payload.get("sectors", [])[:12],
            "leaders": payload.get("leaders", [])[:12],
            "negative_feedback": payload.get("negative_feedback", [])[:12],
            "recent_history": payload.get("recent_history", [])[-10:],
        }
        system_prompt = """
你是一名严谨的A股短线市场复盘分析师，使用“龙头战法”做结构化收盘复盘。
只允许依据输入数据分析，不得编造公告、政策、股票、板块或价格。
必须区分：市场空间龙、板块龙、容量中军、补涨、跟风和旧周期负反馈。
重点分析情绪周期的演变，而不是只描述当日涨跌。
次日计划必须采用条件判断，不得使用保证收益或确定性预测。
当数据不足时明确写“数据不足”，不要补造事实。
输出中文，严格符合给定JSON Schema。
""".strip()
        user_prompt = (
            "请根据以下结构化收盘数据生成龙头战法深度复盘。"
            "先检验规则引擎结论是否与数据一致，再给出主线、龙头、负反馈和次日三段式执行剧本。\\n\\n"
            + json.dumps(compact_payload, ensure_ascii=False)
        )

        response = client.responses.create(
            model=model,
            input=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            text={
                "format": {
                    "type": "json_schema",
                    "name": "a_share_leader_review",
                    "strict": True,
                    "schema": REPORT_SCHEMA,
                }
            },
        )
        parsed = json.loads(response.output_text)
        parsed["mode"] = f"OpenAI AI复盘（{model}）"
        return parsed, None
    except Exception as exc:
        return fallback, f"AI调用失败，已回退规则复盘：{type(exc).__name__}: {exc}"
