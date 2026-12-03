"""Hard clinical safety thresholds used alongside personal baselines.

These checks are deliberately conservative decision-support rules. They do
not diagnose a condition and must not replace assessment by a clinician.
"""

from __future__ import annotations

from collections.abc import Mapping

from ml.metrics import METRIC_LABELS, METRIC_UNITS

SEVERITY_WATCH = "WATCH"
SEVERITY_ANOMALY = "ANOMALY"
SEVERITY_SEVERE = "SEVERE"

SEVERITY_RANK = {
    "NORMAL": 0,
    SEVERITY_WATCH: 1,
    SEVERITY_ANOMALY: 2,
    SEVERITY_SEVERE: 3,
}


def _rule(severity, direction, threshold, reason):
    return {
        "severity": severity,
        "direction": direction,
        "threshold": threshold,
        "reason": reason,
    }


# Each metric lists rules from most to least severe. The first matching rule
# is used, so a very low oxygen saturation reports SEVERE rather than WATCH.
CLINICAL_RULES = {
    "heart_rate": [
        _rule(
            SEVERITY_SEVERE,
            "BELOW",
            40,
            "Heart rate is below the severe clinical threshold.",
        ),
        _rule(
            SEVERITY_SEVERE,
            "ABOVE",
            150,
            "Heart rate is above the severe clinical threshold.",
        ),
        _rule(
            SEVERITY_ANOMALY,
            "BELOW",
            45,
            "Heart rate is below the clinical review threshold.",
        ),
        _rule(
            SEVERITY_ANOMALY,
            "ABOVE",
            130,
            "Heart rate is above the clinical review threshold.",
        ),
        _rule(
            SEVERITY_WATCH,
            "BELOW",
            50,
            "Heart rate is below the clinical watch threshold.",
        ),
        _rule(
            SEVERITY_WATCH,
            "ABOVE",
            110,
            "Heart rate is above the clinical watch threshold.",
        ),
    ],
    "systolic_bp": [
        _rule(
            SEVERITY_SEVERE,
            "BELOW",
            80,
            "Systolic blood pressure is below the severe threshold.",
        ),
        _rule(
            SEVERITY_SEVERE,
            "ABOVE",
            180,
            "Systolic blood pressure is above the severe threshold.",
        ),
        _rule(
            SEVERITY_ANOMALY,
            "BELOW",
            90,
            "Systolic blood pressure is below the review threshold.",
        ),
        _rule(
            SEVERITY_ANOMALY,
            "ABOVE",
            160,
            "Systolic blood pressure is above the review threshold.",
        ),
        _rule(
            SEVERITY_WATCH,
            "BELOW",
            100,
            "Systolic blood pressure is below the watch threshold.",
        ),
        _rule(
            SEVERITY_WATCH,
            "ABOVE",
            140,
            "Systolic blood pressure is above the watch threshold.",
        ),
    ],
    "diastolic_bp": [
        _rule(
            SEVERITY_SEVERE,
            "BELOW",
            40,
            "Diastolic blood pressure is below the severe threshold.",
        ),
        _rule(
            SEVERITY_SEVERE,
            "ABOVE",
            120,
            "Diastolic blood pressure is above the severe threshold.",
        ),
        _rule(
            SEVERITY_ANOMALY,
            "BELOW",
            50,
            "Diastolic blood pressure is below the review threshold.",
        ),
        _rule(
            SEVERITY_ANOMALY,
            "ABOVE",
            100,
            "Diastolic blood pressure is above the review threshold.",
        ),
        _rule(
            SEVERITY_WATCH,
            "BELOW",
            60,
            "Diastolic blood pressure is below the watch threshold.",
        ),
        _rule(
            SEVERITY_WATCH,
            "ABOVE",
            90,
            "Diastolic blood pressure is above the watch threshold.",
        ),
    ],
    "body_temperature": [
        _rule(
            SEVERITY_SEVERE,
            "BELOW",
            35.0,
            "Body temperature is below the severe threshold.",
        ),
        _rule(
            SEVERITY_SEVERE,
            "ABOVE",
            40.0,
            "Body temperature is above the severe threshold.",
        ),
        _rule(
            SEVERITY_ANOMALY,
            "BELOW",
            35.5,
            "Body temperature is below the review threshold.",
        ),
        _rule(
            SEVERITY_ANOMALY,
            "ABOVE",
            39.0,
            "Body temperature is above the review threshold.",
        ),
        _rule(
            SEVERITY_WATCH,
            "BELOW",
            36.0,
            "Body temperature is below the watch threshold.",
        ),
        _rule(
            SEVERITY_WATCH,
            "ABOVE",
            38.0,
            "Body temperature is above the watch threshold.",
        ),
    ],
    "oxygen_saturation": [
        _rule(
            SEVERITY_SEVERE,
            "BELOW",
            88,
            "Oxygen saturation is below the severe threshold.",
        ),
        _rule(
            SEVERITY_ANOMALY,
            "BELOW",
            90,
            "Oxygen saturation is below the review threshold.",
        ),
        _rule(
            SEVERITY_WATCH,
            "BELOW",
            94,
            "Oxygen saturation is below the watch threshold.",
        ),
    ],
    "sleep_duration": [
        _rule(
            SEVERITY_SEVERE,
            "BELOW",
            2,
            "Sleep duration is below the severe recovery threshold.",
        ),
        _rule(
            SEVERITY_ANOMALY,
            "BELOW",
            4,
            "Sleep duration is below the recovery review threshold.",
        ),
        _rule(
            SEVERITY_WATCH,
            "BELOW",
            6,
            "Sleep duration is below the recovery watch threshold.",
        ),
    ],
    "physical_activity": [
        _rule(
            SEVERITY_WATCH,
            "BELOW",
            10,
            "Physical activity is below the mobility watch threshold.",
        ),
    ],
    "fatigue_level": [
        _rule(
            SEVERITY_SEVERE,
            "ABOVE",
            9,
            "Fatigue is at the severe clinical threshold.",
        ),
        _rule(
            SEVERITY_ANOMALY,
            "ABOVE",
            8,
            "Fatigue is above the clinical review threshold.",
        ),
        _rule(
            SEVERITY_WATCH,
            "ABOVE",
            7,
            "Fatigue is above the clinical watch threshold.",
        ),
    ],
}


