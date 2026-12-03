package main

import (
	"database/sql"
	"encoding/json"
	"log"
	"net/http"
	"os"
	"time"

	"astronaut-health-intelligence/astronauts"
	"astronaut-health-intelligence/auth"
	"astronaut-health-intelligence/database"
	"astronaut-health-intelligence/health"
	"astronaut-health-intelligence/intelligence"
)

type HealthResponse struct {
	Status   string `json:"status"`
	Database string `json:"database"`
}

func healthHandler(db *sql.DB) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}

		if err := db.Ping(); err != nil {
			w.WriteHeader(http.StatusServiceUnavailable)
			json.NewEncoder(w).Encode(HealthResponse{
				Status:   "unhealthy",
				Database: "disconnected",
			})
			return
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(HealthResponse{
			Status:   "running",
			Database: "connected",
		})
	}
}

func withCORS(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Access-Control-Allow-Origin", "*")
		w.Header().Set(
			"Access-Control-Allow-Methods",
			"GET, POST, PUT, DELETE, OPTIONS",
		)
		w.Header().Set(
			"Access-Control-Allow-Headers",
			"Content-Type, Authorization",
		)

		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusNoContent)
			return
		}

		next.ServeHTTP(w, r)
	})
}

func main() {
	db, err := database.Initialize()
	if err != nil {
		log.Fatalf("Failed to initialize database: %v", err)
	}
	defer db.Close()

	secret := auth.SecretFromEnv()
	if secret == auth.DefaultSecret {
		log.Println(
			"WARNING: AUTH_SECRET is unset; using an insecure development default",
		)
	}

	if err := auth.SeedPersonnel(
		db,
		os.Getenv("ADMIN_USERNAME"),
		os.Getenv("ADMIN_PASSWORD"),
	); err != nil {
		log.Printf("personnel seed skipped: %v", err)
	}

	intelligenceClient := intelligence.NewClientFromEnv()
	mux := http.NewServeMux()

	// Public routes.
	mux.HandleFunc("/api/health", healthHandler(db))
	mux.HandleFunc("/api/auth/login", auth.LoginHandler(
		db,
		secret,
		12*time.Hour,
	))

	// Authenticated identity routes.
	mux.HandleFunc("/api/auth/me", auth.RequireAuth(secret, auth.MeHandler()))

	astronautsHandler := astronauts.AstronautsCollectionHandler(
		db,
		intelligenceClient,
	)
	mux.HandleFunc("/api/astronauts", func(w http.ResponseWriter, r *http.Request) {
		switch r.Method {
		case http.MethodPost:
			auth.RequireRole(secret, "PERSONNEL", astronautsHandler)(w, r)
		case http.MethodGet:
			auth.RequireAuth(secret, astronautsHandler)(w, r)
		default:
			astronautsHandler(w, r)
		}
	})

	mux.HandleFunc(
		"/api/health-profiles",
		auth.RequireRole(
			secret,
			"PERSONNEL",
			health.ListHealthProfilesHandler(db),
		),
	)

	mux.HandleFunc(
		"/api/telemetry",
		auth.RequireAuth(
			secret,
			health.TelemetryHandler(db, intelligenceClient),
		),
	)

	mux.HandleFunc(
		"/api/simulator",
		auth.RequireAuth(
			secret,
			health.SimulatorHandler(db, intelligenceClient),
		),
	)

	log.Println("Astronaut Health Intelligence API running on :8080")

	if err := http.ListenAndServe(":8080", withCORS(mux)); err != nil {
		log.Fatal("Server failed:", err)
	}
}
