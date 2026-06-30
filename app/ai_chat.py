import os
import anthropic
from datetime import datetime

MODEL = "claude-sonnet-5"


def _fmt_metrics(metrics):
    lines = [f"Today: {datetime.now().strftime('%Y-%m-%d')}", ""]

    activities = metrics.get("activities", [])
    if activities:
        lines.append("=== RECENT ACTIVITIES (last 30 days) ===")
        for a in activities[:15]:
            dur = int((a.get("duration_seconds") or 0) / 60)
            dist = round((a.get("distance_meters") or 0) / 1000, 2)
            load = a.get("training_load") or "-"
            lines.append(
                f"  {a['start_time'][:10]}  {a['activity_type']:<12} "
                f"{dur}min  {dist}km  HR:{a.get('avg_hr') or '-'}  Load:{load}"
            )
        lines.append("")

    sleep = metrics.get("sleep", [])
    if sleep:
        lines.append("=== SLEEP (last 14 days) ===")
        for s in sleep[:14]:
            dur = round((s.get("duration_seconds") or 0) / 3600, 1)
            deep = round((s.get("deep_seconds") or 0) / 3600, 1)
            rem = round((s.get("rem_seconds") or 0) / 3600, 1)
            lines.append(
                f"  {s['date']}  Total:{dur}h  Deep:{deep}h  REM:{rem}h  "
                f"Score:{s.get('sleep_score') or '-'}  HRV:{s.get('avg_hrv') or '-'}"
            )
        lines.append("")

    hrv = metrics.get("hrv", [])
    if hrv:
        lines.append("=== HRV STATUS (last 14 days) ===")
        for h in hrv[:14]:
            lines.append(
                f"  {h['date']}  LastNight:{h.get('last_night') or '-'}  "
                f"WeeklyAvg:{h.get('weekly_avg') or '-'}  Status:{h.get('status') or '-'}"
            )
        lines.append("")

    summaries = metrics.get("daily_summaries", [])
    if summaries:
        lines.append("=== DAILY METRICS (last 14 days) ===")
        for d in summaries[:14]:
            bb_lo = d.get("body_battery_low") or "-"
            bb_hi = d.get("body_battery_high") or "-"
            lines.append(
                f"  {d['date']}  Steps:{d.get('steps') or '-'}  "
                f"RestHR:{d.get('resting_hr') or '-'}  Stress:{d.get('avg_stress') or '-'}  "
                f"Battery:{bb_lo}-{bb_hi}"
            )

    return "\n".join(lines)


def get_ai_response(message: str, history: list, metrics_context: dict) -> str:
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    system = f"""You are an expert personal fitness and recovery coach with deep knowledge \
of sports science, training periodization, HRV, and recovery protocols.

Here is the athlete's recent Garmin data:

{_fmt_metrics(metrics_context)}

Guidelines:
- Be specific and reference actual dates/values from their data
- Identify patterns: overtraining signals, recovery gaps, sleep quality trends
- Balance training load recommendations with body battery and HRV insights
- If data is missing, say so and give general guidance
- Keep responses concise and actionable — bullet points are fine"""

    messages = [{"role": m["role"], "content": m["content"]} for m in history[-10:]]
    messages.append({"role": "user", "content": message})

    resp = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=system,
        messages=messages,
    )
    return resp.content[0].text
