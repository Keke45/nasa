package health

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"astronaut-health-intelligence/intelligence"
)

func TestSimulatorHandlerGeneratesAndForwardsHistory(t *testing.T) {
	db := setupTelemetryDB(t)

	var capturedPath string
	var captured struct {
		Readings []intelligence.ReadingInput `json:"readings"`
	}
	server := httptest.NewServer(http.HandlerFunc(
		func(w http.ResponseWriter, r *http.Request) {
			capturedPath = r.URL.Path
			if err := json.NewDecoder(r.Body).Decode(&captured); err != nil {
				t.Errorf("decode payload: %v", err)
			}
			w.WriteHeader(http.StatusCreated)
			w.Write([]byte(`{"created": 3, "updated": 0}`))
		},
	))
	defer server.Close()

	body := []byte(`{
		"astronaut_id": "AST-001",
		"scenario": "normal",
		"count": 3,
		"spacing_hours": 24
	}`)
	request := httptest.NewRequest(
		http.MethodPost,
		"/api/simulator",
		bytes.NewReader(body),
	)
	recorder := httptest.NewRecorder()

	SimulatorHandler(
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
	if len(captured.Readings) != 3 {
		t.Fatalf("expected 3 forwarded readings, got %d", len(captured.Readings))
	}
	if captured.Readings[0].Source != "simulation" {
		t.Fatalf("unexpected source: %s", captured.Readings[0].Source)
	}
	spacing := captured.Readings[1].RecordedAt.Sub(
		captured.Readings[0].RecordedAt,
	)
	if spacing != 24*time.Hour {
		t.Fatalf("expected 24h spacing, got %s", spacing)
	}

	var count int
	if err := db.QueryRow(
		"SELECT COUNT(*) FROM HealthReadings",
	).Scan(&count); err != nil {
		t.Fatal(err)
	}
	if count != 3 {
		t.Fatalf("expected 3 audit rows, found %d", count)
	}
}

func TestSimulatorHandlerRejectsInvalidCount(t *testing.T) {
	db := setupTelemetryDB(t)

	body := []byte(`{"astronaut_id": "AST-001", "count": -1}`)
	request := httptest.NewRequest(
		http.MethodPost,
		"/api/simulator",
		bytes.NewReader(body),
	)
	recorder := httptest.NewRecorder()

	SimulatorHandler(db, nil).ServeHTTP(recorder, request)

	if recorder.Code != http.StatusBadRequest {
		t.Fatalf("expected 400, got %d", recorder.Code)
	}
}
