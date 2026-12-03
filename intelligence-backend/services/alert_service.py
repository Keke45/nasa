"""Persist explainable monitoring alerts and deliver notifications."""

from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from baselines.models import (
    HealthAlert,
    Notification,
    NotificationPreference,
)

logger = logging.getLogger(__name__)

ALERT_CATEGORY = "Health alert"
EMAIL_SEVERITIES = {"ANOMALY", "SEVERE"}

RECOMMENDATIONS = {
    "heart_rate": {
        "ABOVE": (
            "Rest, hydrate and repeat the measurement. Contact mission "
            "medical personnel if the heart rate stays elevated."
        ),
        "BELOW": (
            "Rest and repeat the measurement. Report dizziness or "
            "unusual tiredness to mission medical personnel."
        ),
    },
    "oxygen_saturation": {
        "BELOW": (
            "Sit down, rest and repeat the measurement. Contact mission "
            "medical personnel promptly if the low reading persists."
        ),
    },
    "systolic_bp": {
        "ABOVE": (
            "Rest and repeat the measurement. Contact mission medical "
            "personnel if the elevated reading persists."
        ),
        "BELOW": (
            "Rest and repeat the measurement. Report light-headedness to "
            "mission medical personnel."
        ),
    },
    "diastolic_bp": {
        "ABOVE": (
            "Rest and repeat the measurement. Contact mission medical "
            "personnel if the elevated reading persists."
        ),
        "BELOW": (
            "Rest and repeat the measurement. Report light-headedness to "
            "mission medical personnel."
        ),
    },
    "body_temperature": {
        "ABOVE": (
            "Hydrate, rest and repeat the measurement. Contact mission "
            "medical personnel if the temperature remains elevated."
        ),
        "BELOW": (
            "Warm up, rest and repeat the measurement. Contact mission "
            "medical personnel if the low temperature persists."
        ),
    },
    "sleep_duration": {
        "BELOW": (
            "Follow the assigned sleep and recovery schedule and reduce "
            "non-essential tasks before the next sleep period."
        ),
    },
    "physical_activity": {
        "BELOW": (
            "Review the activity plan with mission medical personnel and "
            "add light movement when approved."
        ),
    },
    "fatigue_level": {
        "ABOVE": (
            "Prioritise rest and light duties. Notify mission medical "
            "personnel if fatigue persists or worsens."
        ),
    },
}

GENERAL_SEVERE_ACTION = (
    "Contact mission medical personnel promptly for review."
)
GENERAL_REVIEW_ACTION = (
    "Ask mission medical personnel to review this finding."
)


def _recommended_actions(metric, direction, severity):
    actions = []
    if severity == "SEVERE":
        actions.append(GENERAL_SEVERE_ACTION)
    elif severity in {"ANOMALY", "WATCH"}:
        actions.append(GENERAL_REVIEW_ACTION)

    metric_actions = RECOMMENDATIONS.get(metric, {})
    advice = metric_actions.get(direction) or metric_actions.get(
        "BELOW" if direction == "ABOVE" else "ABOVE"
    )
    if advice:
        actions.append(advice)
    return actions


def _contributing_factors(metric, items):
    factors = []
    for item in items:
        other = item.get("metric")
        if not other or other == metric:
            continue
        label = item.get("metric_label") or other
        direction = (item.get("direction") or "").lower()
        factors.append(f"{label} {direction} threshold".strip())
    return factors[:4]


def _finding_observation(item):
    if item.get("reason"):
        return item["reason"]
    label = item.get("metric_label") or item.get("metric") or "Measurement"
    direction = item.get("direction")
    if direction:
        return f"{label} is {direction.lower()} the expected range."
    return f"{label} requires review."


def _dedupe_key(astronaut_id, source, metric, recorded_at):
    return f"{astronaut_id}|{source}|{metric}|{recorded_at}"


def build_alert_payloads(analysis):
    """Convert an analysis result into persistent alert payloads."""

    reading = analysis.get("reading") or {}
    astronaut_id = analysis["astronaut_id"]
    recorded_at = reading.get("recorded_at")
    baseline = analysis.get("baseline") or {}
    baseline_version = baseline.get("version")

    findings = []
    for item in analysis.get("anomalies") or []:
        if not item.get("evaluated"):
            continue
        if item.get("severity") in {None, "NORMAL", "NOT_EVALUATED"}:
            continue
        findings.append({
            "metric": item.get("metric"),
            "metric_label": item.get("metric_label") or item.get("metric"),
            "source": HealthAlert.SOURCE_BASELINE,
            "severity": item.get("severity"),
            "current_value": item.get("current_value"),
            "baseline_value": item.get("baseline_value"),
            "z_score": item.get("z_score"),
            "direction": item.get("direction") or "",
            "difference": item.get("difference"),
            "baseline_status": item.get("baseline_status") or "",
            "reason": item.get("reason") or "",
        })

    for item in analysis.get("clinical_findings") or []:
        findings.append({
            "metric": item.get("metric"),
            "metric_label": item.get("metric_label") or item.get("metric"),
            "source": HealthAlert.SOURCE_CLINICAL,
            "severity": item.get("severity"),
            "current_value": item.get("current_value"),
            "baseline_value": None,
            "z_score": None,
            "direction": item.get("direction") or "",
            "difference": None,
            "baseline_status": "",
            "reason": item.get("reason") or "",
        })

    ml = analysis.get("ml_anomaly") or {}
    if ml.get("is_anomaly") is True:
        findings.append({
            "metric": "ml_anomaly",
            "metric_label": "Multivariate health pattern",
            "source": HealthAlert.SOURCE_ML,
            "severity": "ANOMALY",
            "current_value": None,
            "baseline_value": None,
            "z_score": None,
            "direction": "",
            "difference": None,
            "baseline_status": "",
            "reason": ml.get("reason") or (
                "The personal ML model flagged this reading as unusual."
            ),
        })

    payloads = []
    for item in findings:
        metric = item.get("metric")
        if not metric:
            continue
        severity = item.get("severity")
        direction = item.get("direction") or ""
        payloads.append({
            "astronaut_id": astronaut_id,
            "recorded_at": recorded_at,
            "metric": metric,
            "metric_label": item.get("metric_label") or metric,
            "source": item["source"],
            "severity": severity,
            "current_value": item.get("current_value"),
            "baseline_value": item.get("baseline_value"),
            "z_score": item.get("z_score"),
            "direction": direction,
            "difference": item.get("difference"),
            "baseline_status": item.get("baseline_status") or "",
            "baseline_version": baseline_version,
            "observation": _finding_observation(item),
            "reason": item.get("reason") or "",
            "contributing_factors": _contributing_factors(metric, findings),
            "recommended_actions": _recommended_actions(
                metric, direction, severity
            ),
            "dedupe_key": _dedupe_key(
                astronaut_id, item["source"], metric, recorded_at
            ),
        })

    deduped = {}
    for payload in payloads:
        deduped.setdefault(payload["dedupe_key"], payload)
    return list(deduped.values())


