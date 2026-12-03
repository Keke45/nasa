import tempfile
from datetime import timedelta
from pathlib import Path

from django.test import TestCase, override_settings
from django.utils import timezone

from baselines.models import (
    HealthAlert,
    HealthReading,
    Notification,
    NotificationPreference,
)
from baselines.service import recalculate_baselines
from ml.anomaly_model import model_path

START = timezone.now().replace(
    hour=6, minute=0, second=0, microsecond=0
) - timedelta(days=40)


def reading_payload(astronaut_id, recorded_at, **overrides):
    values = {
        "astronaut_id": astronaut_id,
        "recorded_at": recorded_at.isoformat(),
        "heart_rate": 68,
        "systolic_bp": 118,
        "diastolic_bp": 76,
        "body_temperature": 36.7,
        "oxygen_saturation": 98.0,
        "sleep_duration": 7.5,
        "physical_activity": 60,
        "fatigue_level": 3,
        "source": "manual",
    }
    values.update(overrides)
    return values


def create_reading(astronaut_id, offset_days, **overrides):
    values = {
        "heart_rate": 65.0,
        "systolic_bp": 115.0,
        "diastolic_bp": 75.0,
        "body_temperature": 36.6,
        "oxygen_saturation": 98.0,
        "sleep_duration": 7.5,
        "physical_activity": 60.0,
        "fatigue_level": 3.0,
    }
    values.update(overrides)
    return HealthReading.objects.create(
        astronaut_id=astronaut_id,
        recorded_at=START + timedelta(days=offset_days),
        source="external",
        **values,
    )


