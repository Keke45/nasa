package health

import (
	"database/sql"
	"encoding/json"
	"log"
	"net/http"
	"time"

	"astronaut-health-intelligence/auth"
	"astronaut-health-intelligence/intelligence"
)

type telemetryResponse struct {
	Status           string `json:"status"`
	Message          string `json:"message"`
	LocalCopy        string `json:"local_copy"`
	IntelligenceSync string `json:"intelligence_sync"`
}

// TelemetryHandler stores a reading locally as an audit copy and forwards it to
// the intelligence engine, which owns the authoritative reading store.
func TelemetryHandler(
	db *sql.DB,
	client *intelligence.Client,
) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}

		var reading HealthReading
		if err := json.NewDecoder(r.Body).Decode(&reading); err != nil {
			http.Error(w, "Invalid JSON payload", http.StatusBadRequest)
			return
		}

		if reading.ID == "" {
			reading.ID = time.Now().Format("20060102150405.000000000") + "-rec"
		}
		if reading.RecordedAt.IsZero() {
			reading.RecordedAt = time.Now().UTC()
		}
		if reading.Source == "" {
			reading.Source = "manual"
		}

		if err := reading.Validate(); err != nil {
			http.Error(w, err.Error(), http.StatusBadRequest)
			return
		}

		if claims, ok := auth.ClaimsFromContext(r.Context()); ok {
			if claims.Role == "ASTRONAUT" &&
				claims.AstronautID != reading.AstronautID {
				http.Error(
					w,
					"Astronauts may only submit their own telemetry",
					http.StatusForbidden,
				)
				return
			}
		}

		if err := storeReading(db, reading); err != nil {
			log.Printf("telemetry audit write failed: %v", err)
			http.Error(w, "Database write error", http.StatusInternalServerError)
			return
		}

		syncStatus := "not_configured"
		if client != nil {
			if err := client.SyncReading(
				r.Context(),
				readingInput(reading),
			); err != nil {
				log.Printf("intelligence reading sync failed: %v", err)
				syncStatus = "failed"
			} else {
				syncStatus = "synced"
			}
		}

		w.Header().Set("Content-Type", "application/json")
		if syncStatus == "failed" {
			w.WriteHeader(http.StatusBadGateway)
			json.NewEncoder(w).Encode(telemetryResponse{
				Status:           "error",
				Message:          "Reading stored locally but intelligence engine sync failed",
				LocalCopy:        "stored",
				IntelligenceSync: syncStatus,
			})
			return
		}

		w.WriteHeader(http.StatusCreated)
		json.NewEncoder(w).Encode(telemetryResponse{
			Status:           "success",
			Message:          "Telemetry reading stored and forwarded",
			LocalCopy:        "stored",
			IntelligenceSync: syncStatus,
		})
	}
}

func storeReading(db *sql.DB, reading HealthReading) error {
	query := `
    INSERT INTO HealthReadings (id, astronaut_id, heart_rate, systolic_bp, diastolic_bp, body_temperature, oxygen_saturation, sleep_duration, physical_activity, fatigue_level, source, recorded_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(astronaut_id, recorded_at) DO UPDATE SET
		id = excluded.id,
		heart_rate = excluded.heart_rate,
		systolic_bp = excluded.systolic_bp,
		diastolic_bp = excluded.diastolic_bp,
		body_temperature = excluded.body_temperature,
		oxygen_saturation = excluded.oxygen_saturation,
		sleep_duration = excluded.sleep_duration,
		physical_activity = excluded.physical_activity,
		fatigue_level = excluded.fatigue_level,
		source = excluded.source`

	_, err := db.Exec(query,
		reading.ID, reading.AstronautID, reading.HeartRate,
		reading.SystolicBP, reading.DiastolicBP, reading.BodyTemp,
		reading.OxygenSaturation, reading.SleepDuration,
		reading.PhysicalActivity, reading.FatigueLevel,
		reading.Source, reading.RecordedAt,
	)
	return err
}

func readingInput(reading HealthReading) intelligence.ReadingInput {
	return intelligence.ReadingInput{
		AstronautID:      reading.AstronautID,
		RecordedAt:       reading.RecordedAt,
		HeartRate:        reading.HeartRate,
		SystolicBP:       reading.SystolicBP,
		DiastolicBP:      reading.DiastolicBP,
		BodyTemperature:  reading.BodyTemp,
		OxygenSaturation: reading.OxygenSaturation,
		SleepDuration:    reading.SleepDuration,
		PhysicalActivity: reading.PhysicalActivity,
		FatigueLevel:     reading.FatigueLevel,
		Source:           reading.Source,
	}
}