def _preferences_for(astronaut_id):
    preferences, _ = NotificationPreference.objects.get_or_create(
        astronaut_id=str(astronaut_id)
    )
    return preferences


def _create_in_app_notification(alert):
    preferences = _preferences_for(alert.astronaut_id)
    if not preferences.health_alerts:
        return None

    notification, created = Notification.objects.get_or_create(
        dedupe_key=f"alert:{alert.id}:in-app",
        defaults={
            "astronaut_id": alert.astronaut_id,
            "alert": alert,
            "channel": Notification.CHANNEL_IN_APP,
            "category": ALERT_CATEGORY,
            "title": f"{alert.metric_label} needs review",
            "body": alert.observation,
            "severity": alert.severity,
            "delivery_status": Notification.STATUS_SENT,
        },
    )
    return notification if created else None


def _deliver_email_notification(alert):
    recipients = getattr(settings, "MISSION_ALERT_EMAILS", [])
    if not recipients or alert.severity not in EMAIL_SEVERITIES:
        return None

    dedupe_key = f"alert:{alert.id}:email"
    if Notification.objects.filter(dedupe_key=dedupe_key).exists():
        return None

    try:
        send_mail(
            subject=(
                f"[ASTRA {alert.severity}] {alert.astronaut_id}: "
                f"{alert.metric_label}"
            ),
            message=(
                f"{alert.observation}\n\n"
                f"Astronaut: {alert.astronaut_id}\n"
                f"Metric: {alert.metric_label}\n"
                f"Severity: {alert.severity}\n"
                f"Recorded: {alert.recorded_at.isoformat()}\n\n"
                "This is decision support, not a clinical diagnosis."
            ),
            from_email=getattr(
                settings,
                "DEFAULT_FROM_EMAIL",
                "astra@localhost",
            ),
            recipient_list=recipients,
            fail_silently=False,
        )
        status = Notification.STATUS_SENT
        error = ""
    except Exception as exc:  # pragma: no cover - provider dependent
        logger.exception("Alert email delivery failed")
        status = Notification.STATUS_FAILED
        error = str(exc)

    return Notification.objects.create(
        dedupe_key=dedupe_key,
        astronaut_id=alert.astronaut_id,
        alert=alert,
        channel=Notification.CHANNEL_EMAIL,
        category=ALERT_CATEGORY,
        title=f"{alert.metric_label} {alert.severity.lower()}",
        body=alert.observation,
        severity=alert.severity,
        delivery_status=status,
        error=error,
    )


def persist_alerts(analysis):
    """Create or refresh alerts for an analysis and deliver notifications."""

    results = []
    for payload in build_alert_payloads(analysis):
        dedupe_key = payload.pop("dedupe_key")
        alert, created = HealthAlert.objects.update_or_create(
            dedupe_key=dedupe_key,
            defaults=payload,
        )
        notification = None
        email = None
        if created:
            notification = _create_in_app_notification(alert)
            email = _deliver_email_notification(alert)

        results.append({
            "id": alert.id,
            "created": created,
            "source": alert.source,
            "metric": alert.metric,
            "severity": alert.severity,
            "notification_created": notification is not None,
            "email_created": email is not None,
        })

    return results


def mark_alert_acknowledged(alert, actor, note=""):
    alert.status = HealthAlert.STATUS_ACKNOWLEDGED
    alert.acknowledged_at = timezone.now()
    alert.acknowledged_by = str(actor or "")
    if note:
        alert.resolution_note = note
    alert.save(
        update_fields=[
            "status",
            "acknowledged_at",
            "acknowledged_by",
            "resolution_note",
            "updated_at",
        ]
    )
    return alert


def mark_alert_resolved(alert, actor, note=""):
    alert.status = HealthAlert.STATUS_RESOLVED
    alert.resolved_at = timezone.now()
    alert.resolved_by = str(actor or "")
    alert.resolution_note = note or alert.resolution_note
    alert.save(
        update_fields=[
            "status",
            "resolved_at",
            "resolved_by",
            "resolution_note",
            "updated_at",
        ]
    )
    return alert


def reopen_alert(alert):
    alert.status = HealthAlert.STATUS_NEW
    alert.acknowledged_at = None
    alert.acknowledged_by = ""
    alert.resolved_at = None
    alert.resolved_by = ""
    alert.save(
        update_fields=[
            "status",
            "acknowledged_at",
            "acknowledged_by",
            "resolved_at",
            "resolved_by",
            "updated_at",
        ]
    )
    return alert
