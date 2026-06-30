import sqlite3
import json
from datetime import date, timedelta

DB_PATH = "fitness.db"


class Database:
    def __init__(self, db_path=DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS activities (
                    id TEXT PRIMARY KEY,
                    activity_type TEXT,
                    start_time TEXT,
                    duration_seconds REAL,
                    distance_meters REAL,
                    avg_hr INTEGER,
                    max_hr INTEGER,
                    calories INTEGER,
                    training_load REAL,
                    aerobic_effect REAL,
                    anaerobic_effect REAL,
                    raw_json TEXT
                );

                CREATE TABLE IF NOT EXISTS daily_summaries (
                    date TEXT PRIMARY KEY,
                    steps INTEGER,
                    calories_active INTEGER,
                    avg_stress INTEGER,
                    resting_hr INTEGER,
                    body_battery_high INTEGER,
                    body_battery_low INTEGER,
                    moderate_intensity_min INTEGER,
                    vigorous_intensity_min INTEGER,
                    raw_json TEXT
                );

                CREATE TABLE IF NOT EXISTS sleep_data (
                    date TEXT PRIMARY KEY,
                    duration_seconds INTEGER,
                    deep_seconds INTEGER,
                    light_seconds INTEGER,
                    rem_seconds INTEGER,
                    awake_seconds INTEGER,
                    sleep_score INTEGER,
                    avg_hrv INTEGER,
                    avg_spo2 REAL,
                    raw_json TEXT
                );

                CREATE TABLE IF NOT EXISTS hrv_data (
                    date TEXT PRIMARY KEY,
                    weekly_avg INTEGER,
                    last_night INTEGER,
                    last_night_5min_high INTEGER,
                    status TEXT,
                    raw_json TEXT
                );
            """)

    def upsert_activity(self, a):
        with self._conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO activities
                   (id, activity_type, start_time, duration_seconds, distance_meters,
                    avg_hr, max_hr, calories, training_load, aerobic_effect,
                    anaerobic_effect, raw_json)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    str(a.get("activityId", "")),
                    a.get("activityType", {}).get("typeKey", "unknown"),
                    a.get("startTimeGMT", ""),
                    a.get("duration", 0),
                    a.get("distance", 0),
                    a.get("averageHR") or 0,
                    a.get("maxHR") or 0,
                    a.get("calories") or 0,
                    a.get("activityTrainingLoad") or a.get("trainingLoad") or 0,
                    a.get("aerobicTrainingEffect") or 0,
                    a.get("anaerobicTrainingEffect") or 0,
                    json.dumps(a),
                ),
            )

    def upsert_daily_summary(self, date_str, s):
        with self._conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO daily_summaries
                   (date, steps, calories_active, avg_stress, resting_hr,
                    body_battery_high, body_battery_low,
                    moderate_intensity_min, vigorous_intensity_min, raw_json)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    date_str,
                    s.get("totalSteps") or 0,
                    s.get("totalKilocalories") or 0,
                    s.get("averageStressLevel") or 0,
                    s.get("restingHeartRate") or 0,
                    s.get("bodyBatteryHighValue") or 0,
                    s.get("bodyBatteryLowValue") or 0,
                    s.get("moderateIntensityMinutes") or 0,
                    s.get("vigorousIntensityMinutes") or 0,
                    json.dumps(s),
                ),
            )

    def upsert_sleep_data(self, date_str, sleep):
        dto = sleep.get("dailySleepDTO", {})
        scores = dto.get("sleepScores", {})
        overall = scores.get("overall", {}) if isinstance(scores, dict) else {}
        score = overall.get("value", 0) if isinstance(overall, dict) else 0

        with self._conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO sleep_data
                   (date, duration_seconds, deep_seconds, light_seconds, rem_seconds,
                    awake_seconds, sleep_score, avg_hrv, avg_spo2, raw_json)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    date_str,
                    dto.get("sleepTimeSeconds") or 0,
                    dto.get("deepSleepSeconds") or 0,
                    dto.get("lightSleepSeconds") or 0,
                    dto.get("remSleepSeconds") or 0,
                    dto.get("awakeSleepSeconds") or 0,
                    score,
                    dto.get("averageHrvValue") or 0,
                    dto.get("averageSpO2Value") or 0,
                    json.dumps(sleep),
                ),
            )

    def upsert_hrv_data(self, date_str, hrv):
        summary = hrv.get("hrvSummary", {})
        with self._conn() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO hrv_data
                   (date, weekly_avg, last_night, last_night_5min_high, status, raw_json)
                   VALUES (?,?,?,?,?,?)""",
                (
                    date_str,
                    summary.get("weeklyAvg") or 0,
                    summary.get("lastNight") or 0,
                    summary.get("lastNight5MinHigh") or 0,
                    summary.get("status", "UNKNOWN"),
                    json.dumps(hrv),
                ),
            )

    def _fetch(self, sql, params=()):
        with self._conn() as conn:
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def _cutoff(self, days):
        return (date.today() - timedelta(days=days)).isoformat()

    def get_recent_activities(self, days=30):
        return self._fetch(
            "SELECT * FROM activities WHERE start_time >= ? ORDER BY start_time DESC",
            (self._cutoff(days),),
        )

    def get_recent_summaries(self, days=30):
        return self._fetch(
            "SELECT * FROM daily_summaries WHERE date >= ? ORDER BY date DESC",
            (self._cutoff(days),),
        )

    def get_recent_sleep(self, days=30):
        return self._fetch(
            "SELECT * FROM sleep_data WHERE date >= ? ORDER BY date DESC",
            (self._cutoff(days),),
        )

    def get_recent_hrv(self, days=30):
        return self._fetch(
            "SELECT * FROM hrv_data WHERE date >= ? ORDER BY date DESC",
            (self._cutoff(days),),
        )

    def get_metrics_context(self, days=14):
        return {
            "activities": self.get_recent_activities(days),
            "daily_summaries": self.get_recent_summaries(days),
            "sleep": self.get_recent_sleep(days),
            "hrv": self.get_recent_hrv(days),
        }
