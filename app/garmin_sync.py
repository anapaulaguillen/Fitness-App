import logging
from datetime import date, timedelta

logger = logging.getLogger(__name__)


def sync_garmin_data(db, email, password):
    try:
        from garminconnect import Garmin, GarminConnectAuthenticationError
    except ImportError:
        return {"success": False, "error": "garminconnect package not installed"}

    try:
        client = Garmin(email, password)
        client.login()
    except Exception as e:
        return {"success": False, "error": f"Login failed: {str(e)}"}

    end_date = date.today()
    start_date = end_date - timedelta(days=30)
    synced = {"activities": 0, "daily_summaries": 0, "sleep": 0, "hrv": 0}
    errors = []

    # Activities
    try:
        activities = client.get_activities_by_date(
            start_date.isoformat(), end_date.isoformat()
        )
        for activity in activities or []:
            try:
                db.upsert_activity(activity)
                synced["activities"] += 1
            except Exception as e:
                errors.append(f"Activity {activity.get('activityId')}: {e}")
    except Exception as e:
        errors.append(f"Activities fetch failed: {e}")

    # Per-day data
    current = start_date
    while current <= end_date:
        date_str = current.isoformat()

        try:
            stats = client.get_stats(date_str)
            if stats:
                db.upsert_daily_summary(date_str, stats)
                synced["daily_summaries"] += 1
        except Exception as e:
            errors.append(f"Stats {date_str}: {e}")

        try:
            sleep = client.get_sleep_data(date_str)
            if sleep and sleep.get("dailySleepDTO"):
                db.upsert_sleep_data(date_str, sleep)
                synced["sleep"] += 1
        except Exception as e:
            errors.append(f"Sleep {date_str}: {e}")

        try:
            hrv = client.get_hrv_data(date_str)
            if hrv and hrv.get("hrvSummary"):
                db.upsert_hrv_data(date_str, hrv)
                synced["hrv"] += 1
        except Exception as e:
            errors.append(f"HRV {date_str}: {e}")

        current += timedelta(days=1)

    return {
        "success": True,
        "synced": synced,
        "date_range": f"{start_date} to {end_date}",
        "errors": errors[:10],
    }