def _value(reading, metric):
    if isinstance(reading, Mapping):
        return reading.get(metric)
    return getattr(reading, metric, None)


def _matches(rule, value):
    if rule["direction"] == "BELOW":
        return value < rule["threshold"]
    return value > rule["threshold"]


def evaluate_clinical_thresholds(reading) -> list[dict]:
    """Return hard-threshold findings for the metrics present in a reading."""

    findings = []
    for metric, rules in CLINICAL_RULES.items():
        raw = _value(reading, metric)
        if raw is None:
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue

        for rule in rules:
            if not _matches(rule, value):
                continue

            label = METRIC_LABELS.get(metric, metric)
            unit = METRIC_UNITS.get(metric, "")
            comparison = "below" if rule["direction"] == "BELOW" else "above"
            threshold = rule["threshold"]
            threshold_text = (
                f"{threshold:g} {unit}" if unit else f"{threshold:g}"
            )
            findings.append({
                "metric": metric,
                "metric_label": label,
                "unit": unit,
                "source": "CLINICAL",
                "severity": rule["severity"],
                "direction": rule["direction"],
                "current_value": value,
                "baseline_value": None,
                "difference": None,
                "z_score": None,
                "threshold": threshold,
                "evaluated": True,
                "requires_review": True,
                "outside_observed_range": False,
                "reason": (
                    f"{label} is {comparison} the clinical threshold of "
                    f"{threshold_text}. {rule['reason']}"
                ),
            })
            break

    rank = {key: index for index, key in enumerate(
        ["NORMAL", SEVERITY_WATCH, SEVERITY_ANOMALY, SEVERITY_SEVERE]
    )}
    findings.sort(
        key=lambda item: rank.get(item["severity"], 0),
        reverse=True,
    )
    return findings


def summarize_clinical(findings: list[dict]) -> dict:
    counts = {
        "NORMAL": 0,
        SEVERITY_WATCH: 0,
        SEVERITY_ANOMALY: 0,
        SEVERITY_SEVERE: 0,
    }
    highest = "NORMAL"
    for finding in findings:
        severity = finding["severity"]
        counts[severity] += 1
        if SEVERITY_RANK[severity] > SEVERITY_RANK[highest]:
            highest = severity

    return {
        "highest_severity": highest,
        "counts": counts,
        "alert_count": len(findings),
        "alerts": [
            {
                "metric": finding["metric"],
                "severity": finding["severity"],
                "reason": finding["reason"],
            }
            for finding in findings
        ],
        "evaluated": len(findings),
    }
