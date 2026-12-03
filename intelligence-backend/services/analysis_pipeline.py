"""Automatic baseline, ML and alert processing after readings arrive."""

from __future__ import annotations

import logging

from baselines.models import HealthReading
from baselines.service import load_readings, recalculate_baselines
from ml.anomaly_model import (
    DEFAULT_MIN_SAMPLES,
    AnomalyModelError,
    InsufficientTrainingData,
    load_personal_anomaly_model,
    train_and_save_personal_anomaly_model,
)
from services.alert_service import persist_alerts
from services.statistical_service import analyze_statistics

logger = logging.getLogger(__name__)


def _ensure_personal_model(astronaut_id, frame):
    """Train a missing personal model once enough history is available."""

    try:
        artifact = load_personal_anomaly_model(astronaut_id)
    except AnomalyModelError as error:
        logger.warning(
            "Could not load anomaly model for %s: %s",
            astronaut_id,
            error,
        )
        artifact = None

    if artifact is not None:
        return {"status": "already_trained"}

    if len(frame) < DEFAULT_MIN_SAMPLES:
        return {
            "status": "insufficient_data",
            "sample_count": len(frame),
            "required": DEFAULT_MIN_SAMPLES,
        }

    try:
        artifact, path = train_and_save_personal_anomaly_model(
            astronaut_id,
            frame,
        )
    except InsufficientTrainingData as error:
        return {"status": "insufficient_data", "reason": str(error)}
    except Exception as error:  # pragma: no cover - model/storage failure
        logger.exception("Automatic anomaly model training failed")
        return {"status": "error", "reason": str(error)}

    return {
        "status": "trained",
        "model_version": artifact["model_version"],
        "sample_count": artifact["sample_count"],
        "path": str(path),
    }


def process_reading(reading: HealthReading, *, source="ingest"):
    """Recalculate, train if needed, analyze and persist alerts."""

    astronaut_id = str(reading.astronaut_id)
    history = load_readings(astronaut_id, before=reading.recorded_at)

    if len(history) > 0:
        recalculate_baselines(
            astronaut_id,
            before=reading.recorded_at,
            frame=history,
        )

    model_result = _ensure_personal_model(astronaut_id, history)

    analysis = analyze_statistics(astronaut_id, reading=reading)
    alerts = persist_alerts(analysis)

    return {
        "astronaut_id": astronaut_id,
        "reading_id": reading.id,
        "source": source,
        "baseline_version": analysis["baseline"]["version"],
        "model": model_result,
        "alerts": alerts,
        "analysis": analysis,
    }
