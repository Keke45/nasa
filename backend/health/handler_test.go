package health

import (
	"bytes"
	"database/sql"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"

	"astronaut-health-intelligence/intelligence"

	_ "modernc.org/sqlite"
)

func setupTelemetryDB(t *testing.T) *sql.DB {
	t.Helper()

	db, err := sql.Open("sqlite", ":memory:")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		db.Close()
	})

	_, err = db.Exec(`
		CREATE TABLE HealthReadings (
			id TEXT PRIMARY KEY,
			astronaut_id TEXT NOT NULL,
			heart_rate INTEGER NOT NULL,
			systolic_bp INTEGER NOT NULL,
			diastolic_bp INTEGER NOT NULL,
			body_temperature REAL NOT NULL,
			oxygen_saturation REAL NOT NULL,
			sleep_duration REAL NOT NULL,
			physical_activity INTEGER NOT NULL,
			fatigue_level INTEGER NOT NULL,
			source TEXT NOT NULL,
			recorded_at DATETIME NOT NULL,
			UNIQUE(astronaut_id, recorded_at)
		)
	`)
	if err != nil {
		t.Fatal(err)
	}

	return db
}

func validReadingBody(t *testing.T) []byte {
	t.Helper()

	body, err := json.Marshal(map[string]any{
		"astronaut_id":      "AST-001",
		"heart_rate":        72,
		"systolic_bp":       120,
		"diastolic_bp":      80,
		"body_temperature":  36.8,
		"oxygen_saturation": 98.0,
		"sleep_duration":    7.5,
		"physical_activity": 30,
		"fatigue_level":     3,
		"source":            "manual",
	})
	if err != nil {
		t.Fatal(err)
	}

	return body
}

func TestTelemetryHandlerStoresAndForwardsReading(t *testing.T) {
	db := setupTelemetryDB(t)

	var capturedPath string
	var captured intelligence.ReadingInput
	server := httptest.NewServer(http.HandlerFunc(
		func(w http.ResponseWriter, r *http.Request) {
			capturedPath = r.URL.Path
			if err := json.NewDecoder(r.Body).Decode(&captured); err != nil {
				t.Errorf("decode payload: %v", err)
			}
			w.WriteHeader(http.StatusCreated)
			w.Write([]byte(`{"created": 1, "updated": 0}`))
		},
	))
	defer server.Close()

	request := httptest.NewRequest(
		http.MethodPost,
		"/api/telemetry",
		bytes.NewReader(validReadingBody(t)),
	)
	recorder := httptest.NewRecorder()

	TelemetryHandler(
		db,
		intelligence.NewClient(server.URL, "", server.Client()),
	).ServeHTTP(recorder, request)

	if recorder.Code != http.StatusCreated {
		t.Fatalf(
			"expected 201, got %d: %s",
			recorder.Code,
			recorder.Body.String(),
		)
	}
	if capturedPath != "/api/readings" {
		t.Fatalf("unexpected intelligence path: %s", capturedPath)
	}
	if captured.AstronautID != "AST-001" ||
		captured.HeartRate != 72 ||
		captured.SystolicBP != 120 {
		t.Fatalf("unexpected forwarded reading: %+v", captured)
	}

	var count int
	if err := db.QueryRow(
		"SELECT COUNT(*) FROM HealthReadings",
	).Scan(&count); err != nil {
		t.Fatal(err)
	}
	if count != 1 {
		t.Fatalf("expected 1 audit row, found %d", count)
	}
}

func TestTelemetryHandlerRejectsInvalidReading(t *testing.T) {
	db := setupTelemetryDB(t)

	request := httptest.NewRequest(
		http.MethodPost,
		"/api/telemetry",
		bytes.NewReader([]byte(`{"astronaut_id": "AST-001"}`)),
	)
	recorder := httptest.NewRecorder()

	TelemetryHandler(db, nil).ServeHTTP(recorder, request)

	if recorder.Code != http.StatusBadRequest {
		t.Fatalf("expected 400, got %d", recorder.Code)
	}
}