class P1MonitoringTests(TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.override = override_settings(
            INTELLIGENCE_MODEL_DIR=Path(self.temp_dir.name),
            MISSION_ALERT_EMAILS=[],
        )
        self.override.enable()
        self.addCleanup(self.override.disable)

    def test_ingest_recalculates_baseline_trains_model_and_persists_alert(self):
        astronaut_id = "AST-P1-INGEST"
        for index in range(20):
            create_reading(
                astronaut_id,
                index,
                heart_rate=60 + (index % 3),
            )

        recorded_at = START + timedelta(days=21)
        response = self.client.post(
            "/api/readings",
            reading_payload(
                astronaut_id,
                recorded_at,
                oxygen_saturation=87.0,
                source="simulation",
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["created"], 1)
        analysis = body["analyses"][0]
        self.assertIsNotNone(analysis["baseline_version"])
        self.assertEqual(analysis["model"]["status"], "trained")
        self.assertGreaterEqual(analysis["alert_count"], 1)
        self.assertTrue(analysis["requires_review"])

        alert = HealthAlert.objects.get(
            astronaut_id=astronaut_id,
            source=HealthAlert.SOURCE_CLINICAL,
            metric="oxygen_saturation",
        )
        self.assertEqual(alert.severity, "SEVERE")
        self.assertEqual(alert.status, HealthAlert.STATUS_NEW)
        self.assertTrue(
            Notification.objects.filter(
                astronaut_id=astronaut_id,
                alert=alert,
                channel=Notification.CHANNEL_IN_APP,
            ).exists()
        )
        self.assertTrue(
            model_path(astronaut_id).exists()
        )

    def test_alert_lifecycle_and_notification_read(self):
        astronaut_id = "AST-P1-LIFECYCLE"
        create_reading(astronaut_id, 0)
        reading = create_reading(
            astronaut_id,
            1,
            oxygen_saturation=88.0,
        )
        recalculate_baselines(astronaut_id, before=reading.recorded_at)

        from services.analysis_pipeline import process_reading
        process_reading(reading)
        alert = HealthAlert.objects.get(
            astronaut_id=astronaut_id,
            source=HealthAlert.SOURCE_CLINICAL,
        )

        acknowledge = self.client.post(
            f"/api/alerts/{alert.id}/acknowledge",
            {"note": "Reviewed"},
            content_type="application/json",
        )
        self.assertEqual(acknowledge.status_code, 200)
        alert.refresh_from_db()
        self.assertEqual(alert.status, HealthAlert.STATUS_ACKNOWLEDGED)
        self.assertTrue(alert.acknowledged_at)

        resolve = self.client.post(
            f"/api/alerts/{alert.id}/resolve",
            {"note": "Oxygen recovered"},
            content_type="application/json",
        )
        self.assertEqual(resolve.status_code, 200)
        alert.refresh_from_db()
        self.assertEqual(alert.status, HealthAlert.STATUS_RESOLVED)
        self.assertTrue(alert.resolved_at)

        reopen = self.client.post(
            f"/api/alerts/{alert.id}/reopen",
            {},
            content_type="application/json",
        )
        self.assertEqual(reopen.status_code, 200)
        alert.refresh_from_db()
        self.assertEqual(alert.status, HealthAlert.STATUS_NEW)

        notification = Notification.objects.filter(
            astronaut_id=astronaut_id,
            channel=Notification.CHANNEL_IN_APP,
        ).first()
        self.assertIsNotNone(notification)
        self.assertFalse(notification.is_read)

        listing = self.client.get(
            f"/api/notifications/{astronaut_id}"
        )
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(
            listing.json()["notifications"][0]["id"],
            notification.id,
        )

        mark_read = self.client.post(
            f"/api/notifications/{notification.id}/read",
        )
        self.assertEqual(mark_read.status_code, 200)
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)
        self.assertIsNotNone(notification.read_at)

    def test_preferences_round_trip_and_can_disable_in_app_alerts(self):
        astronaut_id = "AST-P1-PREFS"
        preference = NotificationPreference.objects.create(
            astronaut_id=astronaut_id,
            health_alerts=False,
        )

        response = self.client.get(
            f"/api/preferences/{astronaut_id}"
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["health_alerts"])

        update = self.client.put(
            f"/api/preferences/{astronaut_id}",
            {"health_alerts": True, "sleep_reminders": False},
            content_type="application/json",
        )
        self.assertEqual(update.status_code, 200)
        preference.refresh_from_db()
        self.assertTrue(preference.health_alerts)
        self.assertFalse(preference.sleep_reminders)

    def test_in_app_notification_respects_preference(self):
        astronaut_id = "AST-P1-OPT-OUT"
        NotificationPreference.objects.create(
            astronaut_id=astronaut_id,
            health_alerts=False,
        )
        create_reading(astronaut_id, 0)

        recorded_at = START + timedelta(days=1)
        response = self.client.post(
            "/api/readings",
            reading_payload(
                astronaut_id,
                recorded_at,
                oxygen_saturation=85.0,
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(
            HealthAlert.objects.filter(
                astronaut_id=astronaut_id,
                source=HealthAlert.SOURCE_CLINICAL,
            ).exists()
        )
        self.assertFalse(
            Notification.objects.filter(
                astronaut_id=astronaut_id,
                channel=Notification.CHANNEL_IN_APP,
            ).exists()
        )

    def test_alert_list_returns_persisted_status(self):
        astronaut_id = "AST-P1-LIST"
        notification = Notification.objects.create(
            astronaut_id=astronaut_id,
            channel=Notification.CHANNEL_IN_APP,
            category="Health alert",
            title="Review",
            body="Review this finding",
            severity="WATCH",
            dedupe_key="alert:list:in-app",
        )
        alert = HealthAlert.objects.create(
            astronaut_id=astronaut_id,
            recorded_at=START,
            metric="heart_rate",
            metric_label="Heart rate",
            source=HealthAlert.SOURCE_BASELINE,
            severity="WATCH",
            observation="Heart rate is above baseline.",
            dedupe_key="alert:list:baseline",
        )
        notification.alert = alert
        notification.save(update_fields=["alert"])

        response = self.client.get("/api/alerts?status=ALL")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["total"], 1)
        self.assertEqual(body["alerts"][0]["status"], "NEW")
        self.assertEqual(body["alerts"][0]["notification_count"], 1)
