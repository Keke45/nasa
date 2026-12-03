package health

import (
	"database/sql"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"time"

	"astronaut-health-intelligence/auth"
	"astronaut-health-intelligence/intelligence"
)

const (
	defaultSimulatedReadings = 21
	defaultSimulationSpacing = 24
	maxSimulatedReadings     = 120
	maxSimulationSpacing     = 168
)

type simulatorRequest struct {
	AstronautID  string `json:"astronaut_id"`
	Scenario     string `json:"scenario"`
	Count        int    `json:"count"`
	SpacingHours int    `json:"spacing_hours"`
}

type simulatorResponse struct {
	Status           string `json:"status"`
	Message          string `json:"message"`
	AstronautID      string `json:"astronaut_id"`
	Scenario         string `json:"scenario"`
	Count            int    `json:"count"`
	LocalCopy        string `json:"local_copy"`
	IntelligenceSync string `json:"intelligence_sync"`
}

// SimulatorHandler generates backdated readings so baselines, the personal ML
// model and alerting can be demonstrated without waiting for live telemetry.
func SimulatorHandler(
	db *sql.DB,
	client *intelligence.Client,
) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}

		var payload simulatorRequest
		if err := json.NewDecoder(r.Body).Decode(&payload); err != nil {
			http.Error(w, "Invalid JSON payload", http.StatusBadRequest)
			return
		}

		if payload.AstronautID == "" {
			http.Error(w, "astronaut_id is required", http.StatusBadRequest)
			return
		}

		if claims, ok := auth.ClaimsFromContext(r.Context()); ok {
			if claims.Role == "ASTRONAUT" &&
				claims.AstronautID != payload.AstronautID {
				http.Error(
					w,
					"Astronauts may only simulate their own telemetry",
					http.StatusForbidden,
				)
				return
			}
		}

		if payload.Count == 0 {
			payload.Count = defaultSimulatedReadings
		}
		if payload.Count < 1 || payload.Count > maxSimulatedReadings {
			http.Error(
				w,
				fmt.Sprintf("count must be between 1 and %d", maxSimulatedReadings),
				http.StatusBadRequest,
			)
			return
		}

		if payload.SpacingHours == 0 {
			payload.SpacingHours = defaultSimulationSpacing
		}
		if payload.SpacingHours < 1 ||
			payload.SpacingHours > maxSimulationSpacing {
			http.Error(
				w,
				fmt.Sprintf(
					"spacing_hours must be between 1 and %d",
					maxSimulationSpacing,
				),
				http.StatusBadRequest,
			)
			return
		}

		now := time.Now().UTC()
		inputs := make([]intelligence.ReadingInput, 0, payload.Count)

		for index := 0; index < payload.Count; index++ {
			reading := GenerateSimulatedReading(
				payload.AstronautID,
				payload.Scenario,
			)
			reading.ID = fmt.Sprintf(
				"%s-sim-%03d",
				now.Format("20060102150405"),
				index,
			)
			reading.RecordedAt = now.Add(
				-time.Duration(payload.Count-1-index) *
					time.Duration(payload.SpacingHours) * time.Hour,
			)

			if err := reading.Validate(); err != nil {
				http.Error(w, err.Error(), http.StatusBadRequest)
				return
			}
			if err := storeReading(db, reading); err != nil {
				log.Printf("simulated telemetry audit write failed: %v", err)
				http.Error(w, "Database write error", http.StatusInternalServerError)
				return
			}
			inputs = append(inputs, readingInput(reading))
		}

		syncStatus := "not_configured"
		if client != nil {
			if err := client.SyncReadings(r.Context(), inputs); err != nil {
				log.Printf("intelligence simulator sync failed: %v", err)
				syncStatus = "failed"
			} else {
				syncStatus = "synced"
			}
		}

		w.Header().Set("Content-Type", "application/json")
		if syncStatus == "failed" {
			w.WriteHeader(http.StatusBadGateway)
			json.NewEncoder(w).Encode(simulatorResponse{
				Status:           "error",
				Message:          "Simulated readings stored locally but intelligence engine sync failed",
				AstronautID:      payload.AstronautID,
				Scenario:         payload.Scenario,
				Count:            payload.Count,
				LocalCopy:        "stored",
				IntelligenceSync: syncStatus,
			})
			return
		}

		w.WriteHeader(http.StatusCreated)
		json.NewEncoder(w).Encode(simulatorResponse{
			Status:           "success",
			Message:          "Simulated readings stored and forwarded",
			AstronautID:      payload.AstronautID,
			Scenario:         payload.Scenario,
			Count:            payload.Count,
			LocalCopy:        "stored",
			IntelligenceSync: syncStatus,
		})
	}
}
